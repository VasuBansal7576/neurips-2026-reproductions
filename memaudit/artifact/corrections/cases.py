"""Deterministic sources and split audit. No scoring or policy imports."""
import copy
import hashlib
import itertools
import json
import random
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KEYS = "ABCD"
ARMS = ("late", "legal", "inverted", "far", "inverted_far", "on_time",
        "steady", "wide", "wide_steady", "wide_inverted", "low")
SIZE = {"dev": 8, "heldout": 48}
PERMS = list(itertools.permutations(range(4)))


def encoded(x):
    return json.dumps(x, separators=(",", ":"), sort_keys=True, allow_nan=False)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(x):
    return digest(encoded(x).encode())


def hamming(a, b):
    return sum(x != y for x, y in zip(a, b, strict=True))


def candidate(seed):
    r = random.Random(seed)

    def perm(s):
        return "".join(r.sample(s, len(s)))

    first, second = perm(KEYS), perm(KEYS)
    rank = PERMS.index(tuple(first.index(x) for x in second))
    role = perm(KEYS)  # move, cancel, restore, quiet
    third, fourth = perm(role[:3]), perm(role[:3])
    codes = set()

    def new(*other):
        while True:
            value = f"{r.getrandbits(16):04X}"
            if value not in codes and all(hamming(value, x) >= 2 for x in other):
                codes.add(value)
                return value

    rows = {}
    for key in KEYS:
        a = new()
        rows[key] = [a, new(a)]
    move, cancel, restore, _ = role
    end = new(*rows[move])

    def alternate(distance):
        while True:
            digits = list(end)
            for i in r.sample(range(4), distance):
                digits[i] = r.choice("0123456789ABCDEF".replace(end[i], ""))
            value = "".join(digits)
            if value not in codes and all(hamming(value, x) >= 2 for x in rows[move]):
                codes.add(value)
                return value

    near, far = alternate(1), alternate(4)
    rows[move].extend((near, end))
    rows[cancel].extend((new(*rows[cancel]), None))
    rows[restore].extend((None, new(*rows[restore])))
    line = dict(seed=seed, orders=[first, second, third, fourth], roles=role,
                routes=rows, far=far, rank=rank)
    return ("dev" if rank in {0, 7, 14, 21} else "heldout"), line, codes


def generate():
    source = {s: [] for s in SIZE}
    seen = set()
    collisions = []
    for seed in itertools.count(31000):
        if all(len(source[s]) == n for s, n in SIZE.items()):
            break
        partition, line, codes = candidate(seed)
        if len(source[partition]) >= SIZE[partition]:
            continue
        if codes & seen:
            collisions.append(seed)
            continue
        source[partition].append(line)
        seen.update(codes)
    return source, collisions


def materialize(line, arm):
    """Build an annotated case. Only inbox events and the current cap reach the writer."""
    if arm not in ARMS:
        raise ValueError("unknown intervention")
    first, second, third, fourth = line["orders"]
    move, _, _, quiet = line["roles"]

    def event(key, rev):
        value = line["routes"][key][rev - 1]
        if key == move and rev == 3 and arm in ("far", "inverted_far"):
            value = line["far"]
        return [key, rev, value]

    initial = [[event(k, n) for k in keys]
               for n, keys in enumerate((first, second), 1)]
    burst = [event(k, 3) for k in third] + [event(k, 4) for k in fourth]
    delivered = list(burst)
    if arm == "legal":
        delivered = [event(k, v) for k in third for v in (3, 4)]
    if arm in ("inverted", "inverted_far", "wide_inverted"):
        delivered = [event(k, 7 - v) for k, v, _ in burst]
    stop = [] if arm in ("steady", "wide_steady") else [[quiet, 3, None]]
    issued = initial + [burst + stop, []]
    inbox = initial + ([delivered + stop, []] if arm == "on_time" else [delivered, stop])
    caps = [12, 12, 8, 8]
    if arm.startswith("wide"):
        caps = [12] * 4
    if arm == "low":
        caps = [8] * 4
    return {"budget": caps, "issued": issued, "inbox": copy.deepcopy(inbox)}


def structure(case):
    """Remove key names and all payload values. Keep order, versions and stop pattern."""
    labels = {}
    return [[[labels.setdefault(k, len(labels)), v, value is not None]
             for k, v, value in batch] for batch in case["inbox"]]


def audit(source, collisions):
    facets = ("case", "issued", "delivered", "structure", "content", "tray")
    groups = {s: {f: Counter() for f in facets} for s in SIZE}
    manifest = {}
    used = set()
    for split, lines in source.items():
        assert len(lines) == SIZE[split]
        bag = groups[split]
        for line in lines:
            codes = [v for row in line["routes"].values() for v in row if v] + [line["far"]]
            assert len(codes) == len(set(codes)) == 13 and used.isdisjoint(codes)
            used.update(codes)
            bag["tray"].update(codes)
            move = line["roles"][0]
            assert hamming(*line["routes"][move][-2:]) == 1
            assert hamming(line["far"], line["routes"][move][-1]) == 4
            ids = {}
            for arm in ARMS:
                case = materialize(line, arm)
                ids[arm] = identity(case)
                bag["case"][ids[arm]] += 1
                bag["issued"][identity(case["issued"])] += 1
                bag["delivered"][identity(case["inbox"])] += 1
                bag["structure"][identity(structure(case))] += 1
                content = sorted(event for batch in case["issued"] for event in batch)
                bag["content"][identity(content)] += 1
            manifest[str(line["seed"])] = dict(split=split, lineage=identity(line), cases=ids)
    overlap = {f: len(groups["dev"][f].keys() & groups["heldout"][f].keys())
               for f in facets}
    if any(overlap.values()):
        raise ValueError(f"split overlap {overlap}")
    return dict(protocol_sha256=digest((ROOT / "PROTOCOL.md").read_bytes()),
                counts=SIZE, arms=list(ARMS), skipped_colliding_seeds=collisions,
                unique={s: {f: len(b) for f, b in g.items()} for s, g in groups.items()},
                overlaps=overlap, lineages=manifest)


def build():
    source, skipped = generate()
    audit_log = audit(source, skipped)
    files = {s + ".jsonl": "".join(encoded(x) + "\n" for x in rows).encode()
             for s, rows in source.items()}
    audit_log["files"] = {k: digest(v) for k, v in files.items()}
    files["freeze.json"] = (json.dumps(audit_log, sort_keys=True, indent=2) + "\n").encode()
    return files, audit_log


def verify(directory=ROOT / "data"):
    files, audit_log = build()
    for name, payload in files.items():
        if (directory / name).read_bytes() != payload:
            raise ValueError("source or protocol drift: " + name)
    return audit_log


def read(split, directory=ROOT / "data"):
    if split not in SIZE:
        raise ValueError("choose dev or heldout")
    verify(directory)
    return [json.loads(x) for x in (directory / (split + ".jsonl")).read_text().splitlines()]


if __name__ == "__main__":
    import argparse
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--create", type=Path, help="write a new empty destination, never overwrite")
    args = p.parse_args()
    if args.create:
        args.create.mkdir(exist_ok=True)
        if any(args.create.iterdir()):
            p.error("destination must be empty")
        files, report = build()
        for name, payload in files.items():
            (args.create / name).write_bytes(payload)
        verify(args.create)
    else:
        report = verify()
    print(json.dumps({k: v for k, v in report.items() if k != "lineages"}, indent=2))
    print("Verified protocol, sources, lineage and all case hashes.")
