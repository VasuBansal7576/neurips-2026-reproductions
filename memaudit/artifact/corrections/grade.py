"""Offline evaluator. All truth and future events are on the grader's side."""
import itertools
import re
from functools import lru_cache

from cases import KEYS
from memory import STOP, Policy, decode

TRAY = re.compile(r"[0-9A-F]{4}")


def route(value):
    return isinstance(value, str) and TRAY.fullmatch(value) is not None


def validate(case):
    if type(case) is not dict or set(case) != {"budget", "issued", "inbox"}:
        raise ValueError("expected budget, issued and inbox lists")
    if any(type(v) is not list for v in case.values()):
        raise ValueError("expected lists")
    if not case["budget"] or len({len(v) for v in case.values()}) != 1:
        raise ValueError("one budget, issuance batch and inbox per window")
    issued, delivered, high = {}, set(), dict.fromkeys(KEYS, 0)
    for i, (b, new, received) in enumerate(zip(case["budget"], case["issued"],
                                                 case["inbox"], strict=True)):
        if type(b) is not int or not 4 <= b <= 65535:
            raise ValueError("budget must permit the four-byte header")
        for incoming, batch in enumerate((new, received)):
            if type(batch) is not list:
                raise ValueError("expected a batch")
            for msg in batch:
                if type(msg) is not list or len(msg) != 3:
                    raise ValueError("expected [job, revision, tray or null]")
                k, rev, value = msg
                if type(k) is not str or len(k) != 1 or k not in KEYS:
                    raise ValueError("unknown job")
                if type(rev) is not int or not 1 <= rev <= 31:
                    raise ValueError("revision outside format")
                if value is not None and not route(value):
                    raise ValueError("use four uppercase hex digits")
                if incoming:
                    if (k, rev) not in issued or issued[k, rev] != value:
                        raise ValueError("unissued or contradictory delivery")
                    delivered.add(k)
                else:
                    if rev <= high[k]:
                        raise ValueError("issuance must increase")
                    high[k], issued[k, rev] = rev, value
        if not i and delivered != set(KEYS):
            raise ValueError("deliver an initial revision for each job")


@lru_cache(maxsize=256)
def frontier(live_mask, cap, header):
    """Enumerate the snapshot package. Choices are header only or header plus payload."""
    if header == 0:
        return 0
    return max(bits.bit_count() for bits in range(16)
               if not bits & ~live_mask and header + 2 * bits.bit_count() <= cap)


def compare(target, actions, resident):
    """A scheduled read makes four decisions, including implicit holds."""
    active = wrong = revoked = valid = miss = withheld = saved = stops = tags = 0
    for index, key in enumerate(KEYS):
        rev, truth = target[key]
        decision = actions.get(key)
        if truth is None:
            revoked += decision is not None
            withheld += decision is None
        else:
            active += 1
            valid += decision == truth
            miss += decision is None
            wrong += decision is not None and decision != truth
        if resident is not None:
            e = resident[index]
            saved += truth is not None and e.tray == truth
            stops += truth is None and e.status == STOP and e.version == rev
            tags += e.version == rev
    out = dict(active=active, valid=valid, stale=wrong + revoked, wrong=wrong,
               revoked=revoked, abstain=miss + withheld, miss=miss, withheld=withheld)
    if resident is not None:
        out.update(saved=saved, stops=stops, tags=tags)
    return out


def adjudicate(case, policy, *, snapshots=False):
    """A trusted policy implements write(bytes, cap, event_or_None) and read(bytes).

    A stateless callback can only carry information between calls inside its bytes.
    In-process Python does not enforce this rule against malicious plugins.
    """
    validate(case)
    blob = b""
    issued, delivered, rows = {}, {}, []
    for tick, (cap, new, inbox) in enumerate(zip(case["budget"], case["issued"],
                                                  case["inbox"], strict=True), 1):
        for k, v, tray in new:
            issued[k] = (v, tray)
        peak = edits = 0
        states = []
        for event in [None, *inbox]:
            if event is not None:
                k, v, tray = event
                if k not in delivered or v > delivered[k][0]:
                    delivered[k] = (v, tray)
            updated = policy.write(blob, cap, None if event is None else tuple(event))
            if type(updated) is not bytes or len(updated) > cap:
                raise ValueError("state must be bytes within the current cap")
            edits += sum(a != b for a, b in itertools.zip_longest(blob, updated))
            blob = updated
            peak = max(peak, len(blob))
            if snapshots:
                states.append(blob.hex())
        actions = policy.read(blob)
        if type(actions) is not dict or not set(actions) <= set(KEYS) or not all(
                route(v) for v in actions.values()):
            raise ValueError("send only known job/tray pairs, omit a job to abstain")
        row = dict(tick=tick, cap=cap, used=len(blob), peak=peak, edits=edits,
                   state=blob.hex(), actions=actions.copy())
        if snapshots:
            row["states"] = states
        memory = None
        if type(policy) is Policy:
            memory = decode(blob, policy.codec)
            mask = sum(1 << i for i, k in enumerate(KEYS) if delivered[k][1])
            row["metadata"] = policy.metadata
            row["ceiling"] = frontier(mask, cap, policy.metadata)
            assert row["used"] == row["metadata"] + 2 * sum(e.tray is not None for e in memory)
        for name, truth in (("issued", issued), ("delivered", delivered)):
            row[name] = compare(truth, actions, memory)
        rows.append(row)
    return rows
