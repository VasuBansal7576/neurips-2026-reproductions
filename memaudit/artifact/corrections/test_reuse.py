"""Additional tests for local reuse and the post hoc witness."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cases import ROOT
from grade import adjudicate
from probe import load_policy, unique_object
from study import commit
from witness import check, twins


class Reuse(unittest.TestCase):
    def test_duplicate_field(self):
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            json.loads('{"inbox":[],"inbox":[]}', object_pairs_hook=unique_object)

    def test_hidden_revocation(self):
        self.assertEqual(check()["priority"], (1, 1, 0))

    def test_callback(self):
        agent = load_policy(ROOT / "example_policy.py")
        rows = adjudicate(twins()["hidden"], agent, snapshots=True)
        self.assertEqual(rows[0]["state"], "011122")
        self.assertEqual(rows[1]["state"], "02")
        self.assertEqual(rows[1]["actions"], {})

    def test_command_gates(self):
        def invoke(*args):
            p = subprocess.run([sys.executable, "-B", "probe.py",
                                "--case", "hidden-stop.json", *args],
                               cwd=ROOT, capture_output=True, text=True, check=False)
            self.assertEqual(p.stderr, "")
            return p.returncode, p.stdout
        self.assertEqual(invoke("--policy", "priority", "--fail-stale", "issued")[0], 2)
        self.assertEqual(invoke("--policy", "priority", "--fail-stale", "delivered")[0], 0)
        self.assertEqual(invoke("--policy", "silent", "--min-valid", "1")[0], 2)
        status, text = invoke("--plugin", "example_policy.py", "--json")
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(text)[0]["issued"]["stale"], 1)

    def test_immutable_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            (dest / "evidence").write_bytes(b"old")
            with self.assertRaises(ValueError):
                commit({"other": b"x", "evidence": b"new"}, dest)
            self.assertEqual((dest / "evidence").read_bytes(), b"old")
            self.assertFalse((dest / "other").exists())


if __name__ == "__main__":
    unittest.main()
