"""Complete offline run. Usage: python3.12 -B reproduce.py"""

import csv
import json
import platform
import random
import sys
import time
from collections import defaultdict
from os import chdir
from pathlib import Path
from statistics import mean

import audit
import experiment
import orders
from model import METHODS, B, build

chdir(Path(__file__).resolve().parent)
dest = Path("results")
dest.mkdir(exist_ok=True)


def dump(path, x):
    Path(path).write_text(json.dumps(x, indent=2) + "\n")


def sweep(ref):
    choices = orders.masks()
    dump(dest / "schedules.json", choices)
    counts = orders.frequencies(choices)
    series = defaultdict(list)
    alt = 0
    with (
        open(dest / "packages.jsonl", "w") as p,
        open(dest / "outcomes.jsonl", "w") as o,
        open(dest / "order_outcomes.csv", "w") as f,
    ):
        wr = csv.writer(f)
        wr.writerow(["seed", "mask", "budget", "ratio", "invalid"])
        for s in range(500):
            pkg, res = experiment.run(s, ref)
            p.write(json.dumps(pkg, separators=(",", ":")) + "\n")
            series["charge"].append(sum(x["cost"] for x in pkg["candidates"]))
            for (b, m), row in res.items():
                o.write(json.dumps(row, separators=(",", ":")) + "\n")
                alt += int("alternative_reference_witness" in row)
                for field in (
                    "ratio",
                    "invalid",
                    "current",
                    "stale",
                    "reference_ratio",
                ):
                    if field in row:
                        series[b, m, field].append(row[field])
            rows, w = build(s)
            for b, vals in orders.census(
                rows, w, s, res, choices, counts, lambda *t: wr.writerow([s, *t])
            ):
                for pilot in (0, 1):
                    hist = counts[b, pilot]
                    a = sum(vals[k][0] * n for k, n in hist.items()) / hist.total()
                    series[b, pilot, "mean"].append(a)
                    series[b, pilot, "delta"].append(
                        a - res[b, "density_only"]["ratio"]
                    )
                    for op in (min, max):
                        series[b, pilot, op.__name__].append(
                            op(vals[k][0] for k in hist)
                        )
                    for z in range(3):
                        series[b, pilot, z].append(
                            sum(n for k, n in hist.items() if vals[k][1] == z)
                        )
            if s % 50 == 49:
                print("complete", s + 1, "packages", flush=True)
    print(alt, "tied alternate witnesses")
    return series, alt


def aggregate(series, ref, alt):
    paper = json.loads(Path("paper.json").read_text())
    rng = random.Random(0)
    samples = [[rng.randrange(500) for _ in range(500)] for _ in range(1000)]

    def ci(a):
        assert len(a) == 500
        r = sorted(sum(a[i] for i in draw) / 500 for draw in samples)
        return [r[24], r[975]]

    base = mean(series["charge"])
    fractions = [round(base * x) for x in (0.01, 0.02, 0.05, 0.1, 0.2)]
    assert fractions == [1, 2, 4, 8, 16]
    print("mean all candidate cost", base, "mapped", fractions)
    table = []
    schedule = []
    for bidx, b in enumerate(B):
        for m in METHODS + (
            "drop_marker",
            "drop_joint",
            "global_density",
            "gated_density",
            "value",
        ):
            a = series[b, m, "ratio"]
            stats = {
                k: mean(series[b, m, k])
                for k in ("ratio", "invalid", "current", "stale")
            }
            stats["ci"] = ci(a)
            if m in METHODS:
                y0, y1 = paper["axis_y"]
                paper_value = (
                    1.0 if m == "opt" else (y0 - paper["page6_y"][m][bidx]) / (y0 - y1)
                )
                code = series[b, m, "reference_ratio"]
                stats.update(
                    figure=paper_value,
                    delta=stats["ratio"] - paper_value,
                    code=mean(code),
                )
                assert abs(stats["delta"]) < 1e-5, (b, m, stats)
                assert all(
                    abs(v - x) < 1e-10
                    for v, x in zip(stats["ci"], ref._bootstrap_mean_ci(code))
                )
            print(b, m, *(round(stats[k], 6) for k in ("ratio", "invalid", "current")))
            table.append(dict(budget=b, method=m, **stats))
        for pilot in (0, 1):

            def get(k):
                return series[b, pilot, k]

            assert all(len(set(get(k))) == 1 for k in range(3))
            schedule.append(
                dict(
                    budget=b,
                    orders=35 if pilot else 1260,
                    hist=[get(k)[0] for k in range(3)],
                    **{k: mean(get(k)) for k in ("min", "mean", "max", "delta")},
                    ci_delta=ci(get("delta")),
                )
            )
    print(schedule)
    text = paper["section4"]

    def col(m, k):
        return [x[k] for x in table if x["method"] == m]

    d = col("density_only", "ratio")[:3]
    checks = [
        list(map(lambda x: round(x, 3), col("no_tombstone_opt", "ratio")))
        == text["no_tombstone_opt"],
        [round(min(d), 3), round(max(d), 3)] == text["density_only_range"],
        col("density_only", "invalid")[:3] == text["density_invalidation"],
        col("oracle_gvt", "invalid") == text["gvt_invalidation"],
    ]
    assert all(checks)
    return dict(
        claim_id="2605.02199v1 Figure 2 / Section 4",
        verdict="verified",
        reported=text,
        hardware="Apple M4, 16 GiB, macOS 26.2 arm64",
        runtime_seconds_first_sweep=61.95651433290914,
        entrypoint="reproduce.py",
        measured=dict(
            no_tombstone_opt=col("no_tombstone_opt", "ratio"),
            density_only=col("density_only", "ratio"),
            density_invalidation=col("density_only", "invalid"),
            gvt_invalidation=col("oracle_gvt", "invalid"),
        ),
        tolerance="Section 4 printed precision; vector digitization 1e-5; floating arithmetic 1e-10",
        command="python3.12 -B reproduce.py",
        seeds=500,
        mean_candidate_cost=base,
        fractional_mapping=fractions,
        alternate_witnesses=alt,
        comparisons=table,
        orders=schedule,
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    t = time.monotonic()
    print(sys.version, platform.system(), platform.machine(), flush=True)
    import unittest

    suite = unittest.defaultTestLoader.discover(".", pattern="test_*.py")
    if not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful():
        raise SystemExit(1)
    ref = audit.pinned()
    data, alt = sweep(ref)
    results = aggregate(data, ref, alt)
    dump("results.json", results)
    from graphics import render

    render(results)
    print("PASS, elapsed seconds", time.monotonic() - t)
