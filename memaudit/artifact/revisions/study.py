"""Paired recovery experiment. See PROTOCOL.md."""

import csv
import gzip
import io
import itertools
import json
import random
import sys
import time
import unittest
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

from recovery import BUDGETS, POLICIES, paired, simulate


@contextmanager
def compressed(path):
    with (
        open(path, "wb") as raw,
        gzip.GzipFile(fileobj=raw, filename="", mode="wb", mtime=0) as out,
        io.TextIOWrapper(out, newline="") as text,
    ):
        yield csv.writer(text, lineterminator="\n")


def contrast(col):
    r = random.Random(2605)
    n = len(col)
    values = sorted(sum(col[r.randrange(n)] for _ in range(n)) / n for j in range(5000))
    return dict(mean=sum(col) / n, lo=values[124], hi=values[4874], n=n)


def run(root):
    root.mkdir(exist_ok=True, parents=True)
    groups = defaultdict(list)
    fields = None
    dims = ["arm", "budget", "width", "policy", "tick"]
    with (
        compressed(root / "recovery.csv.gz") as wr,
        (root / "recovery.jsonl").open("w") as src,
    ):
        for seed in range(20000, 20128):
            for arm, t in paired(seed):
                src.write(json.dumps([seed, arm, t], separators=(",", ":")) + "\n")
                for budget, width, policy in itertools.product(
                    BUDGETS, [1, 2], POLICIES
                ):
                    rows = simulate(t, policy, budget, width)
                    for tick, row in enumerate(rows, 1):
                        if not fields:
                            fields = list(row)
                            wr.writerow(["seed", *dims, *fields])
                        assert row["active"] == 3
                        if (
                            policy in ("reserved", "directory", "silent")
                            or arm in ("duplicate", "ordered")
                            or tick == 1
                        ):
                            assert row["stale"] == 0
                        if budget >= 6 * (width + 1) and policy in (
                            "resident",
                            "reserved",
                            "directory",
                        ):
                            assert row["stale"] == 0 and row["done"] == 3
                        key = (arm, budget, width, policy, tick)
                        groups[key].append(tuple(row.values()))
                        wr.writerow([seed, *key, *row.values()])
    assert len(groups) == 4 * 5 * 2 * 6 * 2 and all(
        len(x) == 128 for x in groups.values()
    )
    means = {}
    with (root / "recovery_means.csv").open("w") as f:
        w = csv.writer(f)
        w.writerow([*dims, *fields])
        for k, vals in groups.items():
            avg = [sum(a) / 128 for a in zip(*vals)]
            means[k] = dict(zip(fields, avg))
            w.writerow([*k, *avg])

    def difference(p, a, q, b, metric):
        i = fields.index(metric)
        return contrast(
            [
                x[i] - y[i]
                for x, y in zip(
                    groups[a, 8, 1, p, 2], groups[b, 8, 1, q, 2], strict=True
                )
            ]
        )

    comparisons = {}
    for p, q, b in [(p, p, "ordered") for p in POLICIES] + [
        ("resident", "tagged", "replay"),
        ("directory", "resident", "replay"),
        ("directory", "reserved", "replay"),
    ]:
        comparisons[p + "_replay_minus_" + q + "_" + b] = {
            m: difference(p, "replay", q, b, m) for m in ["done", "stale"]
        }
    summary = dict(
        primary={p: means["replay", 8, 1, p, 2] for p in POLICIES},
        comparisons=comparisons,
        cells=[dict(zip(dims, k), **v) for k, v in means.items() if k[-1] == 2],
    )
    (root / "recovery_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("512 paired streams, 61,440 tick rows. Primary means and contrasts:")
    print(
        json.dumps(dict(primary=summary["primary"], comparisons=comparisons), indent=2)
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    start = time.monotonic()
    print(sys.version)
    root = Path(__file__).resolve().parent
    tests = unittest.defaultTestLoader.discover(str(root), pattern="test_recovery.py")
    if not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful():
        raise SystemExit(1)
    run(root / "results")
    print("elapsed", time.monotonic() - start)
