"""Deterministic SQLite interleaving test, separate from framework reruns."""
from __future__ import annotations

import argparse
import json
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch

import receiver

HERE = Path(__file__).resolve().parent
ORDERS = ("before_read", "after_read", "in_transaction", "after_commit")
ARMS = ("key", "worker", "transaction")


def trial(root, order, arm):
    receiver.initialize(root)
    path = root / "receiver.db"
    events = []
    errors = []

    def withdraw(tick):
        # A separate client, with an observable immediate refusal instead of a wait.
        with closing(sqlite3.connect(path, timeout=0)) as editor, editor:
            try:
                editor.execute("BEGIN IMMEDIATE")
            except sqlite3.OperationalError as exc:
                if getattr(exc, "sqlite_errorcode", 5) != 5 or "locked" not in str(exc):
                    raise
                events.append("editor_busy")
                return False
            editor.execute("INSERT INTO instructions VALUES(?,2,0)", (tick,))
        events.append("withdraw_committed")
        return True

    def intercept(conn, sql):
        # The sqlite trace hook runs before the named statement. The earlier
        # authority SELECT has finished when we reach the receipt lookup.
        try:
            if sql.startswith("BEGIN IMMEDIATE"):
                events.append("receiver_begin")
            elif sql.startswith("SELECT active FROM instructions"):
                events.append("receiver_read")
            elif sql.startswith("SELECT id FROM effects"):
                if order == "in_transaction":
                    if not conn.in_transaction:
                        raise RuntimeError("intervention outside transaction")
                    if withdraw(1):
                        events.append("unexpected_interleaving")
                events.append("key_lookup")
            elif sql.startswith("INSERT INTO effects"):
                events.append("effect")
        except Exception as exc:
            # Python's SQLite callback API does not propagate exceptions.
            errors.append(type(exc).__name__)

    if order == "before_read":
        withdraw(1)
    with closing(sqlite3.connect(path)) as worker:
        observed, = worker.execute("SELECT active FROM instructions ORDER BY tick DESC LIMIT 1").fetchone()
    events.append("worker_read")
    if order == "after_read":
        withdraw(1)
    reply = None
    if arm == "worker" and observed != 1:
        events.append("skipped")
    else:
        conn = sqlite3.connect(path)
        conn.set_trace_callback(lambda sql: intercept(conn, sql))
        # Only instrument connection construction. The tested transaction is receiver.commit.
        with patch.object(receiver, "connection", return_value=closing(conn)):
            reply = receiver.commit(root, "guard" if arm == "transaction" else "version", 2, 1)
        events.append("returned")
        if errors:
            raise RuntimeError("trace failures " + repr(errors))
    if order == "after_commit" or "editor_busy" in events:
        withdraw(3)
    return dict(order=order, arm=arm, events=events, worker_read=observed, reply=reply,
                receiver=receiver.history(root))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--save", type=Path, help="new JSONL file. Default compares with shipped results")
    args = p.parse_args()
    cases = []
    for order in ORDERS:
        for arm in ARMS:
            with tempfile.TemporaryDirectory() as tmp:
                row = trial(Path(tmp), order, arm)
            cases.append(row)
            log = row["receiver"]
            print(order, arm, row["reply"]["status"] if row["reply"] else "skipped",
                  "effect_authority", [x["active"] for x in log["effects"]],
                  "busy", int("editor_busy" in row["events"]), flush=True)
    data = "".join(json.dumps(row, separators=(",", ":"), sort_keys=True) + "\n" for row in cases)
    if args.save:
        with args.save.open("x") as f:
            f.write(data)
    elif (HERE / "boundary.jsonl").read_text() != data:
        raise SystemExit("interleaving differed from recorded evidence")
    print("Local SQLite", sqlite3.sqlite_version, "records", len(cases))


if __name__ == "__main__":
    main()

