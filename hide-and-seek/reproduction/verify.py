"""Audit aggregate study evidence using Python's standard library only."""
from __future__ import annotations

import csv
import gzip
import json
from collections import defaultdict
from itertools import product
from math import ceil, isclose, isfinite
from pathlib import Path
from statistics import mean, pstdev, stdev

from hns.evidence import effective, valid_sha, version
from hns.persist import digest, read_json
from hns.report import layout
from hns.spec import LOCK, lock, methods

ALPHAS = ("0.15", "0.20", "0.25")
ROLES = ("seen", "unseen")
METRICS = ("bACC", "wACC", "TWA")
PIN = "737cfaa6d3f49c71d3678dec289c6025cc1d314225a4a3d0d2291acd7df4cf63"
DIAGNOSTIC_PLAN = "34921d7d1ab30267f0ddf7946fa0ae2193c542db6eaaf7a39dbc770533407c2a"


def require(ok, name):
    if not ok:
        raise ValueError("aggregate verification failed for " + name)


def close(a, b, name):
    require(isclose(float(a), float(b), abs_tol=1e-12, rel_tol=1e-12), name)


def check_hashes(root,fixture=False,variants=(),feature_checks=False):
    inventory = root / "protocol" / "runner.sha256"
    require(digest(inventory) == PIN, "locked inventory")
    for line in inventory.read_text().splitlines():
        sha, path = line.split()
        require(sha == digest(root / path), path)
    hashes = read_json(root / "results/checksums.json")
    files = {"results.json","results/panels.csv","results/calibration.csv","logs/updates.csv.gz"}
    if not fixture:
        files.add("results/PRIMARY-AUDIT.md")
    if variants:
        files.add("results/replay_changes.csv")
    if feature_checks:
        files.update({"results/FEATURE-CHECKS.md","results/ZERO-SPREAD-PLAN.md",
                      "results/ZERO-SPREAD.md","results/zero-spread.json"})
        require(digest(root/"results/ZERO-SPREAD-PLAN.md")==DIAGNOSTIC_PLAN, "diagnostic plan")
    require(set(hashes)==files,"inventory")
    for path, sha in hashes.items():
        require(digest(root / path) == sha, path)


def panel_stats(r, role):
    p, n, tp, tn, fn, fp = [int(r[k]) for k in ("failures", "successes", "TP", "TN", "FN", "FP")]
    require(min(p, n) > 0 and min(tp, tn, fn, fp) >= 0 and tp+fn == p and tn+fp == n, "counts")
    require(p+n == (105 if role == "seen" else 150), "panel size")
    timing = float(r["mean_failure_credit"])
    require(0 <= timing <= tp/p, "failure credit")
    stats = dict(TPR=tp/p, TNR=tn/n, beta=n/(p+n), bACC=(tp/p+tn/n)/2,
                 wACC=(tp+tn)/(p+n), TWA=(timing+tn/n)/2)
    for metric, value in stats.items():
        close(r[metric], value, metric)
    return dict(**stats, successes=n, failures=p, TP=tp, TN=tn)


def verify_measurements(rows, arms):
    index = {}
    counts = {}
    for r in rows:
        group = r["arm"], r["replay"], int(r["partition"]), r["method"], r["role"], r["alpha"]
        require(group not in index, "unique panel")
        stats=panel_stats(r,r["role"])
        p,n=stats["failures"],stats["successes"]
        key = group[2], group[4]
        require(counts.setdefault(key, (p, n)) == (p, n), "matched cohort")
        index[group] = stats
    expected = {(a, rep, seed, method, role, alpha) for a, reports in arms.items()
                for rep, seed, method, role, alpha in product(reports, range(3), layout(a), ROLES, ALPHAS)}
    require(set(index) == expected, "all panels")
    for key, score in index.items():
        arm, replay, seed, method, role, alpha = key
        if arm!="primary" and method=="hide_seek" and layout(arm)[method][0]=="primary":
            require(score==index[("primary","main",seed,method,role,alpha)],"reused HnS measurements")
        if replay in ("zero_origin","window_clock"):
            original = index[(arm,"main",seed,method,role,alpha)]
            require(all(score[m]==original[m] for m in ("TP","TN","bACC","wACC")), "clock-only replay counts")
    return index


