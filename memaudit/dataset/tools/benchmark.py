"""Full paired study. Raw rows are compressed CSV, with input JSONL by stream."""

import csv
import gzip
import io
import json
import random
import sys
import time
from collections import defaultdict
from contextlib import contextmanager
from itertools import product
from os import chdir
from pathlib import Path

from generate import generate
from replay import POLICIES, replay, validate

chdir(Path(__file__).resolve().parent)
DEST = Path("results")
DEST.mkdir(exist_ok=True)
DIMS = ["changed", "order", "noise", "slots", "price", "policy", "tick"]
MAIN = (5, "mix", 8, 4, 1)


@contextmanager
def csvfile(path):
    with (
        open(path, "wb") as sink,
        gzip.GzipFile(filename="", fileobj=sink, mode="wb", mtime=0) as g,
        io.TextIOWrapper(g, newline="") as f,
    ):
        yield csv.writer(f, lineterminator="\n")


def bench(seeds, label):
    start = time.monotonic()
    groups = defaultdict(list)
    prefix = DEST / label
    count = 0
    fields = None
    with (
        csvfile(str(prefix) + ".csv.gz") as writer,
        open(str(prefix) + ".jsonl", "w") as inputs,
    ):
        for seed in seeds:
            for n, order in product([2, 5, 8], ["first", "mix", "last", "none"]):
                noise = 0 if order == "none" else 8
                t = generate(seed, n, "mix" if not noise else order, noise)
                validate(t)
                inputs.write(
                    json.dumps([seed, n, order, t], separators=(",", ":")) + "\n"
                )
                for b, price, policy in product([2, 4, 8, 16], [1, 2], POLICIES):
                    for tick, row in enumerate(
                        replay(t, policy, b, price, validate_input=False), 1
                    ):
                        if fields is None:
                            fields = list(row)
                            writer.writerow(["seed"] + DIMS + fields)
                        condition = (n, order, noise, b, price, policy, tick)
                        values = tuple(row.values())
                        groups[condition].append(values)
                        writer.writerow([seed, *condition, *values])
                        count += 1
                        assert row["active"] + row["revoked"] == 8 + noise * tick // 2
                        assert (
                            row["done"] + row["miss"] + row["stale"] + row["cancelled"]
                            == row["active"] + row["revoked"]
                        )
                        assert not row["unknown"] and row["used"] <= b
                        if policy in ("silent", "closed", "guard", "free_guard"):
                            assert not row["stale"], (seed, condition, row)
                        if policy == "original":
                            assert row["stale"] == n
                        if policy == "silent":
                            assert not row["done"]
            if (seed + 1) % 25 == 0:
                print("completed through", seed, flush=True)
    assert count == len(seeds) * 12 * 8 * len(POLICIES) * 2
    means = {}
    with open(str(prefix) + "_means.csv", "w") as f:
        w = csv.writer(f)
        w.writerow(DIMS + fields)
        for k, v in groups.items():
            assert len(v) == len(seeds)
            a = [sum(col) / len(v) for col in zip(*v)]
            w.writerow([*k, *a])
            means[k] = dict(zip(fields, a))
    print(
        label,
        len(seeds),
        "seeds",
        len(groups),
        "cells",
        count,
        "tick rows",
        round(time.monotonic() - start, 3),
        "seconds",
    )
    return groups, means, fields


def analyze(raw, means, fields):
    rng = random.Random(7193)
    ids = [[rng.randrange(200) for _ in range(200)] for _ in range(5000)]

    def estimate(d):
        boot = sorted(sum(d[i] for i in draw) / len(d) for draw in ids)
        return dict(
            mean=sum(d) / len(d),
            ci=[boot[124], boot[4874]],
            positive=sum(x > 0 for x in d),
            negative=sum(x < 0 for x in d),
        )

    summary = {p: means[MAIN + (p, 2)] for p in POLICIES}
    contrasts = {}
    for p in ["latest", "protected", "closed", "free_guard"]:
        contrasts[p] = {}
        for name in ["stale", "done", "cancelled", "retained"]:
            j = fields.index(name)
            diff = [
                a[j] - b[j]
                for a, b in zip(raw[MAIN + ("guard", 2)], raw[MAIN + (p, 2)])
            ]
            contrasts[p][name] = estimate(diff)
    sensitivity = []
    for key in means:
        if key[-2:] != ("guard", 2):
            continue
        config = key[:5]
        cell = dict(zip(DIMS, config))
        for p in ("guard", "free_guard", "latest", "protected", "closed"):
            for m in ["done", "stale", "locked"]:
                cell[p + "_" + m] = means[config + (p, 2)][m]
        sensitivity.append(cell)
    result = dict(
        primary=list(MAIN),
        seeds=[1000, 1199],
        means=summary,
        guard_minus=contrasts,
        sensitivity=sensitivity,
    )
    Path("results.json").write_text(json.dumps(result, indent=2) + "\n")
    Path("results/view.js").write_text("const data=" + json.dumps(result) + ";\n")
    print(
        json.dumps(
            dict(primary=result["primary"], means=summary, guard_minus=contrasts),
            indent=2,
        )
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    print(sys.version)
    if "--dev" in sys.argv:
        bench(range(16), "dev")
    else:
        analyze(*bench(range(1000, 1200), "test"))
