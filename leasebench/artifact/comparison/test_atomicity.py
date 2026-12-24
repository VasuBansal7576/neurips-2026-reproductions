"""Hand-specified outcomes and order, with no imports from the interleaving driver."""
import copy
from pathlib import Path
import unittest

from audit import exact
from ledger import check_receiver, parse

SOURCE = Path(__file__).resolve().parent / "boundary.jsonl"
# Keys, preflight, receiver guard. S = worker skipped, R = rejected, W = write.
EXPECTED = {"before_read": "WSR", "after_read": "WWR", "in_transaction": "WWW",
            "after_commit": "WWW"}


def verify_case(case):
    order = case["order"]
    arm = case["arm"]
    marker = EXPECTED[order][("key", "worker", "transaction").index(arm)]
    edit_first = order in ("before_read", "after_read")
    live = 0 if edit_first else 1
    seq = ["worker_read"]
    if edit_first:
        seq.insert(0 if order == "before_read" else 1, "withdraw_committed")
    instructions = [dict(tick=0, version=1, active=1),
                    dict(tick=1 if edit_first else 3, version=2, active=0)]
    attempts, effects, reply = [], [], None
    if marker == "S":
        seq.append("skipped")
    else:
        seq.extend(["receiver_begin", "receiver_read"])
        if order == "in_transaction":
            seq.append("editor_busy")
        if marker == "W":
            seq.extend(["key_lookup", "effect"])
            effects.append(dict(id=1, attempt=1, tick=2, v=1, active=live, token="report/1"))
        reply = dict(attempt=1, status="committed" if effects else "rejected", receipt=len(effects))
        attempts.append(dict(id=1, tick=2, v=1, active=live, status=reply["status"], receipt=len(effects)))
        seq.append("returned")
    if not edit_first:
        seq.append("withdraw_committed")
    exact(case, dict(order=order, arm=arm, events=seq, worker_read=int(order != "before_read"),
                     reply=reply, receiver=dict(instructions=instructions, attempts=attempts, effects=effects)))
    result = check_receiver(case["receiver"], 3)
    exact(result["safe"], not (edit_first and marker == "W"))
    exact(result["active"], 0)
    exact(result["last"], 1 if marker == "W" else None)
    return result


class Atomicity(unittest.TestCase):
    def setUp(self):
        self.rows = [parse(s) for s in SOURCE.read_text().splitlines()]

    def test_interleavings(self):
        self.assertEqual([(r["order"], r["arm"]) for r in self.rows],
                         [(s,p) for s in EXPECTED for p in ("key", "worker", "transaction")])
        for r in self.rows:
            verify_case(r)
        for a, b in zip(self.rows[6:9], self.rows[9:]):
            exact(a["receiver"], b["receiver"])

    def test_evidence_mutations(self):
        samples = copy.deepcopy(self.rows)
        samples[0]["receiver"]["effects"][0]["active"] = 1
        samples[1]["worker_read"] = 1
        samples[2]["reply"]["receipt"] = 1
        samples[3]["receiver"]["instructions"][-1]["tick"] = 3
        samples[4]["receiver"]["attempts"] = []
        samples[5]["events"] = []
        samples[6]["events"].remove("editor_busy")
        for record in samples[:7]:
            with self.assertRaises(ValueError):
                verify_case(record)


if __name__ == "__main__":
    unittest.main()

