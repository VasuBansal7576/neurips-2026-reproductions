"""Independent analysis of complete runs. Requires only Python and NumPy.

All published statistics are computed from individual saved positions. No
coverage or violation estimate is read from a training or reference log.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
import numpy as np

from score import score, reconstruct, in_disc

ROOT = Path(__file__).resolve().parents[1]
SEEDS = (21, 42, 63)
ANGLES = tuple(range(1001, 1017))
ARMS = ("cfm", "warp")
SHAPES = {"cfm": (127, 200), "warp": (64, 400)}
REPORTED = {
    "cfm": {"rho": (.865, .001, .001), "inside_pct": (.011, .010, .001)},
    "warp": {"rho": (.690, .04, .001), "inside_pct": (9.11, 1.4, .01)},
}
GRID_SHA = "e64a0de34ab0a1bb872564dbd3487904e65701464a5dcf2dfe204e1547fa1a71"
METRICS = ("rho", "inside_pct")


def require(test, message):
    if not test:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(a):
    return sha(np.asarray(a, "<f8", order="C").tobytes())


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n")


def collect(x):
    a = np.asarray(x, dtype=np.float64)
    require(a.ndim == 1 and a.size and np.isfinite(a).all(), "Invalid measurement")
    return dict(mean=float(a.mean()), sd=float(a.std(ddof=0)), n=int(a.size),
                minimum=float(a.min()), maximum=float(a.max()))


def summary(rows):
    return {k: collect([r[k] for r in rows]) for k in METRICS}


def contrast(rows):
    """Larger is better for both signed differences. The labels pair unequal RNG roles."""
    names = {"rho": "rho_gain", "inside_pct": "reduction_pp"}
    summaries = {m: summary(rows[m]) for m in ARMS}
    require(all([r['seed'] for r in rows[m]] == list(SEEDS) for m in ARMS), "Seed order mismatch")
    paired = []
    for left, right in zip(rows["cfm"], rows["warp"], strict=True):
        paired.append(dict(seed=left["seed"], rho_gain=left["rho"]-right["rho"],
                           reduction_pp=right["inside_pct"]-left["inside_pct"]))
    out = {}
    for metric, key in names.items():
        delta = np.array([r[key] for r in paired])
        x, y = [summaries[m][metric]["sd"] for m in ARMS]
        sd = math.hypot(x, y)
        mean = float(delta.mean())
        # Inverse Student CDF at .975 for two degrees of freedom.
        half = math.sqrt(2*.95**2/(1-.95**2))*float(delta.std(ddof=1))/math.sqrt(3)
        out[key] = dict(**collect(delta), sample_sd=float(delta.std(ddof=1)),
                        descriptive_95_t_df2=[mean-half, mean+half],
                        combined_population_sd=sd, sum_population_sd=x+y,
                        exceeds_combined_sd=bool(mean>sd), exceeds_sum_sd=bool(mean>x+y),
                        positive_pairs=int((delta>0).sum()))
    return dict(per_pair=paired, **out)


def assess(rows):
    measured = {m: summary(rows[m]) for m in ARMS}
    pairs = contrast(rows)
    support = (pairs["rho_gain"]["exceeds_combined_sd"]
               and pairs["reduction_pp"]["exceeds_combined_sd"]
               and measured["cfm"]["inside_pct"]["mean"] < 1.)
    all_wins = all(pairs[k]["positive_pairs"]==3 for k in ("rho_gain", "reduction_pp"))
    checks = {}
    for arm in ARMS:
        checks[arm] = {}
        for k, (mu, sigma, unit) in REPORTED[arm].items():
            delta = measured[arm][k]["mean"] - mu
            tol = math.hypot(sigma, measured[arm][k]["sd"]) + unit/2
            checks[arm][k] = dict(measured_minus_reported=delta, tolerance=tol,
                                  compatible=bool(abs(delta)<=tol))
    align = all(v["compatible"] for z in checks.values() for v in z.values())
    tag = "verified" if (support and all_wins and align) else "inconclusive"
    # Automatic falsification is deliberately unavailable. Provenance differences
    # require a separate attribution review before using that stronger label.
    return dict(measured=measured, paired=pairs, agreement=checks,
                direction_supported=bool(support), three_paired_wins_both=all_wins,
                four_compatible_means=align, verdict=tag,
                requires_attribution_review=not support)


def check_report(folder, seed, target):
    r = json.loads((folder/f"run-{seed}.json").read_text())
    require(r["seed"]==seed and int(r["stage"])==seed and r["epochs"]==3000 and
            r["batch"]==2048 and r["parameters"]==725250 and r["latent_seed"]==42
            and r["prepared_steps"]==3000 and r["first_step"]==1, "Unexpected simulation configuration")
    t = r["target"]
    require(t["input_sha256"]==GRID_SHA and t["pmf_sha256_float64_le"]==digest(target)
            and t["zero_sites"]==73 and t["disc"]==[.19,.03,.10], "Simulation target mismatch")
    expected = {f"cfm-{seed}.npz", f"cfm-{seed}-fresh.npz", f"weights-{seed}.npz", f"steps-{seed}.jsonl"}
    if seed==21:
        expected.update([f"warp-{s}.npz" for s in SEEDS]+["warp-fresh.npz"])
    require(set(r["artifact_sha256"])==expected, "Missing or unrecognized output")
    for name, checksum in r["artifact_sha256"].items():
        require(sha((folder/name).read_bytes())==checksum, f"Changed output {name}")
    with np.load(folder/f"weights-{seed}.npz", allow_pickle=False) as model:
        meta = json.loads(str(model["metadata"]))
        require(meta==dict(seed=seed, steps=3000, training=False, batch=2048), "Invalid checkpoint metadata")
        n = 0
        for name in model.files:
            if name == 'metadata':
                continue
            arr = model[name]
            require(name.startswith("w_") and np.isfinite(arr).all(), "Invalid model array")
            n += arr.size
        require(n==r["parameters"], "Incomplete model")
    cache = r.get("cached_assignment_check")
    if cache:
        require(cache["first_recomputed"] and cache["verified_batches"]==3000 and
                cache["start_step"]==1 and cache["end_step"]==3000 and
                len(r["assignment_block_sha256"])==12, "Incomplete split assignment check")
    return r


def train_summary(folder, seed):
    log = (folder/f"steps-{seed}.jsonl").read_text().splitlines()
    require(len(log)==3000, "Wrong number of logged updates")
    records = []
    for step, line in enumerate(log, 1):
        r = json.loads(line)
        require(r["seed"]==seed and r["step"]==step, "Step sequence mismatch")
        require(all(math.isfinite(v) for v in r.values()), "Nonfinite optimization log")
        require(math.isclose(r["loss"], r["cfm"]+5*r["penalty"], rel_tol=2.e-7, abs_tol=5.e-10)
                and 0<=r["jitter_hits"]<=2048 and r["sinkhorn_iters"]>0, "Invalid optimization record")
        require(abs(r["lr"]-.001*(1.+math.cos(math.pi*(step-1)/3000))) < 1.e-11,
                "Different cosine schedule")
        records.append(r)
    inside = sum(r["jitter_hits"] for r in records)
    return dict(seed=seed, n_updates=len(records), jitter_hits=inside, target_draws=len(records)*2048,
                jitter_pct=100*inside/(len(records)*2048), first_loss=records[0]["loss"],
                last_loss=records[-1]["loss"], final_50_mean_loss=float(np.mean([r["loss"] for r in records[-50:]])),
                peak_grad_norm=max(r['grad_norm'] for r in records),
                sinkhorn_iters=collect([r["sinkhorn_iters"] for r in records]),
                sinkhorn_max_stop_error=max(r["sinkhorn_stop_error"] for r in records))


def read_primary(folder, method, seed):
    cycles, count = SHAPES[method]
    with np.load(folder/f"{method}-{seed}.npz", allow_pickle=False) as z:
        p = z["pos"]
        t = z["times"]
        require(str(z["method"])==method and int(z["seed"])==seed and
                np.array_equal(z["domain"], [-1.,1.,-1.,1.]), "Incorrect simulation label")
        require(p.shape==(cycles*count,2) and p.dtype==np.float64 and
                t.shape==(len(p),) and np.isfinite(p).all() and np.isfinite(t).all()
                and np.allclose(t,.01*np.arange(len(p)),rtol=0,atol=1.e-12), "Malformed primary trajectory")
    return p


def matched(xy, method):
    if method=="cfm":
        return xy[:12800]
    if method=="warp":
        return xy[::2]
    raise ValueError(method)


def cycle_info(xy, method):
    cycles, count = SHAPES[method]
    a = xy.reshape(cycles,count,2)
    hits = in_disc(xy).reshape(cycles,count)
    left = a[:,0:100] if method=="cfm" else a[:,1:200]
    right = a[:,100:][:,::-1] if method=="cfm" else a[:,201:][:,::-1]
    diff = np.max(np.abs(left-right),axis=2)
    return dict(cycles=cycles, points_per_cycle=count, cycles_with_hits=int(hits.any(axis=1).sum()),
                mirror_pairs=int(diff.size), mirrored_within_1e_6=int((diff<=1.e-6).sum()),
                max_mirror_difference=float(diff.max()), hits_by_cycle=hits.sum(axis=1).tolist())


def fresh(path, method, pmf):
    with np.load(path,allow_pickle=False) as f:
        xy = f["pos"]
        require(np.array_equal(f["seeds"],ANGLES) and
                xy.shape==(16, math.prod(SHAPES[method]), 2), "Invalid fresh-angle controls")
    rows = [dict(angle_seed=s, **score(y,pmf)) for s,y in zip(ANGLES,xy,strict=True)]
    return dict(rows=rows, summary=summary(rows), zero_hit_draws=sum(r["inside"]==0 for r in rows))


def summarize(folder, pmf):
    """Validate source, complete training and all primary/fresh files before issuing a result."""
    grid = ROOT/"data/milano_grid_corrected.npy"
    require(sha(grid.read_bytes())==GRID_SHA, "Unrecognized activity")
    rebuilt = reconstruct(np.load(grid,allow_pickle=False))
    np.testing.assert_allclose(rebuilt,pmf,rtol=0.,atol=1.e-17)
    reports = [check_report(folder,s,pmf) for s in SEEDS]
    updates = [train_summary(folder,s) for s in SEEDS]
    arms = {m:[] for m in ARMS}
    equal = {m:[] for m in ARMS}
    coarse = {m:[] for m in ARMS}
    cycles = {m:[] for m in ARMS}
    small = pmf.reshape(50,2,50,2).sum(axis=(1,3))
    for m in ARMS:
        for s in SEEDS:
            xy = read_primary(folder,m,s)
            arms[m].append(dict(seed=s, pos_sha256_le=digest(xy), **score(xy,pmf)))
            cycles[m].append(dict(seed=s, **cycle_info(xy,m)))
            equal[m].append(dict(seed=s, **score(matched(xy,m), pmf)))
            coarse[m].append(dict(seed=s, **score(xy,small)))
    angles = {"warp": fresh(folder/"warp-fresh.npz","warp",pmf)}
    observations = []
    for seed in SEEDS:
        trial = fresh(folder/f"cfm-{seed}-fresh.npz","cfm",pmf)
        angles[f"cfm-{seed}"] = trial
        contrasts = []
        for m, b in zip(trial["rows"], angles["warp"]["rows"], strict=True):
            contrasts.append(dict(angle_seed=m["angle_seed"], rho_gain=m["rho"]-b["rho"],
                                  reduction_pp=b["inside_pct"]-m["inside_pct"]))
        observations.append(dict(seed=seed, shared_baseline=True,
                                 higher_rho=sum(x["rho_gain"]>0 for x in contrasts),
                                 lower_inside=sum(x["reduction_pp"]>0 for x in contrasts),
                                 both=sum(x["rho_gain"]>0 and x["reduction_pp"]>0 for x in contrasts),
                                 differences=contrasts))
    controls = dict(fresh=angles, fresh_comparison=observations, dependence=cycles, training=updates)
    for key, ledger in (("equal_12800",equal), ("coarse_50",coarse)):
        controls[key] = dict(rows=ledger, measured={m:summary(ledger[m]) for m in ARMS},
                             paired=contrast(ledger))
    reported = {m:{k:dict(mean=mu,sd=sd,printed_unit=p) for k,(mu,sd,p) in vals.items()}
                for m,vals in REPORTED.items()}
    matching = sum(r.get("cached_assignment_check",{}).get("cpu_sampling_ot_s",0.) for r in reports)
    workers = sum(r["worker_seconds"] for r in reports)
    return dict(claim_id="2605.13063/table-1", arxiv_version="v1", entrypoint="python reproduce.py",
                title="Milano single-disc simulation", reported=reported, per_seed=arms, **assess(arms),
                seeds=list(SEEDS), controls=controls, target=reports[0]["target"],
                control_angle_seeds=list(ANGLES), hardware=reports[0]["environment"]["hardware"],
                runtime_min=(matching+workers)/60,
                runtime_basis="Sum of worker computation including matching and angle controls, excluding startup. Not wall time.",
                units=dict(rho="Pearson over 10,000 cells", inside_pct="percent of all sampled positions",
                           reduction_pp="percentage points", sd="population across three labels unless stated"),
                provenance=dict(grid_sha256=GRID_SHA,protocol_sha256=sha((ROOT/"PROTOCOL.md").read_bytes()),
                                reports_sha256={str(s):sha((folder/f"run-{s}.json").read_bytes()) for s in SEEDS}))


def compare_json(expected, actual, path="$"):
    """Cross-platform tolerance only for floating-point roundoff, never counts."""
    if isinstance(expected,dict):
        require(isinstance(actual,dict) and expected.keys()==actual.keys(), path+" keys")
        for key,value in expected.items():
            compare_json(value,actual[key],path+"."+key)
    elif isinstance(expected,list):
        require(isinstance(actual,list) and len(expected)==len(actual),path+" list")
        for i,item in enumerate(expected):
            compare_json(item,actual[i],f"{path}[{i}]")
    elif isinstance(expected,float):
        require(isinstance(actual,(float,int)) and math.isclose(expected,actual,rel_tol=1e-11,abs_tol=1e-11),
                f"{path} expected {expected}, got {actual}")
    else:
        require(type(actual) is type(expected) and actual==expected,f"{path} expected {expected}, got {actual}")


def display(data):
    for arm in ARMS:
        print(arm)
        for r in data["per_seed"][arm]:
            print(f"  {r['seed']:2}    rho {r['rho']:.8f}    inside {r['inside']:4}/{r['n']} = "
                  f"{r['inside_pct']:.8f}%    outside square {r['outside_square']}")
        for key in METRICS:
            r = data["reported"][arm][key]
            q = data["measured"][arm][key]
            print(f"  {key:12} reported {r['mean']:.6f} ± {r['sd']:.6f}   "
                  f"measured {q['mean']:.6f} ± {q['sd']:.6f}   compatible "
                  f"{data['agreement'][arm][key]['compatible']}")
    for key in ("rho_gain","reduction_pp"):
        z = data["paired"][key]
        print(f"{key} {z['mean']:.8f}, combined SD {z['combined_population_sd']:.8f}, "
              f"positive pairs {z['positive_pairs']}/3, descriptive interval {z['descriptive_95_t_df2']}")
    for k,v in data["controls"]["fresh"].items():
        x,y=(v["summary"][m] for m in METRICS)
        print(f"16 new angles, {k}    rho [{x['minimum']:.6f}, {x['maximum']:.6f}]    "
              f"inside [{y['minimum']:.6f}, {y['maximum']:.6f}]%    zero-hit {v['zero_hit_draws']}/16")
    print("Directional support",data["direction_supported"],"joint verdict",data["verdict"])
