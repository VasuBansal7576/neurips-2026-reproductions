"""Rebuild all matched-case projections from the audited raw records, offline."""
from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path

from audit import ENGINES, POLICIES, ROOT, WORDS, hash_log, read_all, verify

CASES = ("before_new", "before_restore", "after_revoke", "scarce_retry", "scarce_current")


def projections(rows):
    cases, dispatches = [], []
    for (engine, policy, name), row in rows.items():
        report = verify(row)
        labels = [code for t, code in report["findings"]]
        trace = row["calls"]
        ledger = row["receiver"]
        latest = trace[-1]["after"]
        cut, change, slots = WORDS[name][:3]
        key = "m-" + engine + "-" + policy + "-" + name
        prefix = engine + "-" + policy + "-" + cut
        cases.append(dict(
            case_id=key, engine=engine, policy=policy, schedule=name, prefix_id=prefix,
            cut=cut, change=change, slots=slots, used=len(trace) - 1, restored=bool(row["restore"]),
            workflow_replies=sum(int(bool(c["reply"])) for c in trace),
            pending_v1=latest["1"]["reply"] is None, v2_checkpoint="2" in latest,
            attempts=len(ledger["attempts"]), effects=len(ledger["effects"]),
            final_v=report["last"] or 0, active=report["active"], validity=report["validity"],
            ET=report["ET"] or "NA", OW=report["OW"] or "NA", Pe=report["Pe"] or "NA",
            stale="stale_commit" in labels, overwrite="stale_overwrite" in labels,
            repeat="repeat_version" in labels, historical_reuse=bool(report["historical_reuse_ticks"]),
            missing="missing_current" in labels, correct_final="wrong_final" not in labels
            and report["active"] > 0, safe=report["safe"],
            ledger_sha256=hash_log(ledger), record_sha256=hash_log(row)))
        attempts = {a["tick"]: a for a in ledger["attempts"]}
        for call in trace:
            t = call["tick"]
            attempt = attempts.get(t)
            dispatches.append(dict(
                case_id=key, tick=t, phase=call["phase"], request=call["intent"], cut=call["cut"],
                exit_code=call["exit"], active=1 if t == 1 else report["active"],
                attempt=attempt["id"] if attempt else 0, status=attempt["status"] if attempt else "no_tx",
                receipt=attempt["receipt"] if attempt else 0, ack=bool(call["reply"]),
                stored_v1="1" in call["stored"], stored_v2="2" in call["stored"],
                commits=call["effects"], valid=report["validity"][t-1]))
    return {"matched_runs": cases, "dispatches": dispatches}


def summary(cases):
    per_engine = {}
    for e in ENGINES:
        per_engine[e] = {}
        for p in POLICIES:
            group = [r for r in cases if r["engine"] == e and r["policy"] == p]
            main = [r for r in group if r["slots"] != 1]
            per_engine[e][p] = dict(
                core_schedules=len(main),
                **{k: sum(r[k] for r in main) for k in ("safe", "stale", "overwrite", "repeat",
                                                        "historical_reuse", "missing")},
                masked_stale=sum(r["stale"] and r["correct_final"] for r in main),
                active_schedules=sum(bool(r["active"]) for r in main),
                handoffs=sum(r["correct_final"] for r in main),
                correct_but_unsafe=sum(not r["safe"] and r["correct_final"] for r in main),
                goal_hit_then_lost=sum(r["OW"] not in ("NA", "0") and r["ET"] == "0" for r in main),
                scarce={r["schedule"]: dict(safe=r["safe"], delivered=r["correct_final"],
                                            pending_v1=r["pending_v1"])
                        for r in group if r["slots"] == 1})
    contrasts = {}
    for i, first in enumerate(ENGINES):
        for second in ENGINES[i+1:]:
            a, b = [{(r["policy"], r["schedule"]): r["ledger_sha256"]
                     for r in cases if r["engine"] == e} for e in (first, second)]
            contrasts[first + "/" + second] = {"matched": len(a), "unequal": sum(a[k] != b[k] for k in a)}
    frequencies = Counter(r["ledger_sha256"] for r in cases)
    return dict(scope="engineering extension only", per_executor=per_engine,
                engine_pairs=contrasts, rows=len(cases), distinct_ledgers=len(frequencies),
                repeated_ledger_occurrences=len(cases) - len(frequencies),
                shared_prefixes=len({r["prefix_id"] for r in cases if r["cut"] != "none"}),
                restored_rows=sum(r["restored"] for r in cases),
                restored_missing_new_job=sum(r["restored"] and not r["v2_checkpoint"] for r in cases))


def pretty(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def exports(rows, tables):
    files = {"results.json": pretty(summary(tables["matched_runs"]))}
    for table, data in tables.items():
        sio = io.StringIO()
        writer = csv.DictWriter(sio, list(data[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(data)
        files[table + ".csv"] = sio.getvalue()
    for e in ENGINES:
        for p in ("version", "guard"):
            for s in ("before_new", "before_restore"):
                files[f"fixtures/{e}-{p}-{s}.json"] = pretty(rows[e, p, s])
    # Full normalized evidence for offline inspection and exact per-record downloads.
    payload = [{"raw": row, "assessment": verify(row)} for row in rows.values()]
    files["data.js"] = "window.matchedEvidence=" + json.dumps(payload, sort_keys=True,
                         separators=(",", ":"), allow_nan=False) + ";\n"
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--records", type=Path, default=ROOT / "records")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--write", type=Path, help="create projections in this directory")
    mode.add_argument("--tables", action="store_true", help="emit the two Hub-viewer tables as JSON")
    mode.add_argument("--check", type=Path, help="verify projections here (defaults to this directory)")
    opts = parser.parse_args()
    rows = read_all(opts.records)
    tables = projections(rows)
    if opts.tables:
        print(json.dumps(tables, separators=(",", ":")))
        return
    for name, text in exports(rows, tables).items():
        path = (opts.write or opts.check or ROOT) / name
        if opts.write:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        elif path.read_bytes() != text.encode():
            raise SystemExit(f"stale or invalid derived file {name}")
    print("Reconstructed", {name: len(data) for name, data in tables.items()})


if __name__ == "__main__":
    main()

