"""Read and verify Afterwrite records locally using only the Python standard library."""

import argparse
import gzip
import hashlib
import itertools
import json
from collections import Counter
from pathlib import Path

from tools import recovery, replay

ROOT = Path(__file__).resolve().parent
SPLITS = ("development", "grouped", "transfer", "recovery")


def path(split, kind):
    if split not in SPLITS:
        raise ValueError("unknown split")
    return (
        ROOT
        / "data"
        / (kind + "-" + split + (".jsonl.gz" if kind == "scores" else ".jsonl"))
    )


def decode(row):
    events = []
    for e in row["events"]:
        if set(e) != {"kind", "key", "version", "route"}:
            raise ValueError("invalid event columns")
        if e["kind"] == "change":
            events.append({k: e[k] for k in ("key", "version", "route")})
        elif e["kind"] in ("tick", "restart") and (
            e["key"],
            e["version"],
            e["route"],
        ) == ("", 0, None):
            events.append(e["kind"])
        else:
            raise ValueError("invalid event")
    t = dict(base={r["key"]: r["route"] for r in row["base"]}, events=events)
    if len(t["base"]) != len(row["base"]):
        raise ValueError("base key collision")
    if row["suite"] == "recovery":
        recovery.validate(t)
    else:
        replay.validate(t)
    raw = json.dumps(t, sort_keys=True, separators=(",", ":")).encode()
    if hashlib.sha256(raw).hexdigest() != row["stream_id"]:
        raise ValueError("changed stream")
    return t


def streams(split):
    with path(split, "streams").open() as f:
        for line in f:
            row = json.loads(line)
            yield row, decode(row)


def origins(split):
    with path(split, "origins").open() as f:
        for line in f:
            yield json.loads(line)


def scores(split, stream_id=None):
    with gzip.open(path(split, "scores"), "rt") as f:
        for r in map(json.loads, f):
            if stream_id is None or r["stream_id"] == stream_id:
                yield r


def select(split, seed, arm, changed=0):
    pick = next(
        (
            r
            for r in origins(split)
            if (r["seed"], r["arm"], r["changed"]) == (seed, arm, changed)
        ),
        None,
    )
    if not pick:
        raise ValueError("no such origin")
    return next(
        (row, t) for row, t in streams(split) if row["stream_id"] == pick["stream_id"]
    )


def check():
    if not __debug__:
        raise RuntimeError("do not use -O")
    audit = json.loads((ROOT / "audit.json").read_text())
    seen = set()
    groups = set()
    all_seeds = {}
    n = 0
    for split in SPLITS:
        ids = {}
        counts = Counter()
        for row, t in streams(split):
            h = row["stream_id"]
            assert h not in seen and h not in ids and row["group_id"] not in groups
            ids[h] = row["group_id"]
            counts[h] = row["source_count"]
        assert len(ids) == audit["release"][split]["streams"]
        for src in origins(split):
            h = src["stream_id"]
            assert (
                ids[h]
                == src["group_id"]
                == all_seeds.setdefault(src["seed"], src["group_id"])
            )
            counts[h] -= 1
        assert all(v == 0 for v in counts.values())
        groups.update(ids.values())
        seen.update(ids)
        score_count = 0
        checked = set()
        if split == "recovery":
            dims = [recovery.BUDGETS, (1, 2), recovery.POLICIES, (1, 2)]
        else:
            dims = [
                (2, 4, 8, 16),
                (1, 2),
                replay.POLICIES + (("ignore_lock",) if split == "transfer" else ()),
                range(1, 33 if split == "transfer" else 3),
            ]
        expected = set(itertools.product(*dims))
        with gzip.open(path(split, "scores"), "rt") as f:
            for sid, records in itertools.groupby(
                map(json.loads, f), key=lambda row: row["stream_id"]
            ):
                assert sid not in checked
                checked.add(sid)
                keys = set()
                for row in records:
                    assert row["group_id"] == ids[sid]
                    b = row.get("budget", row.get("slots"))
                    k = (
                        b,
                        row.get("width", row.get("price")),
                        row["policy"],
                        row["tick"],
                    )
                    assert k not in keys
                    keys.add(k)
                    assert 0 <= row["used"] <= row.get("billed", b) <= b
                    if split == "recovery":
                        assert row["stale"] == row["revoked_sends"] + row["wrong_route"]
                        assert (
                            row["done"] + row["miss"] + row["stale"] + row["stopped"]
                            == 6
                        )
                    else:
                        assert (
                            row["active"] + row["revoked"]
                            == row["done"]
                            + row["miss"]
                            + row["stale"]
                            + row["cancelled"]
                        )
                    score_count += 1
                assert keys == expected
        assert checked == set(ids) and score_count == audit["score_rows"][split]
        n += score_count
        print(split, len(ids), "distinct streams", score_count, "verified scores")
    print(len(seen), "disjoint complete streams", len(groups), "groups", n, "scores")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--split", choices=SPLITS, default="recovery")
    parser.add_argument("--seed", type=int, default=20000)
    parser.add_argument("--arm", default="replay")
    parser.add_argument("--changed", type=int, default=0)
    parser.add_argument("--export", action="store_true")
    args = parser.parse_args()
    if args.check:
        check()
    else:
        row, trace = select(args.split, args.seed, args.arm, args.changed)
        if args.export:
            print(json.dumps(trace, indent=2))
        else:
            print(row["stream_id"])
            for j, e in enumerate(trace["events"]):
                print(
                    j,
                    e
                    if isinstance(e, str)
                    else f"{e['key']} v{e['version']} → {e['route'] or 'stop'}",
                )
            print("B=8, unit cost, final tick")
            last = trace["events"].count("tick")
            for x in scores(args.split, row["stream_id"]):
                if (
                    x.get("slots", x.get("budget")) == 8
                    and x.get("width", x.get("price")) == 1
                    and x["tick"] == last
                ):
                    print(
                        x["policy"],
                        "done",
                        x["done"],
                        "stale",
                        x["stale"],
                        "missed",
                        x["miss"],
                    )
