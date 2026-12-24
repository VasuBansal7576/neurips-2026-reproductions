"""Assemble deterministic Hub configs. No downloads. Run regenerate.py for the full pipeline."""

import csv
import gzip
import hashlib
import itertools
import json
import random
import sys
from collections import Counter, defaultdict
from contextlib import ExitStack, contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import io


@contextmanager
def compressed(path):
    with (
        path.open("wb") as raw,
        gzip.GzipFile(
            fileobj=raw, filename="", mode="wb", mtime=0, compresslevel=5
        ) as gz,
        io.TextIOWrapper(gz, newline="") as text,
    ):
        yield text


ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def encode(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))


def digest(t):
    return hashlib.sha256(encode(t).encode()).hexdigest()


def splits(inputs):
    # A graph on seeds, joined by a common complete trace (never by a prefix).
    mapping = {}
    records = {}
    parent = {}
    for label, path in inputs.items():
        for row in map(json.loads, path.with_suffix(".jsonl").open()):
            seed, *conditions, t = row
            sid = digest(t)
            if sid in records:
                assert records[sid] == t
            records[sid] = t
            identity = (label, seed, *conditions)
            assert identity not in mapping
            mapping[identity] = sid
            parent[seed] = seed

    def root(seed):
        while parent[seed] != seed:
            seed = parent[seed]
        return seed

    sources = defaultdict(list)
    for key, sid in mapping.items():
        if sid in sources:
            a, b = sorted([root(key[1]), root(sources[sid][0][1])])
            parent[b] = a
        sources[sid].append(key)
    groups = {s: root(s) for s in parent}
    split = {
        s: "development"
        if root(s) < 16
        else "grouped"
        if s < 8000
        else "transfer"
        if s < 20000
        else "recovery"
        for s in parent
    }
    for origins in sources.values():
        assert len({groups[x[1]] for x in origins}) == 1
        assert len({split[x[1]] for x in origins}) == 1
    return records, mapping, sources, groups, split


def audit(mapping, sources, groups, split):
    counts = defaultdict(Counter)
    for key, sid in mapping.items():
        counts[key[0]][sid] += 1
    rep = {}
    for name, h in counts.items():
        rep[name] = dict(
            rows=h.total(),
            distinct=len(h),
            extra=h.total() - len(h),
            repeated_across_seeds=sum(
                len({x[1] for x in sources[sid] if x[0] == name}) > 1 for sid in h
            ),
            histogram=dict(Counter(h.values())),
        )
    pairs = {}
    for a, b in itertools.combinations(counts, 2):
        shared = counts[a].keys() & counts[b].keys()
        pairs[a + "_" + b] = dict(
            distinct=len(shared),
            left_rows=sum(counts[a][x] for x in shared),
            right_rows=sum(counts[b][x] for x in shared),
        )
    pop = {}
    for s in sorted(set(split.values())):
        subset = {n for n in split if split[n] == s}
        ids = [v for k, v in mapping.items() if k[1] in subset]
        pop[s] = dict(
            seeds=len(subset),
            groups=len({groups[n] for n in subset}),
            origins=len(ids),
            streams=len(set(ids)),
        )
    return dict(
        historical=rep,
        overlaps=pairs,
        release=pop,
        development_linked_test_seeds=sorted(
            s for s in split if s >= 1000 and split[s] == "development"
        ),
    )


def stream_record(sid, t, keys, group, split):
    events = []
    for e in t["events"]:
        if isinstance(e, str):
            events.append(dict(kind=e, key="", version=0, route=None))
        else:
            events.append(dict(kind="change", **e))
    return dict(
        stream_id=sid,
        group_id=group,
        source_count=len(keys),
        suite=("waves" if keys[0][0] in ("dev", "test") else keys[0][0]),
        base=[dict(key=k, route=v) for k, v in sorted(t["base"].items())],
        events=events,
    )


