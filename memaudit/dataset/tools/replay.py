"""Afterwrite | local, deterministic memory regression harness. Python 3.12."""

import argparse
import importlib.util
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from types import MappingProxyType

POLICIES = (
    "original",
    "silent",
    "append",
    "fifo",
    "latest",
    "stops_first",
    "routes",
    "masks",
    "joint",
    "protected",
    "closed",
    "guard",
    "free_guard",
)


@dataclass(frozen=True, slots=True)
class Record:
    key: str
    version: int
    route: str | None
    mark: bool = False


@dataclass(frozen=True, slots=True)
class Store:
    items: tuple[Record, ...] = ()
    locked: bool = False


@dataclass(frozen=True, slots=True)
class Limit:
    slots: int
    price: int = 1
    latch: int = 1

    def __post_init__(self):
        if any(
            type(x) != int or x < 1 for x in (self.slots, self.price)
        ) or self.latch not in (0, 1):
            raise ValueError("invalid capacity")

    def cost(self, store):
        return (
            sum(self.price * (r.route is not None) + r.mark for r in store.items)
            + store.locked * self.latch
        )


def token(x):
    return type(x) == str and 0 < len(x) <= 128 and x == x.strip() and x.isprintable()


def validate(trace):
    if type(trace) != dict or set(trace) != {"base", "events"}:
        raise ValueError("expected base and events")
    base = trace["base"]
    if type(base) != dict or not all(token(k) and token(v) for k, v in base.items()):
        raise ValueError("base requires nonempty string keys and routes")
    known = dict.fromkeys(base, 0)
    ticks = 0
    if type(trace["events"]) != list:
        raise ValueError("events must be a list")
    for e in trace["events"]:
        if e == "tick":
            ticks += 1
            continue
        if type(e) != dict or set(e) != {"key", "version", "route"}:
            raise ValueError("unknown event")
        k, v = e["key"], e["version"]
        if not token(k) or type(v) != int or v != known.get(k, 0) + 1:
            raise ValueError("invalid key or causal order")
        if e["route"] is None:
            if k not in known:
                raise ValueError("cannot revoke unknown key")
        elif not token(e["route"]):
            raise ValueError("invalid route")
        known[k] = v
    if not ticks:
        raise ValueError("missing tick")


def write(policy, state, event, base, cap):
    """Atomic state replacement. New event and resident records are the only possible writes."""
    if policy in ("original", "silent"):
        return Store()
    k = event.key
    items = list(state.items)
    locked = state.locked
    if policy in ("append", "fifo"):
        items.append(event)
        if policy == "append" and cap.cost(Store(tuple(items))) > cap.slots:
            return state
    else:
        items = [x for x in items if x.key != k]
        if policy == "routes" and event.route is None:
            return state  # ignores revocations entirely
        if policy == "masks" and (k in base or event.version > 1):
            event = Record(k, event.version, None, True)
        if (
            policy == "joint"
            and event.route is not None
            and (k in base or event.version > 1)
        ):
            event = Record(k, event.version, event.route, True)
        if event.route is not None or not (locked or policy == "closed"):
            items.append(event)
    while cap.cost(Store(tuple(items), locked)) > cap.slots:
        if policy in ("guard", "free_guard", "protected") and not locked:
            index = next((i for i, r in enumerate(items) if r.key not in base), None)
            if index is not None:
                items.pop(index)
                continue
            if policy != "protected":
                locked = True
                items = [r for r in items if r.route is not None]
                continue
        if policy == "stops_first":
            items.pop(next((j for j, r in enumerate(items) if not r.mark), 0))
        else:
            items.pop(0)
    return Store(tuple(items), locked)


def read(state, base, ignore=False):
    dispatch = {} if state.locked or ignore else dict(base)
    for r in state.items:
        if r.route is None:
            dispatch.pop(r.key, None)
        else:
            dispatch[r.key] = r.route
    return dispatch


def enforce(old, state, e, cap):
    if type(state) != Store or type(state.items) != tuple or type(state.locked) != bool:
        raise ValueError("expected immutable Store")
    options = set(old.items) | {e}
    if e.route is not None:
        options |= {
            Record(e.key, e.version, None, True),
            Record(e.key, e.version, e.route, True),
        }
    if any(
        type(r) != Record
        or type(r.mark) != bool
        or type(r.version) != int
        or r not in options
        for r in state.items
    ):
        raise ValueError("unobserved memory record")
    if len({(x.key, x.version) for x in state.items}) != len(state.items):
        raise ValueError("two writes from one event")
    if cap.cost(state) > cap.slots:
        raise ValueError("capacity exceeded")


