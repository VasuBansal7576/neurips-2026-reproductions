"""Separate long-stream transfer check."""

import json
import random
import time
from collections import Counter, defaultdict
from statistics import mean

from benchmark import DEST, csvfile
from replay import POLICIES, Store, read, replay, validate, write


def schedule(seed):
    rng = random.Random(seed)
    version = Counter()
    base = {f"q{i}": f"initial{i}" for i in range(8)}
    events = []
    for tick in range(32):
        for i in range(rng.randint(1, 4)):
            key = f"q{rng.randrange(12)}"
            x = rng.random()
            route = f"{key}-v{version[key] + 1}"
            if key in base or version[key]:
                if x < 0.4:
                    route = None
                elif x < 0.5 and key in base:
                    route = base[key]
            version[key] += 1
            events.append(dict(key=key, version=version[key], route=route))
        events.append("tick")
    return dict(base=base, events=events)


class Ignore:
    def store(s, e, b, c):
        return write("guard", s, e, b, c)

    def act(s, b, c):
        return read(Store(s.items), b)


def run():
    start = time.monotonic()
    data = defaultdict(list)
    fields = None
    with csvfile(DEST / "long.csv.gz") as wr, open(DEST / "long.jsonl", "w") as src:
        for seed in range(8000, 8100):
            t = schedule(seed)
            validate(t)
            src.write(json.dumps([seed, t], separators=(",", ":")) + "\n")
            for b in (2, 4, 8, 16):
                for price in (1, 2):
                    guard = None
                    for policy in POLICIES + ("ignore_lock",):
                        rows = replay(
                            t,
                            Ignore if policy == "ignore_lock" else policy,
                            b,
                            price,
                            validate_input=False,
                        )
                        if not fields:
                            fields = list(rows[0])
                            wr.writerow(
                                ["seed", "slots", "price", "policy", "tick", *fields]
                            )
                        for i, r in enumerate(rows):
                            if policy == "guard":
                                assert r["stale"] == 0
                            if policy == "ignore_lock":
                                for field in ("markers", "retained", "locked", "used"):
                                    assert r[field] == guard[i][field]
                            wr.writerow([seed, b, price, policy, i + 1, *r.values()])
                        if policy == "guard":
                            guard = rows
                        for k in ("stale", "done", "miss", "locked", "cancelled"):
                            data[b, price, policy, k].append(
                                sum(r[k] for r in rows) / 32
                            )
    rng = random.Random(431)
    boot = [[rng.randrange(100) for i in range(100)] for _ in range(5000)]
    summary = {}
    for (b, price, p, k), col in data.items():
        name = f"{b}_{price}_{p}"
        d = summary.setdefault(name, {})
        d[k] = mean(col)
        if (
            (b, price) == (4, 1)
            and k in ("done", "stale")
            and p in ("latest", "closed", "protected", "ignore_lock")
        ):
            delta = [
                x - y for x, y in zip(data[b, price, "guard", k], col, strict=True)
            ]
            values = sorted(sum(delta[i] for i in draw) / 100 for draw in boot)
            d[k + "_guard_minus"] = [mean(delta), values[124], values[4874]]
    (DEST / "long_summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print("100 trajectories x 32 ticks x 8 resource settings x 14 policies")
    for k, v in summary.items():
        if k.startswith("4_1_"):
            print(k, v)
    print("elapsed", time.monotonic() - start)


if __name__ == "__main__":
    run()
