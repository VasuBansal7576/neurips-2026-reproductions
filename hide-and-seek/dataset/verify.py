"""Check the aggregate paired-alarm dataset with the Python standard library."""
from __future__ import annotations
import argparse
from collections import defaultdict
import csv
from hashlib import sha256
from itertools import product
import json
import sys
from math import isclose
from pathlib import Path
from statistics import mean, stdev

METRICS = ("bACC", "wACC", "TWA")
ALPHAS = ("0.15", "0.20", "0.25")
METHODS = {
    "primary": ("safe_mlp", "safe_lstm"),
    "uniform": ("uniform",),
    "safe-last": ("safe_mlp", "safe_lstm"),
    "shared4": ("safe_mlp", "safe_lstm"),
    "swap": ("safe_mlp", "safe_lstm"),
    "safe512": ("safe_mlp", "safe_lstm"),
    "full-context": ("full-context",),
}
FIELDS = set("""
arm partition role alpha left right panel_common_left panel_common_right
n_failure n_success both_detected both_missed positive_only_left positive_only_right
both_left_earlier both_right_earlier both_simultaneous both_correct_silent both_false_alarm
negative_only_left_correct negative_only_right_correct bACC_detection specificity_half
wACC_detection wACC_specificity TWA_left_only TWA_right_only TWA_common delta_bACC delta_wACC delta_TWA
""".split())


def require(cond, note):
    if not cond:
        raise ValueError(note)


def close(value, expected, name):
    require(isclose(float(value), float(expected), abs_tol=1e-12, rel_tol=0), name)


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def check_row(r, p, n):
    def count(name):
        x = int(r[name])
        require(x >= 0, "negative count")
        return x

    positive = count("positive_only_left") - count("positive_only_right")
    negative = count("negative_only_left_correct") - count("negative_only_right_correct")
    require(count("n_failure") == sum(count(k) for k in [
        "positive_only_left", "positive_only_right", "both_detected", "both_missed"
    ]), "failure counts")
    require(count("n_success") == sum(count(k) for k in [
        "negative_only_left_correct", "negative_only_right_correct", "both_correct_silent", "both_false_alarm"
    ]), "success counts")
    require(sum(count(k) for k in [
        "both_left_earlier", "both_right_earlier", "both_simultaneous"
    ]) == count("both_detected"), "paired hits")
    for field, want in [
        ("bACC_detection", positive / (2*p)),
        ("specificity_half", negative / (2*n)),
        ("wACC_detection", positive / (p+n)),
        ("wACC_specificity", negative / (p+n)),
        ("delta_bACC", positive/(2*p) + negative/(2*n)),
        ("delta_wACC", (positive+negative)/(p+n)),
    ]:
        close(r[field], want, field)
    a, b, c = (float(r[k]) for k in ("TWA_left_only", "TWA_right_only", "TWA_common"))
    require(0 <= a <= count("positive_only_left")/(2*p), "left-only credit")
    require(-count("positive_only_right")/(2*p) <= b <= 0, "right-only credit")
    require(-count("both_right_earlier")/(2*p) <= c <= count("both_left_earlier")/(2*p), "common credit")
    close(r["delta_TWA"], a + b + c + negative/(2*n), "delta_TWA")