def sensitivity(primary, mapping, groups, split):
    dev = {v for k, v in mapping.items() if k[0] == "dev"}
    tests = [k for k in mapping if k[0] == "test"]
    out = {}
    for name, keys in [
        ("all", tests),
        ("exclude_exact", [k for k in tests if mapping[k] not in dev]),
        ("exclude_components", [k for k in tests if split[k[1]] == "grouped"]),
    ]:
        seeds = [k[1] for k in keys if k[2:] == (5, "mix")]
        assert len(set(seeds)) == len(seeds)
        stats = dict(
            rows=len(keys),
            primary_seeds=len(seeds),
            primary_distinct=len({mapping["test", s, 5, "mix"] for s in seeds}),
        )
        by_group = defaultdict(list)
        for s in seeds:
            by_group[groups[s]].append(s)
        stats["clusters"] = len(by_group)
        for p in ["latest", "closed", "protected"]:
            for j, key in enumerate(["done", "stale"]):
                diff = {s: primary[s, "guard"][j] - primary[s, p][j] for s in seeds}
                clusters = [
                    (sum(diff[x] for x in ss), len(ss)) for ss in by_group.values()
                ]
                rng = random.Random(7193)
                draws = []
                for _ in range(5000):
                    a, b = zip(*rng.choices(clusters, k=len(clusters)))
                    draws.append(sum(a) / sum(b))
                draws.sort()
                stats["guard_minus_" + p + "_" + key] = [
                    sum(diff.values()) / len(diff),
                    draws[124],
                    draws[4874],
                ]
        out[name] = stats
    return out


def build(legacy, recovery):
    DATA.mkdir(exist_ok=True)
    inputs = {x: legacy / x for x in ["dev", "test", "long"]}
    inputs["recovery"] = recovery / "recovery"
    records, mapping, sources, groups, split = splits(inputs)
    result = audit(mapping, sources, groups, split)
    combos = Counter()
    primary = {}
    fingerprints = {}
    with ExitStack() as stack:
        streams = {}
        origins = {}
        scores = {}
        for s in sorted(set(split.values())):
            streams[s] = stack.enter_context((DATA / f"streams-{s}.jsonl").open("w"))
            origins[s] = stack.enter_context((DATA / f"origins-{s}.jsonl").open("w"))
            scores[s] = stack.enter_context(compressed(DATA / f"scores-{s}.jsonl.gz"))
        for sid, t in records.items():
            keys = sources[sid]
            seed = keys[0][1]
            s = split[seed]
            g = groups[seed]
            streams[s].write(encode(stream_record(sid, t, keys, g, s)) + "\n")
            for key in keys:
                origins[s].write(
                    encode(
                        dict(
                            stream_id=sid,
                            group_id=g,
                            original_split=key[0],
                            seed=key[1],
                            changed=key[2] if len(key) == 4 else 0,
                            arm=key[-1] if len(key) > 2 else "continual",
                        )
                    )
                    + "\n"
                )
        headers = {}
        for label, path in inputs.items():
            offset = {"long": 1, "recovery": 2}.get(label, 3)
            with gzip.open(path.with_suffix(".csv.gz"), "rt") as f:
                reader = csv.reader(f)
                header = next(reader)
                for row in reader:
                    seed = int(row[0])
                    src = (label, seed)
                    if offset == 3:
                        src += (int(row[1]), row[2])
                    if offset == 2:
                        src += (row[1],)
                    sid = mapping[src]
                    s = split[seed]
                    # Raw upstream CSV is contiguous by source. Hash across every duplicate evaluation block.
                    if src not in fingerprints:
                        fingerprints[src] = hashlib.sha256()
                    vals = row[offset:]
                    fingerprints[src].update((",".join(vals) + "\n").encode())
                    if (
                        label == "test"
                        and src[2:] == (5, "mix")
                        and row[4:6] == ["4", "1"]
                        and row[7] == "2"
                    ):
                        primary[seed, row[6]] = tuple(
                            int(row[header.index(x)]) for x in ("done", "stale")
                        )
                    if sources[sid][0] != src:
                        continue
                    if s not in headers:
                        headers[s] = ["stream_id", "group_id"] + header[offset:]

                    assert header[offset:] == headers[s][2:]
                    r = dict(zip(headers[s][2:], vals, strict=True))
                    scores[s].write(
                        json.dumps(
                            dict(
                                stream_id=sid,
                                group_id=groups[seed],
                                **{
                                    k: v if k == "policy" else int(v)
                                    for k, v in r.items()
                                },
                            ),
                            separators=(",", ":"),
                        )
                        + "\n"
                    )
                    combos[s] += 1
    for keys in sources.values():
        assert len({fingerprints[k].digest() for k in keys}) == 1
    result["score_rows"] = dict(combos)
    result["sensitivity"] = sensitivity(primary, mapping, groups, split)
    result["inputs"] = {
        str(p.name) + ext: hashlib.sha256(p.with_suffix(ext).read_bytes()).hexdigest()
        for p in inputs.values()
        for ext in [".jsonl", ".csv.gz"]
    }
    (ROOT / "audit.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    import sys

    build(Path(sys.argv[1]), Path(sys.argv[2]))
