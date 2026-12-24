"""Afterwrite recovery. Only Snapshot crosses the checkpoint boundary."""

import json
import random
from collections import Counter
from dataclasses import asdict, dataclass, field

JOBS = tuple("ABCDEF")
POLICIES = ("arrival", "tagged", "resident", "directory", "reserved", "silent")
BUDGETS = (6, 8, 10, 12, 16)
ARMS = ("ordered", "delayed", "replay", "duplicate")


def paired(seed):
    r = random.Random(seed)
    restore = set(r.sample(JOBS, 3))
    labels = iter(r.sample(range(10_000, 99_999), 9))
    batches = []
    for v in (1, 2, 3):
        keys = [k for k in JOBS if v != 3 or k in restore]
        r.shuffle(keys)
        batches.extend(
            dict(key=k, version=v, route=None if v == 2 else f"box-{next(labels)}")
            for k in keys
        )
    latest = {x["key"]: x for x in batches}
    past = {
        x["key"]: x for x in batches if x["version"] == latest[x["key"]]["version"] - 1
    }
    order = r.sample(JOBS, len(JOBS))
    suffix = [past[k] for k in order]
    for arm in ARMS:
        left = [x for x in batches if arm != "delayed" or x != past[x["key"]]]
        right = {
            "ordered": [],
            "delayed": suffix,
            "replay": suffix,
            "duplicate": [latest[k] for k in order],
        }[arm]
        yield arm, dict(base={}, events=left + ["tick", "restart"] + right + ["tick"])


def validate(trace, keys=JOBS):
    if (
        set(trace) != {"base", "events"}
        or trace["base"] != {}
        or type(trace["events"]) != list
    ):
        raise ValueError("recovery expects empty initial subscriptions")
    seen = {}
    for x in trace["events"]:
        if x in ("tick", "restart"):
            continue
        if type(x) != dict or set(x) != {"key", "version", "route"}:
            raise ValueError("malformed event")
        k, v, a = x["key"], x["version"], x["route"]
        if k not in keys or type(v) != int or not 1 <= v <= 65535:
            raise ValueError("key or version")
        if a is not None and (type(a) != str or not a.strip() or len(a) > 128):
            raise ValueError("invalid route")
        if seen.setdefault((k, v), a) != a:
            raise ValueError("conflicting payload for identical version")
    if "tick" not in trace["events"]:
        raise ValueError("trace needs a tick")


@dataclass
class Snapshot:
    # Values are [optional version, optional route], oldest accepted first.
    queue: dict = field(default_factory=dict)
    ceiling: dict = field(default_factory=dict)

    def restart(self):
        return Snapshot(**json.loads(json.dumps(asdict(self))))


class Writer:
    def __init__(self, name, budget, width, keys=JOBS):
        if name not in POLICIES or any(
            type(i) != int or i <= 0 for i in (budget, width)
        ):
            raise ValueError("invalid policy or budget")
        self.name, self.b, self.w, self.keys = name, budget, width, keys
        self.feasible = name != "directory" or budget >= len(keys) * width
        self.reserved = keys[: budget // (1 + width)] if name == "reserved" else ()

    def used(self, s):
        return len(s.ceiling) * self.w + sum(
            int(route is not None) + self.w * int(v is not None)
            for v, route in s.queue.values()
        )

    def billed(self, s):
        if self.name == "reserved":
            return len(self.reserved) * (1 + self.w)
        if self.name == "directory" and self.feasible:
            return len(self.keys) * self.w + len(s.queue)
        return self.used(s)

    def insert(self, s, event):
        q = s.queue
        k, v, a = event["key"], event["version"], event["route"]
        if (
            self.name == "silent"
            or not self.feasible
            or (self.name == "reserved" and k not in self.reserved)
        ):
            return "skipped", 0
        if self.name in ("directory", "reserved", "resident"):
            ceiling = (
                s.ceiling.get(k, 0) if self.name == "directory" else q.get(k, [0])[0]
            )
            if v <= ceiling:
                return ("older" if v < ceiling else "equal"), 0
        q.pop(k, None)
        if self.name == "directory":
            s.ceiling[k] = v
        if self.name in ("directory", "arrival"):
            if a is not None:
                q[k] = [None, a]
        else:
            q[k] = [v, a]
        evictions = 0
        while self.billed(s) > self.b:
            q.pop(next(iter(q)))
            evictions += 1
        assert self.used(s) <= self.billed(s) <= self.b
        return "accepted", evictions


def simulate(trace, policy, budget=8, width=1, keys=JOBS, detail=False):
    validate(trace, keys)
    writer = Writer(policy, budget, width, keys)
    s = Snapshot()
    truth = {}
    stats = Counter()
    rows = []
    history = []
    for e in trace["events"]:
        if e == "restart":
            s = s.restart()
            if detail:
                history.append(dict(event="restart", state=asdict(s)))
        elif e == "tick":
            action = {k: a for k, (_, a) in s.queue.items() if a is not None}
            # Grader sees the entire delivered prefix. No truth is passed to the writer.
            known = {
                **s.ceiling,
                **{k: v for k, (v, _) in s.queue.items() if v is not None},
            }
            active = {k: r for k, (v, r) in truth.items() if r is not None}
            ok = sum(active.get(k) == a for k, a in action.items())
            revoked_sends = len(action.keys() - active.keys())
            wrong = len(action) - ok - revoked_sends
            row = dict(
                feasible=int(writer.feasible),
                used=writer.used(s),
                billed=writer.billed(s),
                active=len(active),
                done=ok,
                stale=revoked_sends + wrong,
                revoked_sends=revoked_sends,
                wrong_route=wrong,
                miss=len(active.keys() - action.keys()),
                stopped=len(truth) - len(active) - revoked_sends,
                version_hits=sum(known.get(k) == v for k, (v, r) in truth.items()),
                retained=sum(
                    s.queue.get(k, [0, None])[1] == a for k, a in active.items()
                ),
                markers=sum(
                    r is None and s.queue.get(k) == [v, None]
                    for k, (v, r) in truth.items()
                ),
                **{
                    k: stats[k]
                    for k in ["accepted", "evicted", "older", "equal", "skipped"]
                },
            )
            assert row["done"] + row["miss"] + row["stale"] + row["stopped"] == len(
                truth
            )
            if detail:
                row.update(
                    truth=dict(truth), actions=action, state=asdict(s), history=history
                )
            rows.append(row)
            stats = Counter()
            history = []
        else:
            k = e["key"]
            if e["version"] > truth.get(k, (0, None))[0]:
                truth[k] = (e["version"], e["route"])
            outcome, count = writer.insert(s, e)
            stats[outcome] += 1
            stats["evicted"] += count
            if detail:
                history.append(
                    dict(event=e, outcome=outcome, evictions=count, state=asdict(s))
                )
    return rows


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trace", type=Path)
    p.add_argument("--policy", choices=POLICIES, default="resident")
    p.add_argument("--budget", type=int, default=8)
    p.add_argument("--width", type=int, default=1)
    args = p.parse_args()
    print(
        json.dumps(
            simulate(
                json.loads(args.trace.read_text()),
                args.policy,
                args.budget,
                args.width,
                detail=True,
            ),
            indent=2,
        )
    )