def verify(root, *, fixture=False, reconstructed=None):
    path = root / "paired_alarm_contributions.csv"
    origin = json.loads((root / "origin.json").read_bytes())
    require(origin["schema"] == "paired-alarm-panels-2", "dataset schema")
    require(sha256(path.read_bytes()).hexdigest() == origin["sha256"], "dataset digest")
    raw = csv_rows(path)
    require(len(raw) == origin["rows"] and raw, "row count")
    require(origin["synthetic"] is fixture, "mismatched control status")
    require(all(("synthetic_control_only" in r) == fixture for r in raw), "row status")
    require(set(raw[0]) == FIELDS | ({"synthetic_control_only"} if fixture else set()), "nonaggregate fields")
    panels = {}
    for r in raw:
        key = (r["arm"], r["right"], r["role"], int(r["partition"]), r["alpha"])
        require(r["left"] == "hide_seek", "unexpected left method")
        require(key not in panels, "one whole row per comparison panel")
        panels[key] = r
    arms = list(origin["source_report_manifests"])
    expected = {(a, b, role, seed, alpha) for a in arms for b, role, seed, alpha in
                product(METHODS[a], ("seen", "unseen"), range(3), ALPHAS)}
    require("primary" in arms and set(panels) == expected, "arm or panel coverage")
    by_seed = defaultdict(list)
    absolute = defaultdict(list)
    reused = {}
    recovered = []
    support = {}
    for (arm, right, role, seed, alpha), r in panels.items():
        unseen = role == "unseen"
        p, n = int(r["n_failure"]), int(r["n_success"])
        require(min(p, n) > 0 and p+n == (150 if unseen else 105), "panel support")
        require(support.setdefault((role,seed),(p,n)) == (p,n), "shared panel support")
        check_row(r, p, n)
        left = float(r["panel_common_left"])
        right_credit = float(r["panel_common_right"])
        close(left - right_credit, r["TWA_common"], "difference of shared credits")
        for side, shared, method in (("left", left, "hide_seek"), ("right", right_credit, right)):
            tp = int(r["both_detected"]) + int(r["positive_only_"+side])
            tn = int(r["both_correct_silent"]) + int(r["negative_only_"+side+"_correct"])
            require(0 <= shared <= int(r["both_detected"])/(2*p), "panel common timing credit")
            scores = dict(
                bACC=(tp/p+tn/n)/2,
                wACC=(tp+tn)/(p+n),
                TWA=shared + abs(float(r["TWA_"+side+"_only"])) + tn/(2*n),
            )
            recovered.append(dict(arm=arm, comparator=right, role=role, partition=seed, alpha=alpha,
                                  method=method, failures=p, successes=n, TP=int(tp), FN=p-int(tp),
                                  TN=int(tn), FP=n-int(tn), **scores))
            for metric, value in scores.items():
                absolute[arm, right, role, metric, seed, side].append(value)
                if method == "hide_seek" and arm != "swap":
                    reuse_key = role, seed, alpha, metric
                    close(reused.setdefault(reuse_key, value), value, "paired primary HnS")
        for m in METRICS:
            by_seed[arm, right, role, m, seed].append(float(r["delta_"+m]))
    refs = csv_rows(root / "reference_deltas.csv")
    require(sha256((root / "reference_deltas.csv").read_bytes()).hexdigest() ==
            origin["reference_sha256"], "reference digest")
    keys = {(r["arm"], r["right"], r["role"], r["metric"]) for r in refs}
    require(keys == {k[:-1] for k in by_seed} and len(refs) == len(keys), "all references")
    for r in refs:
        key = r["arm"], r["right"], r["role"], r["metric"]
        require(r["left"] == "hide_seek", "unexpected reference")
        values = [mean(by_seed[key + (s,)]) for s in range(3)]
        for i, v in enumerate(values):
            close(r["partition_" + str(i)], v, "per-partition delta")
        close(r["mean"], mean(values), "mean delta")
        close(r["sd_sample"], stdev(values), "sample SD")
        for side in ("left", "right"):
            points = [mean(absolute[key + (s, side)]) for s in range(3)]
            close(r[side+"_mean"], mean(points), side+" absolute mean")
            close(r[side+"_sd"], stdev(points), side+" absolute SD")
    if reconstructed is not None:
        reconstructed.extend(recovered)
    return dict(rows=len(raw), paired_panels=len(panels), comparisons=len(refs), verified=True,
                synthetic=fixture)


def effects(root, *, fixture=False):
    """Average additive terms by role. The full grid gives each partition equal weight."""
    verify(root,fixture=fixture)
    groups = defaultdict(list)
    for r in csv_rows(root / "paired_alarm_contributions.csv"):
        groups[r["arm"],r["right"],r["role"]].append(r)
    refs = {(r["arm"],r["right"],r["role"],r["metric"]):r
            for r in csv_rows(root / "reference_deltas.csv")}
    summary = []
    for key, group in sorted(groups.items()):
        arm, right, role = key
        row = dict(arm=arm, comparator=right, role=role)
        for term in ("bACC_detection","specificity_half","wACC_detection","wACC_specificity",
                     "TWA_left_only","TWA_right_only","TWA_common"):
            row[term] = mean(mean(float(r[term]) for r in group if int(r["partition"])==s) for s in range(3))
        for metric in METRICS:
            ref = refs[key+(metric,)]
            seq = [float(ref[f"partition_{s}"]) for s in range(3)]
            row["delta_"+metric] = float(ref["mean"])
            row["sd_"+metric] = float(ref["sd_sample"])
            row["positive_"+metric] = sum(x>0 for x in seq)
            row["ties_"+metric] = seq.count(0.)
        summary.append(row)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", nargs="?", type=Path, default=Path(__file__).resolve().parent)
    g = p.add_mutually_exclusive_group()
    g.add_argument("--panels", action="store_true", help="write reconstructed comparison panels as CSV")
    g.add_argument("--effects", action="store_true", help="write signed contributions, SDs and partition signs")
    args = p.parse_args()
    rows = []
    if args.effects:
        rows = effects(args.folder)
    else:
        report = verify(args.folder, reconstructed=rows)
    if args.panels or args.effects:
        writer = csv.DictWriter(sys.stdout, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    else:
        print(json.dumps(report, sort_keys=True))
