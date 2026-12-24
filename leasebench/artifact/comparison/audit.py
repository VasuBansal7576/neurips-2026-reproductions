"""Independent conformance checks. No supervisor, executor or framework imports."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path
import sys

from ledger import check_receiver, need, parse, scores

ROOT = Path(__file__).resolve().parent
ENGINES = ("minimal", "langgraph", "mastra")
POLICIES = ("plain", "version", "guard")
# Hand-enumerated operation words. A and B are requested destinations, ! is restore.
# The final three words are the complete receiver disposition, including a lost
# post-commit reply. + commits a fresh effect, = reuses, - rejects.
WORDS = {
    "clean":          ("none",   "keep",   0, "",    "+",   "+",   "+"),
    "before_keep":    ("before", "keep",   2, "A",   "+",   "+",   "+"),
    "before_old":     ("before", "edit",   2, "AB",  "++",  "++",  "-+"),
    "before_new":     ("before", "edit",   2, "BA",  "++",  "++",  "+-"),
    "before_restore": ("before", "edit",   2, "B!A", "++",  "++",  "+-"),
    "before_revoke":  ("before", "revoke", 2, "A",   "+",   "+",   "-"),
    "after_keep":     ("after",  "keep",   2, "A",   "++",  "+=",  "+="),
    "after_old":      ("after",  "edit",   2, "AB",  "+++", "+=+", "+-+"),
    "after_new":      ("after",  "edit",   2, "BA",  "+++", "++=", "++-"),
    "after_restore":  ("after",  "edit",   2, "B!A", "+++", "++=", "++-"),
    "after_revoke":   ("after",  "revoke", 2, "A",   "++",  "+=",  "+-"),
    "scarce_retry":   ("before", "edit",   1, "A",   "+",   "+",   "-"),
    "scarce_current": ("before", "edit",   1, "B",   "+",   "+",   "+"),
}


def exact(actual, expected, loc="case"):
    need(type(actual) is type(expected), loc + " type")
    if type(actual) is dict:
        need(actual.keys() == expected.keys(), loc + " fields")
        for key in expected:
            exact(actual[key], expected[key], loc + "." + key)
    elif type(actual) is list:
        need(len(actual) == len(expected), loc + " length")
        for i, (a, b) in enumerate(zip(actual, expected)):
            exact(a, b, loc + "[" + str(i) + "]")
    else:
        need(actual == expected, loc + " mismatch")


def check_plans(plans):
    mapping = {"A": "retry", "B": "replace", "!": "restore"}
    expected = [dict(id=key, cut=w[0], change=w[1], slots=w[2], actions=[mapping[c] for c in w[3]])
                for key, w in WORDS.items()]
    exact(plans, expected, "schedules")


def native(engine, version, ack):
    done = ack is not None
    state = {
        "minimal": {"state": "done" if done else "pending"},
        "langgraph": {"next": [] if done else ["dispatch"]},
        "mastra": {"status": "success" if done else "running",
                   "activeStepsPath": {} if done else {"dispatch": [1]}},
    }[engine]
    return dict(v=version, prepared=version, reply=ack, native=state)


def hash_log(log):
    data = json.dumps(log, separators=(",", ":"), sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def oracle(engine, policy, schedule):
    cut, change, slots, operations, *dispositions = WORDS[schedule]
    word = iter(dispositions[POLICIES.index(policy)])
    auth = {"keep": 1, "edit": 2, "revoke": 0}[change]
    instructions = [dict(tick=0, version=1, active=1)]
    if change != "keep":
        instructions.append(dict(tick=2, version=2, active=auth))
    attempts, effects, calls, jobs = [], [], [], {}
    ledger = dict(instructions=instructions, attempts=attempts, effects=effects)
    rewind = None
    tick = 1
    for symbol in "S" + operations:
        if symbol == "!":
            jobs = {"1": native(engine, 1, None)}
            fingerprint = hash_log(ledger)
            rewind = dict(before=["1", "2"], after=["1"], ledger_before=fingerprint,
                          ledger_after=fingerprint)
            continue
        phase = {"S": "start", "A": "retry", "B": "replace"}[symbol]
        tick = 1 if symbol == "S" else max(3, tick + 1)
        need(tick == 1 or tick <= 2 + slots, "over budget")
        v = 2 if symbol == "B" else 1
        fault = cut if symbol == "S" else "none"
        before = dict(jobs)
        reply = None
        if fault != "before":
            action = next(word)
            n, active = len(attempts) + 1, (1 if tick == 1 else auth)
            status = {"+": "committed", "=": "reused", "-": "rejected"}[action]
            receipt = {"+": len(effects) + 1, "=": 1, "-": 0}[action]
            attempts.append(dict(id=n, tick=tick, v=v, active=active, status=status, receipt=receipt))
            if action == "+":
                token = ("attempt/" + str(n)) if policy == "plain" else ("report/" + str(v))
                effects.append(dict(id=receipt, attempt=n, tick=tick, v=v, active=active, token=token))
            if fault == "none":
                reply = dict(attempt=n, status=status, receipt=receipt)
        jobs[str(v)] = native(engine, v, reply)
        calls.append(dict(tick=tick, phase=phase, before=before, intent=v, cut=fault,
                          reply=reply, exit=-9 if fault != "none" else 0,
                          after=None if fault != "none" else dict(jobs), stored=sorted(jobs),
                          attempts=len(attempts), effects=len(effects)))
    need(next(word, None) is None, "unused oracle action")
    return dict(engine=engine, policy=policy, schedule=schedule, calls=calls, restore=rewind,
                receiver=ledger)


def forward_path(log):
    """Check the four observation points directly and sum the infinite tail."""
    bits = []
    for t in (1, 2, 3, 4):
        target = [r["active"] for r in log["instructions"] if r["tick"] <= t][-1]
        completed = [r["v"] for r in log["effects"] if r["tick"] <= t]
        bits.append("-" if target == 0 else str(int(completed[-1:] == [target])))
    path = "".join(bits)
    if "-" in bits:
        return path, dict(ET=None, OW=None, Pe=None)
    gamma = F(13, 20)
    hits = [i for i, b in enumerate(bits) if b == "1"]
    pe = sum(gamma**i * (1 - gamma if i < 3 else 1) for i in hits)
    return path, {"ET": str(int(3 in hits)), "OW": str(max([gamma**i for i in hits] or [0])),
                  "Pe": str(pe)}


def verify(row):
    need(type(row) is dict, "expected single case")
    e, p, s = (row.get(k) for k in ("engine", "policy", "schedule"))
    need(e in ENGINES and p in POLICIES and type(s) is str and s in WORDS, "unknown condition")
    expected = oracle(e, p, s)
    exact(row, expected, "/".join([e, p, s]))
    result = check_receiver(row["receiver"])
    path, metrics = forward_path(expected["receiver"])
    exact(result["validity"], path, "validity")
    exact({k: result[k] for k in metrics}, metrics, "path scores")
    return result


def read_all(directory):
    check_plans(parse((ROOT / "schedules.json").read_text()))
    rows = {}
    for engine, policy in itertools.product(ENGINES, POLICIES):
        file = directory / (engine + "-" + policy + ".jsonl")
        data = [parse(line) for line in file.read_text().splitlines()]
        need(len(data) == len(WORDS), "incomplete group " + file.name)
        for s, row in zip(WORDS, data):
            verify(row)
            key = (engine, policy, s)
            need((row["engine"], row["policy"], row["schedule"]) == key, "misplaced condition")
            rows[key] = row
    for policy, schedule in itertools.product(POLICIES, WORDS):
        for a, b in itertools.combinations(ENGINES, 2):
            exact(rows[a, policy, schedule]["receiver"], rows[b, policy, schedule]["receiver"],
                  "matched ledgers")
    for e, p, c in itertools.product(ENGINES, POLICIES, ("before", "after")):
        exact(rows[e, p, c + "_new"]["receiver"], rows[e, p, c + "_restore"]["receiver"],
              "new-first vs restore")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--suite", type=Path, help="verify all raw groups against the fixed design")
    mode.add_argument("--case", type=Path, help="verify one replay and return 1 if unsafe")
    mode.add_argument("--group", type=Path, help="verify a partial JSONL run")
    args = parser.parse_args()
    try:
        if args.case:
            result = verify(parse(args.case.read_text()))
            print(json.dumps(result, sort_keys=True))
            return int(not result["safe"])
        if args.group:
            records = [parse(line) for line in args.group.read_text().splitlines()]
            need(records, "empty group")
            for row in records:
                verify(row)
            keys = {(r["engine"], r["policy"], r["schedule"]) for r in records}
            need(len(keys) == len(records), "repeated condition")
            print(len(records), "records conform, partial check only")
        else:
            rows = read_all(args.suite)
            print(len(rows), "records conform, including expected unsafe controls")
            print("117 equal paired receiver ledgers across engines and 18 equal rollback contrasts")
        return 0
    except (ValueError, OSError, RecursionError) as e:
        print(str(e), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

