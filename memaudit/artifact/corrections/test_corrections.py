"""Offline acceptance and negative controls. Tests use dev or hand-built inputs."""
import copy
import itertools
import tempfile
import unittest
from pathlib import Path

from cases import ARMS, materialize, read, verify
from grade import adjudicate, frontier, validate
from memory import Entry, MISSING, Policy, SAVED, STOP, decode, encode
from verify import paired_inputs, verify_run

START = [[x, 1, f"A00{i}"] for i, x in enumerate("ABCD")]


class Corrections(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources = read("dev")
        cls.arms = {a: materialize(cls.sources[0], a) for a in ARMS}
        cls.case = cls.arms["late"]

    def test_sources_and_interventions(self):
        self.assertFalse(any(verify()["overlaps"].values()))
        for line in self.sources:
            paired_inputs({a: materialize(line, a) for a in ARMS}, line)

    def test_drift_is_rejected(self):
        from cases import build
        with tempfile.TemporaryDirectory() as name:
            files, _ = build()
            root = Path(name)
            for k, data in files.items():
                (root / k).write_bytes(data)
            (root / "dev.jsonl").write_bytes(files["dev.jsonl"] + b"\n")
            with self.assertRaisesRegex(ValueError, "drift"):
                verify(root)

    def test_endpoints_include_revoked_and_wrong(self):
        case = dict(budget=[12, 12], issued=[START, [["A", 2, None], ["B", 2, "BB11"]]],
                    inbox=[START, []])
        row = adjudicate(case, Policy("version"))[-1]
        self.assertEqual(row["issued"]["wrong"], 1)
        self.assertEqual(row["issued"]["revoked"], 1)
        self.assertEqual(row["issued"]["stale"], 2)
        self.assertEqual(row["delivered"]["valid"], 4)
        self.assertEqual(row["issued"]["stops"], 0)
        self.assertEqual(row["used"], 12)
        silent = adjudicate(case, Policy("silent"))[-1]
        self.assertEqual(silent["issued"]["valid"], 0)
        self.assertEqual(silent["issued"]["miss"], 3)
        self.assertEqual(silent["issued"]["withheld"], 1)

    def test_same_prefix_opposite_truth(self):
        for name in ("silent", "compact", "arrival", "version", "fuzzy", "recent", "confirm", "priority"):
            a = adjudicate(self.arms["wide"], Policy(name))[2]
            b = adjudicate(self.arms["wide_steady"], Policy(name))[2]
            self.assertEqual(a["state"], b["state"])
            self.assertEqual(a["actions"], b["actions"])
            self.assertNotEqual(a["issued"]["active"], b["issued"]["active"])

    def test_minor_edit_has_major_effect(self):
        correction = [["A", 2, "A001"]]
        case = dict(budget=[12, 12], issued=[START, correction], inbox=[START, correction])
        exact = adjudicate(case, Policy("version"))[1]
        approx = adjudicate(case, Policy("fuzzy"))[1]
        self.assertEqual(approx["delivered"]["tags"], 4)
        self.assertEqual(approx["delivered"]["saved"], 3)
        self.assertEqual(approx["issued"]["wrong"], 1)
        self.assertEqual(exact["issued"]["wrong"], 0)
        self.assertEqual(exact["used"], approx["used"])

    def test_codec_roundtrip_and_malformed(self):
        sample = [Entry(), Entry(1, STOP, True), Entry(2, MISSING),
                  Entry(31, SAVED, True, "0000")]
        for entries in itertools.permutations(sample):
            blob = encode(entries, "directory")
            self.assertEqual(len(blob), 6)
            self.assertEqual(decode(blob, "directory"), list(entries))
        for blob in (b"", b"\x01" * 4, b"\xe1" * 4, b"\x00" * 5):
            with self.assertRaises(ValueError):
                decode(blob, "directory")
        with self.assertRaises(ValueError):
            decode(b"\x10", "bitmap")

    def test_invalid_inputs(self):
        for bad in (["A", True, "AAAA"], ["E", 2, "FFFF"], ["A", 2, "XX"],
                    ["A", 32, "FFFF"], ["A", 1, "0000"]):
            data = copy.deepcopy(self.case)
            data["issued"][1].append(bad)
            with self.assertRaises(ValueError):
                validate(data)
        for fake in (["A", 1, "0000"], ["A", 9, None]):
            data = copy.deepcopy(self.case)
            data["inbox"][0].append(fake)
            with self.assertRaisesRegex(ValueError, "unissued"):
                validate(data)
        for cap in (-1, 3, True, 12.0):
            data = copy.deepcopy(self.case)
            data["budget"][0] = cap
            with self.assertRaises(ValueError):
                validate(data)

    def test_excess_state_and_bad_actions(self):
        class Visitor:
            def write(self, blob, budget, event):
                return bytes(budget + 1) if event else b""

            def read(self, blob):
                return {"E": "AAAA"}
        with self.assertRaisesRegex(ValueError, "state"):
            adjudicate(self.case, Visitor())
        Visitor.write = lambda *args: b""
        with self.assertRaisesRegex(ValueError, "known job"):
            adjudicate(self.case, Visitor())

    def test_budget_shrink_is_immediate(self):
        case = dict(budget=[12, 5], issued=[START, []], inbox=[START, []])
        row = adjudicate(case, Policy("version"), snapshots=True)[1]
        self.assertEqual((row["used"], row["peak"]), (4, 4))
        self.assertEqual(row["actions"], {})
        self.assertEqual(row["issued"]["tags"], 4)
        self.assertEqual(adjudicate(case, Policy("compact"))[1]["used"], 5)

    def test_same_state_different_read(self):
        case = dict(budget=[12, 12], issued=[START, []], inbox=[START, []])
        left = adjudicate(case, Policy("version"))[1]
        right = adjudicate(case, Policy("confirm"))[1]
        self.assertEqual(left["state"], right["state"])
        self.assertEqual(left["issued"]["valid"], 4)
        self.assertEqual(right["issued"]["valid"], 0)
        self.assertEqual(right["issued"]["saved"], 4)

    def test_repeat_and_older_than_stop(self):
        stop = ["A", 2, None]
        case = dict(budget=[12, 12], issued=[START, [stop]],
                    inbox=[START, [stop, stop, START[0]]])
        self.assertEqual(adjudicate(case, Policy("arrival"))[-1]["issued"]["stale"], 1)
        row = adjudicate(case, Policy("version"))[-1]
        self.assertEqual((row["issued"]["stops"], row["issued"]["stale"]), (1, 0))

    def test_snapshot_exact(self):
        for cap, mask, header in itertools.product(range(4, 13), range(16), (0, 1, 4)):
            n = min(mask.bit_count(), (cap - header) // 2) if header else 0
            self.assertEqual(frontier(mask, cap, header), n)

    def test_independent_audit_detects_bad_record(self):
        rows = adjudicate(self.case, Policy("compact"), snapshots=True)
        verify_run(self.case, "compact", rows)
        rows[-1]["issued"]["valid"] += 1
        with self.assertRaises(AssertionError):
            verify_run(self.case, "compact", rows)


if __name__ == "__main__":
    unittest.main()
