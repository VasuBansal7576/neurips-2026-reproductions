import unittest

from load import decode, origins, scores, select, streams
from tools import recovery, replay


class Release(unittest.TestCase):
    def test_trace_digest(self):
        row, t = next(streams("development"))
        row["events"][0]["route"] = "changed"
        with self.assertRaises(ValueError):
            decode(row)

    def test_overlap(self):
        import collections

        seen = collections.defaultdict(set)
        for r in origins("development"):
            seen[r["stream_id"]].add(r["original_split"])
        self.assertEqual(sum(len(a) > 1 for a in seen.values()), 18)
        self.assertTrue(all(r["original_split"] == "test" for r in origins("grouped")))

    def test_anchors(self):
        for split in ("development", "grouped", "transfer", "recovery"):
            r, t = next(streams(split))
            rows = iter(scores(split, r["stream_id"]))
            if split == "recovery":
                actual = recovery.simulate(t, "arrival", 6, 1)
            else:
                actual = replay.replay(t, "original", 2, 1)
            for a in actual:
                x = next(rows)
                self.assertEqual(a, {k: x[k] for k in a})

    def test_pair_truth(self):
        from tools.recovery import simulate

        for arm in ("ordered", "delayed", "duplicate", "replay"):
            row, t = select("recovery", 20000, arm)
            results = simulate(t, "directory", 8, detail=True)
            if arm == "ordered":
                truth = results[0]["truth"]
            for r in results:
                self.assertEqual(truth, r["truth"])
