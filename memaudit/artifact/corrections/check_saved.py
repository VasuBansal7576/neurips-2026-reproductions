"""Read-only cross-check of saved evidence. No writer imports or policy execution."""
import csv
import gzip
import itertools
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path

from cases import ARMS, ROOT, SIZE, materialize, read
from verify import paired_inputs, same_prefix, verify_run

WRITERS = set("silent compact arrival version fuzzy confirm recent priority".split())


def audit_partition(split, folder):
    sources = {line["seed"]: line for line in read(split)}
    totals = defaultdict(Counter)
    observations = {}
    seen = set()
    with gzip.open(folder / (split + ".jsonl.gz"), "rt") as f:
        for seed, batch in itertools.groupby(map(json.loads, f), lambda row: row["seed"]):
            assert seed not in seen
            seen.add(seed)
            arms = {arm: materialize(sources[seed], arm) for arm in ARMS}
            paired_inputs(arms, sources[seed])
            runs = {arm: {name: [] for name in WRITERS} for arm in ARMS}
            for row in batch:
                arm, writer, tick = row.pop("arm"), row.pop("policy"), row["tick"]
                assert row.pop("seed") == seed
                runs[arm][writer].append(row)
                values = {k: row[k] for k in ("cap", "used", "peak", "edits", "metadata", "ceiling")}
                for clock in ("issued", "delivered"):
                    for metric, value in row[clock].items():
                        values[clock + "_" + metric] = value
                assert all(type(x) is int and x >= 0 for x in values.values())
                totals[arm, writer, tick].update(values)
                if tick == 3:
                    observations[seed, arm, writer] = values
            for arm, writers in runs.items():
                for name, rows in writers.items():
                    verify_run(arms[arm], name, rows)
            same_prefix(runs)
    assert seen == set(sources)
    assert len(totals) == len(ARMS) * len(WRITERS) * 4
    count = len(totals)
    with (folder / (split + "_means.csv")).open() as f:
        for row in csv.DictReader(f):
            key = (row.pop("arm"), row.pop("policy"), int(row.pop("tick")))
            obs = totals.pop(key)
            assert int(row.pop("lineages")) == len(seen)
            assert set(row) == set(obs)
            assert all(math.isclose(float(x) * len(seen), obs[k], abs_tol=1e-10)
                       for k, x in row.items())
    assert not totals
    print(f"PASS {split}: {len(seen)} lineages, {count} cells, every stored byte and outcome")
    return list(sources), observations


def primary(seeds, observations, folder):
    """Independent percentile check using counts rather than a resampled outcome list."""
    r = random.Random(60419)
    n = len(seeds)
    hist = [Counter(r.choice(seeds) for _ in range(n)) for _ in range(4096)]
    doc = json.loads((folder / "contrasts.json").read_text())
    assert (doc["n"], doc["tick"], doc["indices"]) == (n, 3, [102, 3993])
    assert n == SIZE["heldout"] and len(doc["pairs"]) == 22
    tested = {}
    for pair in doc["pairs"].values():
        for m, result in pair["differences"].items():
            delta = {s: observations[s, *pair["left"]][m] - observations[s, *pair["right"]][m]
                     for s in seeds}
            v = tuple(delta.values())
            assert sum(v) / n == result["mean"]
            assert sum(x < 0 for x in v) == result["negative"]
            assert sum(x > 0 for x in v) == result["positive"]
            assert v.count(0) == result["zero"]
            if v not in tested:
                vals = sorted(sum(delta[k] * c for k, c in sample.items()) / n for sample in hist)
                tested[v] = vals[102], vals[3993]
            assert (result["lo"], result["hi"]) == tested[v]
    print("PASS 22 paired contrasts, all means, directions and 4096-draw interval endpoints")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    folder = ap.parse_args().out
    audit_partition("dev", folder)
    primary(*audit_partition("heldout", folder), folder)
