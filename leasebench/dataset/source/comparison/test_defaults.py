"""Audit the timing observations without elevating them into matched case counts."""
from pathlib import Path
import unittest

from audit import ROOT, exact, oracle, parse
from ledger import check_receiver


def lines(name):
    return [parse(s) for s in (ROOT / "records" / name).read_text().splitlines()]


class DefaultEvidence(unittest.TestCase):
    def test_initial_timing_probes(self):
        lg = lines("langgraph-capabilities.jsonl")
        self.assertEqual([r["cut"] for r in lg], ["before", "after"])
        for row in lg:
            self.assertEqual(row["start"]["exit"], -9)
            self.assertEqual(row["ids"], sorted(row["observed"]))
            self.assertEqual(len(row["receiver"]["effects"]), int(row["cut"] == "after"))
            self.assertIsNone(row["start"]["reply"])
        for row in lines("mastra-capabilities.jsonl"):
            self.assertEqual(row["start"]["exit"], -9)
            self.assertEqual(row["immediate"]["reason"], "WORKFLOW_RESTART_RUN_OWNED")
            self.assertEqual(row["immediate"]["code"], 75)
            self.assertEqual(row["receiver"]["attempts"], [])

    def test_recovered_inputs_and_effects(self):
        for name in ("defaults-1.jsonl", "defaults-2.jsonl"):
            with self.subTest(file=name):
                data = lines(name)
                self.assertEqual([(r["schedule"],r["policy"]) for r in data],
                                 [(s,p) for s in ("before_new","after_keep") for p in ("version","guard")])
                for first, second in (data[:2],data[2:]):
                    exact(first["observed"], second["observed"])
                    exact(first["calls"][0], second["calls"][0])
                for row in data:
                    self.assertEqual(row["engine"], "langgraph")
                    if row["result"] == "no_checkpoint":
                        self.assertNotIn("1", row["observed"])
                        self.assertFalse(any(c["phase"]=="retry" for c in row["calls"]))
                        continue
                    self.assertEqual(row["result"], "recovered")
                    expected = oracle("langgraph",row["policy"],row["schedule"])
                    exact(row["receiver"],expected["receiver"])
                    check_receiver(row["receiver"])
                    self.assertEqual(len(row["calls"]),len(expected["calls"]))
                    exact(row["calls"][1]["before"],row["observed"])
                    for actual, reference in zip(row["calls"], expected["calls"]):
                        for key in ("tick","intent","exit","phase","reply","cut","attempts","effects"):
                            exact(actual[key],reference[key])
                    exact(row["calls"][-1]["after"],expected["calls"][-1]["after"])


if __name__ == "__main__":
    unittest.main()

