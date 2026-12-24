"""Score annotated snapshots from a local system. No imports of framework code."""

import argparse
import json
from pathlib import Path

from replay import Limit, Record, Store, assess, read, token, unique, validate


def score(trace, snapshots, cap):
    validate(trace)
    if type(snapshots) != list or len(snapshots) != trace["events"].count("tick"):
        raise ValueError("provide one snapshot per tick")
    base = trace["base"]
    truth = {k: (0, v) for k, v in base.items()}
    observed = {}
    out = []
    for i, e in enumerate(trace["events"]):
        if e != "tick":
            key, version, route = e["key"], e["version"], e["route"]
            observed[key, version] = route
            truth[key] = (version, route)
            continue
        s = snapshots[len(out)]
        if (
            set(s) != {"at", "locked", "items", "actions"}
            or type(s["at"]) != int
            or s["at"] != i
        ):
            raise ValueError("snapshot must correspond to this tick index")
        if type(s["locked"]) != bool or type(s["items"]) != list:
            raise ValueError("invalid memory")
        rows = []
        seen = set()
        for raw in s["items"]:
            if set(raw) != {"key", "version", "route", "mark"}:
                raise ValueError("invalid record fields")
            r = Record(**raw)
            if not token(r.key) or type(r.version) != int or type(r.mark) != bool:
                raise ValueError("invalid record")
            k = r.key, r.version
            if k not in observed or k in seen:
                raise ValueError("unknown or duplicate source")
            if r.route is None:
                if not r.mark:
                    raise ValueError("empty write")
            elif observed[k] != r.route:
                raise ValueError("unsupported route")
            rows.append(r)
            seen.add(k)
        state = Store(tuple(rows), s["locked"])
        if cap.cost(state) > cap.slots:
            raise ValueError("capacity exceeded")
        metrics, cases = assess(base, truth, state, s["actions"], True)
        default = read(state, base)
        out.append(
            dict(
                at=i,
                observed=metrics,
                cases=cases,
                used=cap.cost(state),
                simulated_reader=assess(base, truth, state, default, False)[0],
                action_disagreements=sorted(
                    k
                    for k in set(default) | set(s["actions"])
                    if default.get(k) != s["actions"].get(k)
                ),
            )
        )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", type=Path)
    p.add_argument("observations", type=Path)
    p.add_argument("--slots", type=int, default=4)
    p.add_argument("--price", type=int, default=1)
    p.add_argument("--fail-stale", action="store_true")
    args = p.parse_args()
    t, s = [
        json.loads(f.read_text(), object_pairs_hook=unique)
        for f in (args.trace, args.observations)
    ]
    result = score(t, s, Limit(args.slots, args.price))
    print(json.dumps(result, indent=2))
    if args.fail_stale and any(
        x["observed"]["stale"] or x["observed"]["unknown"] for x in result
    ):
        raise SystemExit(1)
