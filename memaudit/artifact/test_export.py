import json
import unittest
from pathlib import Path

from score_export import Limit, score


class Audit(unittest.TestCase):
    def setUp(self):
        self.t, self.s = [
            json.loads(Path(f + ".json").read_text()) for f in ("example", "snapshots")
        ]

    def test_reader(self):
        x = score(self.t, self.s, Limit(2))[0]
        self.assertEqual(x["observed"]["stale"], 1)
        self.assertEqual(x["simulated_reader"]["stale"], 0)
        self.assertEqual(x["action_disagreements"], ["weekly"])

    def test_provenance(self):
        for change in (dict(version=7), dict(route="fake"), dict(mark=True)):
            bad = dict(self.s[0]["items"][0], **change)
            s = [dict(self.s[0], items=[bad, self.s[0]["items"][1]])] + self.s[1:]
            with self.assertRaises(ValueError):
                score(self.t, s, Limit(2))
        with self.assertRaises(ValueError):
            score(self.t, self.s[:-1], Limit(2))
