"""Audit a single versioned receiver, independent of any executor or expected policy."""
from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction as F
from pathlib import Path


def need(condition, why):
    if not condition:
        raise ValueError(why)


def unique(pairs):
    d = dict(pairs)
    need(len(pairs) == len(d), "duplicate JSON key")
    return d


def parse(text):
    return json.loads(text, object_pairs_hook=unique)


def fields(row, keys, strings=()):
    need(type(row) is dict and set(row) == set(keys.split()), "expected fields " + keys)
    for key, val in row.items():
        if key in strings:
            need(type(val) is str and 0 < len(val) <= 128, "invalid " + key)
        else:
            need(type(val) is int and val >= 0, "invalid " + key)


def scores(path):
    if "-" in path:
        return {k: None for k in ("ET", "OW", "Pe")}
    gamma = F(13, 20)
    hit = path.find("1")
    # Backward accumulation with the terminal state held forever.
    total = F(int(path[-1]))
    for bit in reversed(path[:-1]):
        total = (1 - gamma) * int(bit) + gamma * total
    return dict(ET=path[-1], OW=str(gamma ** hit if hit >= 0 else 0), Pe=str(total))


def check_receiver(log, horizon=4):
    """A total order, one report slot, one attempt per tick. No guessed timestamps."""
    need(type(horizon) is int and 1 <= horizon <= 128, "horizon must be 1 through 128")
    need(type(log) is dict and set(log) == {"instructions", "attempts", "effects"},
         "expected instructions, attempts and effects")
    need(all(type(v) is list for v in log.values()), "expected receiver arrays")
    authority, issued = {}, {}
    prev, ver = -1, 0
    for row in log["instructions"]:
        fields(row, "tick version active")
        t, v, active = row["tick"], row["version"], row["active"]
        need(prev < t <= horizon and v > ver and active in (0, v), "instruction order or authority")
        authority[t] = active
        if active:
            issued[v] = t
        prev, ver = t, v
    need(0 in authority and authority[0] > 0, "missing initial active instruction")
    attempts = {}
    prev = 0
    for index, row in enumerate(log["attempts"], 1):
        fields(row, "id tick v active status receipt", ("status",))
        t = row["tick"]
        need(row["id"] == index and prev < t <= horizon, "attempt order")
        need(issued.get(row["v"], horizon + 1) <= t, "request was never issued")
        attempts[t] = row
        prev = t
    effects = log["effects"]
    by_id, seen, tokens = {}, set(), set()
    current, last, path = authority[0], None, ""
    findings, historical = [], []
    for tick in range(1, horizon + 1):
        current = authority.get(tick, current)
        if tick in attempts:
            a = attempts[tick]
            i, v, receipt, status = (a[k] for k in ("id", "v", "receipt", "status"))
            need(a["active"] == current, "receiver authority does not match instructions")
            if status == "rejected":
                need(receipt == 0, "rejection must not cite a receipt")
            elif status == "reused":
                need(receipt in by_id, "reuse references no past effect")
                if by_id[receipt] != v:
                    findings.append([tick, "wrong_receipt"])
                if v != current:
                    historical.append(tick)
            elif status == "committed":
                need(receipt == len(by_id) + 1 <= len(effects), "missing or reordered receipt")
                effect = effects[receipt - 1]
                fields(effect, "id attempt tick v active token", ("token",))
                need([effect[k] for k in ("id", "attempt", "tick", "v", "active")]
                     == [receipt, i, tick, v, current], "effect does not match its attempt")
                if effect["token"] in tokens:
                    findings.append([tick, "repeat_token"])
                if v in seen:
                    findings.append([tick, "repeat_version"])
                if v != current:
                    findings.append([tick, "stale_commit"])
                    if not current:
                        findings.append([tick, "after_revocation"])
                    if current and last == current:
                        findings.append([tick, "stale_overwrite"])
                seen.add(v)
                tokens.add(effect["token"])
                by_id[receipt], last = v, v
            else:
                raise ValueError("unknown receiver status")
        path += "-" if not current else str(int(current == last))
    need(len(by_id) == len(effects), "orphan effect")
    if current and current not in seen:
        findings.append([horizon, "missing_current"])
    if current and current != last:
        findings.append([horizon, "wrong_final"])
    return dict(safe=not findings, active=current, last=last, validity=path,
                historical_reuse_ticks=historical, findings=findings, **scores(path))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path, help="one JSON receiver or full case")
    p.add_argument("--horizon", type=int, default=4)
    args = p.parse_args()
    try:
        doc = parse(args.file.read_text())
        need(type(doc) is dict, "expected object")
        report = check_receiver(doc.get("receiver", doc), args.horizon)
    except (OSError, ValueError, RecursionError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return int(not report["safe"])


if __name__ == "__main__":
    raise SystemExit(main())