def verify_changes(root, index, variants):
    if not variants:
        return
    expected={(rep,seed,m,role,alpha) for rep,seed,m,role,alpha in
              product(variants,range(3),layout("primary"),ROLES,ALPHAS)}
    found=set()
    with (root/"results/replay_changes.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            key=(r["replay"],int(r["partition"]),r["method"],r["role"],r["alpha"])
            require(key in expected and key not in found,"matched replay count grid")
            found.add(key)
            old=index[("primary","main")+key[1:]]
            new=index[("primary",)+key]
            n=int(r["episodes"])
            require(n==old["failures"]+old["successes"],"replay support")
            g,l,h,k,b,a,decisions,endpoints,credits=(int(r[x]) for x in
                ("gained_TP","lost_TP","gained_FP","lost_FP","earlier_both","later_both",
                 "decision_changed","endpoint_changed","credit_changed"))
            require(min(g,l,h,k,b,a,decisions,endpoints,credits)>=0,"nonnegative replay counts")
            require(g<=old["failures"]-old["TP"] and l<=old["TP"] and
                    h<=old["TN"] and k<=old["successes"]-old["TN"],"available confusion cells")
            require(old["TP"]+g-l==new["TP"] and old["TN"]-h+k==new["TN"],"changed decisions")
            require(g+l+h+k==decisions and decisions+b+a==endpoints<=n,"endpoint accounting")
            require(b+a<=old["TP"]+old["successes"]-old["TN"]-l-k,"paired alarms")
            require(credits<=old["TP"]+g,"affected failure credit")
            if key[0] in ("strict_crossing","finite_rank_AB"):
                require(g+h+b==0,"stricter cutoffs")
            if key[0] in ("window_clock","zero_origin"):
                require(endpoints==0,"fixed first alarm")
            if key[0]=="zero_origin":
                require(credits==old["TP"],"shift on every failure hit")
            if key[0]=="window_clock" and key[2]!="hide_seek":
                require(credits==0,"width-one credit")
    require(found==expected,"complete replay changes")


def audit_diagnostic(record, main, index, calibration):
    """Verify the post-hoc replacement calculation without any episode data."""
    scope = dict(schema="hns-zero-spread-1", post_hoc=True, scope="Numerical diagnostic only",
                 arm="shared4", method="safe_lstm", partition=1, epsilon=1e-8,
                 plan_sha256=DIAGNOSTIC_PLAN, source_manifest_sha256=main["manifest_sha256"])
    require(set(record)==set(scope)|{"cells","overall"} and
            all(record[k]==v and type(record[k]) is type(v) for k,v in scope.items()), "diagnostic scope")
    cells={}
    for row in record["cells"]:
        require(set(row)=={"role","alpha","original","masked","changes","status","zero_columns",
                "remaining_zero_columns","zero_extension","original_first_at_zero","original_ties",
                "masked_ties","original_retained","masked_retained","original_h","masked_h"},
                "diagnostic fields")
        role, alpha = row["role"],row["alpha"]
        k = ("shared4","main",1,"safe_lstm",role,alpha)
        require(row["status"]=="computed" and k in index and (role,alpha) not in cells, "diagnostic grid")
        cells[role,alpha]=row
        require(row["zero_columns"]==(37 if role=="seen" else 9) and row["zero_extension"] is False
                and row["remaining_zero_columns"]==0, "zero-spread positions")
        retained,h,zeros=calibration[k]
        require(row["zero_columns"]==zeros, "matching zero count in main calibration")
        require(row["original_retained"]==row["masked_retained"]==retained and
                isfinite(row["masked_h"]), "retained trajectories and cutoff")
        close(row["original_h"],h,"original cutoff")
        for rule in ("original","masked"):
            panel=row[rule]
            require(set(panel)==set(index[k])|{"FN","FP","mean_failure_credit"} and
                    all(type(panel[x]) is int for x in ("TP","FN","TN","FP","successes","failures")),
                    "diagnostic metric fields")
            stats=panel_stats(panel,role)
            for key in (stats if rule=="original" else ("failures","successes")):
                close(stats[key],index[k][key],"unchanged aggregate "+key)
            ties=row[rule+"_ties"]
            require(type(ties) is int and 0<=ties<=panel["TP"]+panel["FP"],"first alarm ties")
        old,new=row["original"],row["masked"]
        flags=old["TP"]+old["FP"]
        require(flags==row["original_first_at_zero"], "original alarm support")
        changes=row["changes"]
        fields=("gained_TP","lost_TP","gained_FP","lost_FP","earlier_both","later_both",
                "decision_changed","endpoint_changed")
        require(set(changes)==set(fields) and all(type(v) is int and v>=0 for v in changes.values()),
                "changed alarm counts")
        g,l,h,k_loss,earlier,later,decisions,endpoints=(changes[key] for key in fields)
        require(g<=old["FN"] and l<=old["TP"] and h<=old["TN"] and k_loss<=old["FP"] and
                new["TP"]==old["TP"]+g-l and new["FP"]==old["FP"]+h-k_loss,"diagnostic alarm changes")
        # Every original alarm occurred in a masked column. Even if both
        # rules flag the same episode, the endpoints must therefore differ.
        require(g+l+h+k_loss==decisions and decisions+earlier+later==endpoints==flags+g+h,
                "diagnostic endpoints")
    require(set(cells)==set(product(ROLES,ALPHAS)), "all six affected cells")
    pairs={(p["role"],p["metric"]):p for p in main["paired"] if p["right"]=="safe_lstm"}
    found=set()
    for r in record["overall"]:
        role,metric=r["role"],r["metric"]
        key=(role,metric)
        require(r["status"]=="computed" and key in pairs and key not in found, "diagnostic contrasts")
        found.add(key)
        ref=pairs[key]["per_partition"]
        b,m=(mean(cells[role,a][rule][metric] for a in ALPHAS) for rule in ("original","masked"))
        # Construct the substituted difference directly from the unchanged
        # HnS reference at that partition. Allow the baseline to vary in [0,1].
        hn=mean(index["shared4","main",1,"hide_seek",role,a][metric] for a in ALPHAS)
        close(ref[1],hn-b,"partition contrast")
        changed=[ref[0],hn-m,ref[2]]
        values=dict(gap=mean(ref),masked_gap=mean(changed),old_baseline=b,masked_baseline=m,
                    sd=stdev(ref),masked_sd=stdev(changed),minimum=mean([ref[0],hn-1,ref[2]]),
                    maximum=mean([ref[0],hn,ref[2]]))
        require(set(r)==set(values)|{"role","metric","status"}, "bound fields")
        for name,v in values.items():
            close(r[name],v,"recomputed "+name)
    require(found==set(product(ROLES,METRICS)), "six aggregate diagnostic gaps")
    return len(cells)


def check_series(row, seq):
    require(len(row["per_partition"]) == len(row["leave_one_out"]) == 3, "partition series")
    for i in range(3):
        close(row["per_partition"][i], seq[i], "per-partition value")
        close(row["leave_one_out"][i], mean(seq[:i] + seq[i+1:]), "leave-one-out value")
    close(row["mean"], mean(seq), "mean")
    close(row["sd_sample"], stdev(seq), "sample SD")
    close(row["sd_population"], pstdev(seq), "population SD")


def verify_summary(arms, index, target, fixture):
    for arm, reports in arms.items():
        require("main" in reports, "primary convention")
        for replay, group in reports.items():
            require(valid_sha(group["manifest_sha256"]), "private audit commitment")
            slots = list(layout(arm))
            estimates = {(r["role"], r["metric"], r["method"]): r for r in group["estimates"]}
            pairs = {(r["role"], r["metric"], r["right"]): r for r in group["paired"]}
            require(len(group["estimates"]) == len(estimates) == len(slots)*6, "estimates")
            require(len(group["paired"]) == len(pairs) == (len(slots)-1)*6, "paired comparisons")
            for role, metric in product(ROLES, METRICS):
                series = {}
                for m in slots:
                    values = [mean(index[arm, replay, s, m, role, a][metric] for a in ALPHAS) for s in range(3)]
                    series[m] = values
                    item = estimates[role, metric, m]
                    check_series(item, values)
                    if arm == "primary" and replay == "main" and not fixture:
                        published = target[role][m][metric]
                        require(item["paper"] == published, "Table 1 reference")
                        close(item["difference_from_paper"], mean(values) - published["mean"], "reference gap")
                    else:
                        require("paper" not in item and "difference_from_paper" not in item, "paper scope")
                for other in slots[1:]:
                    changes = [a-b for a, b in zip(series["hide_seek"], series[other])]
                    row = pairs[role, metric, other]
                    check_series(row, changes)
                    require(row["left"] == "hide_seek", "contrast orientation")
                    # Original subtraction uses rational metrics before decimal conversion.
                    d = row["per_partition"]
                    require(row["positive"] == sum(x > 0 for x in d) and row["ties"] == d.count(0), "direction")


def verify_training(root, summary):
    fits = {(f["arm"], f["partition"], f["method"]): f for f in summary["fits"]}
    expected = {(a, s, m) for a in summary["arms"] for s, m in product(range(3), methods(a))}
    require(len(fits) == len(summary["fits"]) and set(fits) == expected, "complete fits")
    alternates = {f["alternate_sha256"] for k,f in fits.items() if k[0]=="safe-last"}
    require(len(alternates)==int("safe-last" in summary["arms"]) and all(valid_sha(x) for x in alternates),
            "one alternate input")
    require(all(f["alternate_sha256"] is None for k,f in fits.items() if k[0]!="safe-last"),
            "alternate isolation")
    configs = {k: effective(k[2], k[0], summary["synthetic"]) for k in fits}
    counters, durations = defaultdict(int), defaultdict(list)
    with gzip.open(root / "logs/updates.csv.gz", "rt", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            key = r["arm"], int(r["partition"]), r["method"]
            require(key in fits, "declared fit")
            cfg = configs[key]
            count = ceil(210/cfg.batch)
            epoch, step = divmod(counters[key], count)
            epoch, step = epoch+1, step+1
            require(epoch == int(r["epoch"]) and step == int(r["step"]), "update order")
            size = cfg.batch if cfg.balanced else min(cfg.batch, 210-(step-1)*cfg.batch)
            require(int(r["batch"]) == size and int(r["microbatches"]) == ceil(size/fits[key]["micro"]), "batch")
            active = cfg.objective == "contrastive" and epoch > cfg.warmup
            require(r["intra_active"] == str(active), "warmup")
            loss, base, intra, reg, onset, dt, wall = [float(r[k]) for k in (
                "loss", "data", "intra", "l2", "mean_proxy_onset", "seconds", "epoch_seconds"
            )]
            require(all(isfinite(x) for x in (loss, base, intra, reg, onset, dt, wall)), "numeric values")
            require(dt >= 0 and wall > 0, "timing")
            require(active or (intra == 0 and onset == 0), "inactive intra term")
            require(isclose(loss, base+cfg.lambda_intra*intra+reg, rel_tol=2e-5, abs_tol=1e-6), "objective")
            if step == 1:
                durations[key].append(wall)
            close(durations[key][-1], wall, "epoch duration")
            counters[key] += 1
    for key, fit in fits.items():
        cfg = configs[key]
        require(fit["epochs"] == cfg.epochs and fit["steps"] == counters[key] == cfg.epochs*ceil(210/cfg.batch),
                "scheduled update count")
        close(sum(durations[key]), fit["epoch_seconds"], "training time")
        hashes = fit["private_file_commitments"]
        require(set(hashes) == {"fit.json", "predict.json", "epochs.jsonl.gz", "scores.jsonl.gz"}
                and all(valid_sha(v) for v in hashes.values()), "private file commitments")
        require(all(valid_sha(fit[k]) for k in ("fit_id", "initial_sha256", "model_sha256")), "fit fingerprints")
        env = fit["environment"]
        require(env["threads"] == 1 and env["deterministic"] and not env["tf32"], "numeric settings")
        if key[0] in ("uniform", "full-context", "safe-last", "shared4"):
            require(fit["initial_sha256"] == fits["primary", key[1], key[2]]["initial_sha256"],
                    "matched initialization")
    return sum(counters.values())


def verify(root, *, fixture=False):
    study = read_json(root / "results.json")
    require(study["synthetic"] is fixture, "scope")
    variants = sorted(set(study["arms"]["primary"])-{"main"})
    feature_checks=not fixture and {"safe-last","shared4"}<=study["arms"].keys()
    require(("post_hoc" in study)==feature_checks,"scope of post-hoc diagnostic")
    check_hashes(root,fixture=fixture,variants=variants,feature_checks=feature_checks)
    require(study["protocol_sha256"] == LOCK and study["runner_sha256"] == version(), "identity")
    require(study["cohort_sha256"] == (None if fixture else lock()["cohort"]["sha256"]), "cohort")
    cohort = study["cohort_summary"]
    require(cohort["n"] == 500 and 0 < cohort["successes"] < 500, "cohort size")
    close(cohort["rate"], cohort["successes"]/500, "cohort success rate")
    require("primary" in study["arms"], "primary study")
    with (root / "results/panels.csv").open(newline="") as f:
        index = verify_measurements(csv.DictReader(f), study["arms"])
    verify_changes(root,index,variants)
    verify_summary(study["arms"], index, read_json(root / "hns/table1.json"), fixture)
    calibration = {}
    groups = {}
    with (root / "results/calibration.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            key = r["arm"], "main", int(r["partition"]), r["method"], r["role"], r["alpha"]
            require(key not in calibration, "band count")
            a, b, kept = int(r["group_A"]), int(r["group_B"]), int(r["retained_A"])
            require(a == (a+b)*3//10 and b > 0 and 0 < kept <= a, "band group sizes")
            source = "cal" if r["role"] == "seen" else "seen"
            require(r["source"] == source and a+b <= (35 if source == "cal" else 105), "calibration source")
            if source=="seen":
                seen = index[("primary","main",key[2],"hide_seek","seen",key[5])]
                require(a+b==seen["successes"],"unseen calibration needs exactly the seen successes")
            require(groups.setdefault((key[2],r["role"]),(a,b))==(a,b),"shared calibration counts")
            require(isfinite(float(r["cutoff"])) and isfinite(float(r["h"])), "band numerics")
            zeros=int(r["zero_spread_positions"])
            require(zeros>=0, "spread count")
            if feature_checks and zeros:
                require(key[:4]==("shared4","main",1,"safe_lstm"), "affected calibration support")
            calibration[key] = kept, float(r["h"]), zeros
    require(set(calibration) == {k for k in index if k[1] == "main"}, "calibration completeness")
    diagnostic_cells=0
    if feature_checks:
        require(study["post_hoc"]=={"effect_on_primary":"none","plan":"results/ZERO-SPREAD-PLAN.md",
                "shared4_zero_spread":"results/zero-spread.json"}, "post-hoc separation")
        diagnostic_cells=audit_diagnostic(read_json(root/"results/zero-spread.json"),
                                          study["arms"]["shared4"]["main"],index,calibration)
    updates = verify_training(root, study)
    return dict(verification="aggregate", synthetic=fixture, panels=len(index), updates=updates, scoring_variants=variants,
                fits=len(study["fits"]), arms=list(study["arms"]), diagnostic_cells=diagnostic_cells, verified=True)


if __name__ == "__main__":
    print(json.dumps(verify(Path(__file__).resolve().parent), indent=2))
