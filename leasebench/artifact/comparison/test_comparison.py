"""No framework or model required. Run from this directory with python3 -B -m unittest -v."""
import copy
import itertools
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import audit
from audit import ROOT, verify
from ledger import check_receiver, parse, scores
from summarize import exports, projections


class Comparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = audit.read_all(ROOT / "records")

    def case(self, s="before_restore", p="version", e="mastra"):
        return copy.deepcopy(self.rows[e, p, s])

    def test_every_matched_cell_and_display(self):
        self.assertEqual(len(self.rows), 117)
        for name, text in exports(self.rows, projections(self.rows)).items():
            with self.subTest(file=name):
                self.assertEqual((ROOT / name).read_bytes(), text.encode())

    def test_unique_versions_still_overwrite(self):
        for engine in audit.ENGINES:
            baseline = self.case(e=engine)
            guarded = self.case(e=engine, p="guard")
            verdict = verify(baseline)
            self.assertFalse(verdict["safe"])
            self.assertIn([4, "stale_overwrite"], verdict["findings"])
            self.assertNotIn([4, "repeat_version"], verdict["findings"])
            self.assertEqual(verdict["validity"], "0010")
            self.assertEqual((verdict["ET"], verdict["OW"], verdict["Pe"]), ("0", "169/400", "1183/8000"))
            self.assertEqual(verify(guarded)["validity"], "0011")
            self.assertEqual(verify(guarded)["OW"], verdict["OW"])
            self.assertEqual(verify(guarded)["ET"], "1")
            self.assertEqual(verify(guarded)["Pe"], "169/400")
            self.assertEqual(baseline["calls"][-1]["stored"], ["1"])
            self.assertEqual(self.case("before_new", e=engine)["calls"][-1]["stored"], ["1", "2"])

    def test_counterexamples(self):
        self.assertIn([3, "stale_commit"], verify(self.case("before_old"))["findings"])
        self.assertEqual(verify(self.case("before_old"))["ET"], "1")
        self.assertEqual(verify(self.case("after_revoke"))["historical_reuse_ticks"], [3])
        self.assertEqual(verify(self.case("after_revoke", "guard"))["last"], 1)
        self.assertIsNone(verify(self.case("after_revoke", "guard"))["ET"])
        self.assertFalse(verify(self.case("scarce_retry", "guard"))["safe"])
        self.assertTrue(verify(self.case("scarce_current", "guard"))["safe"])
        self.assertIsNone(self.case("scarce_current", "guard")["calls"][-1]["after"]["1"]["reply"])
        self.assertIn([3, "repeat_version"], verify(self.case("after_keep", "plain"))["findings"])

    def test_all_four_bit_paths(self):
        for bits in itertools.product("01", repeat=4):
            synthetic = {"instructions": [{"tick": 0, "active": 1}],
                         "effects": [{"tick": i, "v": 1 if x == "1" else 2}
                                     for i, x in enumerate(bits, 1)]}
            path, result = audit.forward_path(synthetic)
            self.assertEqual(path, "".join(bits))
            self.assertEqual(scores(path), result)
        self.assertEqual(scores("1111"), {"ET": "1", "Pe": "1", "OW": "1"})

    def test_fail_closed_on_checkpoint_and_ledger_mutations(self):
        patches = [
            (("calls", 0, "exit"), 0), (("calls", 0, "cut"), "after"),
            (("calls", 0, "attempts"), False), (("calls", 2, "tick"), 3),
            (("calls", 1, "intent"), 1), (("calls", 2, "stored"), ["1", "2"]),
            (("calls", 2, "before", "1", "prepared"), 2),
            (("calls", 2, "after", "1", "reply", "receipt"), 1),
            (("calls", 2, "before", "1", "native", "activeStepsPath"), {}),
            (("restore", "before"), ["1"]), (("restore", "ledger_after"), "wrong"),
            (("restore",), None), (("receiver", "effects", 1, "token"), "report/2"),
            (("receiver", "attempts", 1, "active"), 1), (("receiver", "instructions", 1, "tick"), 4),
            (("receiver", "attempts", 0, "receipt"), 99), (("engine",), "minimal"),
            (("policy",), "guard"), (("schedule",), "before_new")]
        for path, bad in patches:
            with self.subTest(path=path):
                record = self.case()
                target = record
                for key in path[:-1]:
                    target = target[key]
                target[path[-1]] = bad
                with self.assertRaises(ValueError):
                    verify(record)

    def test_schedule_budget_mutations(self):
        plans = parse((ROOT / "schedules.json").read_text())
        plans[-2]["slots"] = 2
        with self.assertRaises(ValueError):
            audit.check_plans(plans)
        with self.assertRaises(ValueError):
            parse('{"tick": 1, "tick": 2}')

    def test_independent_general_ledger(self):
        log = self.case()["receiver"]
        log["instructions"].append({"tick": 5, "version": 3, "active": 3})
        log["attempts"].append(dict(tick=5, id=3, v=3, active=3, status="committed", receipt=3))
        log["effects"].append(dict(tick=5, id=3, attempt=3, v=3, active=3, token="report/3"))
        result = check_receiver(log, 5)
        self.assertEqual(result["validity"], "00101")
        self.assertEqual(result["last"], 3)
        self.assertFalse(result["safe"])
        with self.assertRaises(ValueError):
            check_receiver(log, 4)
        log["attempts"][-1].update(receipt=1, status="reused")
        log["effects"].pop()
        self.assertIn([5, "wrong_receipt"], check_receiver(log, 5)["findings"])
        log["attempts"][-1]["receipt"] = 99
        with self.assertRaises(ValueError):
            check_receiver(log, 5)

    def test_missing_or_orphaned_evidence(self):
        for name in ("instructions", "attempts", "effects"):
            log = self.case()["receiver"]
            log[name].pop()
            with self.assertRaises(ValueError):
                check_receiver(log)
        for field, value in (("v", True), ("id", 1.0), ("status", "yes"), ("active", 1), ("tick", 5)):
            log = self.case()["receiver"]
            log["attempts"][0][field] = value
            with self.assertRaises(ValueError):
                check_receiver(log)

    def test_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "check.json"
            for record, expected in ((self.case(), 1), (self.case(p="guard"), 0), ({}, 2)):
                path.write_text(json.dumps(record))
                for cli in (["audit.py", "--case"], ["ledger.py"]):
                    p = subprocess.run([sys.executable, "-B", *cli, str(path)], cwd=ROOT, capture_output=True)
                    self.assertEqual(p.returncode, expected, p.stderr)

    def test_real_one_process_boundary(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = [sys.executable, "-B", "run.py", "--out", tmp, "--engine", "minimal",
                    "--policy", "version", "--schedule", "before_new"]
            proc = subprocess.run(args, cwd=ROOT, capture_output=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = parse((Path(tmp) / "minimal-version.jsonl").read_text())
            self.assertEqual(result, self.case("before_new", e="minimal"))
            self.assertFalse(verify(result)["safe"])
            self.assertNotEqual(subprocess.run(args, cwd=ROOT, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()