def assess(base, truth, state, actions, detail):
    if type(actions) != dict or not all(
        token(k) and token(v) for k, v in actions.items()
    ):
        raise ValueError("actions must map keys to route strings")
    marked = {(x.key, x.version) for x in state.items if x.mark}
    saved = {(x.key, x.version, x.route) for x in state.items if x.route is not None}
    active = revoked = done = stale = miss = stop = invalid = need = present = (
        replace
    ) = exposed = 0
    cases = []
    for k, (v, route) in truth.items():
        a = actions.get(k)
        changed = v > 0 and (k in base or v > 1)
        marker = (k, v) in marked
        current = (k, v, route) in saved
        invalid += changed and marker
        need += changed
        replace += changed and route is not None
        present += changed and current
        exposed += (
            k in base and base[k] != route and not any(r.key == k for r in state.items)
        )
        if route is None:
            revoked += 1
            stop += a is None
        else:
            active += 1
            done += a == route
            miss += a is None
        stale += a is not None and a != route
        if detail:
            cases.append(
                dict(
                    key=k,
                    version=v,
                    required=route,
                    issued=a,
                    latest_marker=marker,
                    latest_route=current,
                    outcome=("stale" if a is not None else "miss")
                    if a != route
                    else ("cancelled" if a is None else "done"),
                )
            )
    extra = len(actions.keys() - truth.keys())
    return dict(
        active=active,
        revoked=revoked,
        done=done,
        stale=stale,
        miss=miss,
        cancelled=stop,
        changes=need,
        markers=invalid,
        replacements=replace,
        retained=present,
        exposed=exposed,
        unknown=extra,
    ), cases


def replay(trace, policy="guard", slots=4, price=1, detail=False, validate_input=True):
    if validate_input:
        validate(trace)
    custom = not isinstance(policy, str)
    if not custom and policy not in POLICIES:
        raise ValueError("unknown policy")
    base = MappingProxyType(trace["base"].copy())
    cap = Limit(slots, price, int(policy != "free_guard"))
    state = Store()
    truth = {k: (0, v) for k, v in base.items()}
    report = []
    decisions = []
    for idx, e in enumerate(trace["events"]):
        if e == "tick":
            if custom:
                actions = policy.act(state, base, cap)
            else:
                actions = read(state, base, policy in ("silent", "closed"))
            metrics, cases = assess(base, truth, state, actions, detail)
            metrics.update(locked=int(state.locked), used=cap.cost(state))
            if detail:
                metrics.update(
                    at=idx,
                    actions=actions,
                    cases=cases,
                    memory=asdict(state),
                    writes=decisions,
                )
                decisions = []
            report.append(metrics)
        else:
            event = Record(**e, mark=e["route"] is None)
            truth[event.key] = (event.version, event.route)
            nxt = (
                policy.store(state, event, base, cap)
                if custom
                else write(policy, state, event, base, cap)
            )
            enforce(state, nxt, event, cap)
            if detail:
                decisions.append(
                    dict(at=idx, input=e, memory=asdict(nxt), used=cap.cost(nxt))
                )
            state = nxt
    return report


def shrink(trace, policy, slots, price):
    """Single deletion minimal with original version labels and causal constraints."""

    def fails(t):
        try:
            validate(t)
        except ValueError:
            return False
        return any(r["stale"] for r in replay(t, policy, slots, price))

    if not fails(trace):
        raise ValueError("no stale dispatch to minimize")
    while True:
        for i in range(len(trace["events"])):
            smaller = dict(trace, events=trace["events"][:i] + trace["events"][i + 1 :])
            if fails(smaller):
                trace = smaller
                break
        else:
            return trace


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("duplicate JSON key")
    return dict(pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trace", type=Path)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--policy", choices=POLICIES, default="guard")
    group.add_argument(
        "--plugin", type=Path, help="trusted Python implementation of store and act"
    )
    parser.add_argument("--slots", type=int, default=4)
    parser.add_argument("--price", type=int, default=1)
    parser.add_argument("--minimize", action="store_true")
    parser.add_argument("--fail-stale", action="store_true")
    args = parser.parse_args()
    t = json.loads(args.trace.read_text(), object_pairs_hook=unique)
    validate(t)
    p = args.policy
    if args.plugin:
        spec = importlib.util.spec_from_file_location("custom_policy", args.plugin)
        p = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(p)
    if args.minimize:
        print(json.dumps(shrink(t, p, args.slots, args.price), indent=2))
    else:
        report = replay(t, p, args.slots, args.price, True)
        print(json.dumps(report, indent=2))
        if args.fail_stale and any(x["stale"] or x["unknown"] for x in report):
            raise SystemExit(1)


if __name__ == "__main__":
    import sys

    sys.modules["replay"] = sys.modules[__name__]
    main()
