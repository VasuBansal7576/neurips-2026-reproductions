"""Matched comparisons. One observation per lineage, shared resampling indices."""
import csv
import gzip
import io
import json
import random
from collections import Counter, defaultdict
from functools import lru_cache

from cases import ARMS, ROOT, SIZE, digest, encoded, materialize, read
from grade import adjudicate
from memory import POLICIES, Policy
from verify import paired_inputs, same_prefix, verify_run

# Labels, left intervention and policy, right intervention and policy.
PAIRS = (
    ("inversion", "inverted", "arrival", "late", "arrival"),
    ("version_check", "inverted", "version", "inverted", "arrival"),
    ("legal_order", "legal", "version", "late", "version"),
    ("tag_control", "late", "version", "late", "arrival"),
    ("full_inversion", "wide_inverted", "arrival", "wide", "arrival"),
    ("fuzzy_near", "late", "fuzzy", "far", "fuzzy"),
    ("exact_near", "late", "version", "far", "version"),
    ("inverted_near", "inverted", "fuzzy", "inverted_far", "fuzzy"),
    ("exact_repair", "late", "version", "late", "fuzzy"),
    ("confirm_late", "late", "confirm", "late", "version"),
    ("confirm_steady", "steady", "confirm", "steady", "version"),
    ("priority_late", "late", "priority", "late", "confirm"),
    ("priority_steady", "steady", "priority", "steady", "confirm"),
    ("gate_recent", "late", "priority", "late", "recent"),
    ("delay", "late", "version", "on_time", "version"),
    ("history", "late", "version", "low", "version"),
    ("shrink", "late", "version", "wide", "version"),
    ("bitmap", "late", "compact", "late", "version"),
    ("twin", "late", "version", "steady", "version"),
    ("wide_twin", "wide", "version", "wide_steady", "version"),
    ("wide_confirm", "wide", "confirm", "wide", "version"),
    ("wide_confirm_steady", "wide_steady", "confirm", "wide_steady", "version"),
)
METRICS = ("issued_valid", "issued_stale", "issued_wrong", "issued_revoked",
           "issued_abstain", "issued_miss", "delivered_stale", "delivered_valid",
           "delivered_stops", "delivered_saved", "used", "edits")


def flat(row):
    a = {k: v for k, v in row.items() if type(v) is int and k != "tick"}
    for ref in ("issued", "delivered"):
        for key, value in row[ref].items():
            a[ref + "_" + key] = value
    return a


def resampler(n):
    r = random.Random(60419)
    draws = [tuple(r.randrange(n) for _ in range(n)) for _ in range(4096)]

    @lru_cache(maxsize=None)
    def summary(x):
        assert len(x) == n
        if len(set(x)) == 1:
            lo = hi = x[0]
        else:
            totals = sorted(sum(x[i] for i in sample) for sample in draws)
            lo, hi = totals[102] / n, totals[3993] / n
        return dict(mean=sum(x) / n, lo=lo, hi=hi, negative=sum(v < 0 for v in x),
                    zero=x.count(0), positive=sum(v > 0 for v in x))
    return summary


def contrast(groups):
    out = {}
    n = SIZE["heldout"]
    stats = resampler(n)
    for label, a, p, b, q in PAIRS:
        left = groups[a, p, 3]
        right = groups[b, q, 3]
        assert len(left) == n and list(left) == list(right)
        pairs = {}
        for m in METRICS:
            delta = tuple(left[i][m] - right[i][m] for i in left)
            pairs[m] = stats(delta)
        out[label] = dict(left=[a, p], right=[b, q], differences=pairs)
    return dict(tick=3, n=n, unit="lineage", seed=60419, draws=4096,
                indices=[102, 3993], pairs=out)


def run(split):
    groups = defaultdict(dict)
    counters = Counter()
    buffer = io.BytesIO()
    with gzip.GzipFile(filename="", mode="wb", fileobj=buffer, compresslevel=4, mtime=0) as raw:
        for line in read(split):
            arms = {a: materialize(line, a) for a in ARMS}
            paired_inputs(arms, line)
            runs = {a: {} for a in ARMS}
            for a, case in arms.items():
                for policy in POLICIES:
                    rows = adjudicate(case, Policy(policy), snapshots=True)
                    verify_run(case, policy, rows)
                    runs[a][policy] = rows
                    for row in rows:
                        k = a, policy, row["tick"]
                        groups[k][line["seed"]] = flat(row)
                        counters["ticks"] += 1
                        counters["states"] += len(row["states"])
                        record = dict(seed=line["seed"], arm=a, policy=policy, **row)
                        raw.write((encoded(record) + "\n").encode())
            same_prefix(runs)
    assert len(groups) == len(ARMS) * len(POLICIES) * 4
    f = io.StringIO()
    writer = csv.writer(f, lineterminator="\n")
    keys = list(next(iter(next(iter(groups.values())).values())))
    writer.writerow(["arm", "policy", "tick", "lineages", *keys])
    for k, observations in groups.items():
        n = len(observations)
        assert n == SIZE[split]
        writer.writerow([*k, n, *(sum(x[m] for x in observations.values()) / n for m in keys)])
    print(split, SIZE[split], "lineages,", counters["ticks"], "decision rows,",
          counters["states"], "post-operation states independently verified")
    results = {split + ".jsonl.gz": buffer.getvalue(), split + "_means.csv": f.getvalue().encode()}
    if split == "heldout":
        report = contrast(groups)
        results["contrasts.json"] = (json.dumps(report, indent=2, allow_nan=False) + "\n").encode()
        print("tick 3, difference of means [paired 95% percentile interval]")
        for key, pair in report["pairs"].items():
            values = []
            for name in ("delivered_stale", "issued_stale", "issued_valid"):
                d = pair["differences"][name]
                values.append(f"{name} {d['mean']:.3f} [{d['lo']:.3f}, {d['hi']:.3f}]")
            print(key, *values)
    return results


def commit(results, dest):
    """Regenerate missing output. Refuse to replace different existing evidence."""
    dest.mkdir(exist_ok=True, parents=True)
    for name, data in results.items():
        path = dest / name
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"output differs from archived evidence: {name}")
    for name, data in results.items():
        path = dest / name
        if not path.exists():
            path.write_bytes(data)
        print(digest(data), name)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("partition", choices=SIZE)
    ap.add_argument("--out", type=type(ROOT), default=ROOT / "results")
    args = ap.parse_args()
    commit(run(args.partition), args.out)
