import itertools
import unittest

from recovery import POLICIES, paired, simulate


def event(k, v, a):
    return dict(key=k, version=v, route=a)


def trace(*events):
    return dict(base={}, events=[*events, "tick"])


oak = event("A", 1, "oak")
stop = event("A", 2, None)
pine = event("A", 3, "pine")
other = event("B", 1, "bay")


class Recovery(unittest.TestCase):
    def test_minimal(self):
        for t in (trace(stop, "restart", oak), trace(oak, stop, "restart", oak)):
            self.assertEqual(simulate(t, "tagged", 2)[0]["stale"], 1)
            self.assertEqual(simulate(t, "resident", 2)[0]["stale"], 0)
        for x in (oak, stop, pine):
            self.assertEqual(simulate(trace(x), "arrival", 2)[0]["stale"], 0)

    def test_eviction(self):
        t = trace(stop, other, "restart", oak)
        self.assertEqual(simulate(t, "resident", 2)[0]["stale"], 1)
        self.assertEqual(simulate(t, "resident", 3)[0]["stale"], 0)
        self.assertEqual(simulate(t, "directory", 3, keys=("A", "B"))[0]["done"], 1)
        self.assertFalse(simulate(t, "directory", 3)[0]["feasible"])

    def test_contradiction(self):
        for x in (
            event("A", 1, "other"),
            event("A", True, None),
            event("Z", 3, "other"),
        ):
            with self.assertRaises(ValueError):
                simulate(trace(oak, x), "resident")

    def test_exhaustive(self):
        for seq in itertools.product([oak, stop, pine, other], repeat=4):
            expected = {}
            for x in sorted(seq, key=lambda e: e["version"]):
                expected[x["key"]] = x["route"]
            expected = {k: v for k, v in expected.items() if v}
            for policy in POLICIES:
                for budget in (2, 3, 4):
                    r = simulate(
                        trace(*seq[:2], "restart", *seq[2:]),
                        policy,
                        budget,
                        keys=("A", "B"),
                        detail=True,
                    )[0]
                    self.assertLessEqual(r["billed"], budget)
                    self.assertLessEqual(r["used"], r["billed"])
                    if (
                        policy in ("reserved", "directory", "silent")
                        or policy == "resident"
                        and budget >= 4
                    ):
                        self.assertTrue(r["actions"].items() <= expected.items())
                    if policy in ("directory", "resident", "reserved") and budget >= 4:
                        self.assertEqual(r["actions"], expected)

    def test_timing(self):
        for seed in range(900, 905):
            arms = dict(paired(seed))
            for p in POLICIES:
                rows = {a: simulate(t, p, 8, detail=True) for a, t in arms.items()}
                for a, b in rows.values():
                    self.assertEqual(a["truth"], b["truth"])
                    self.assertEqual(b["truth"], rows["ordered"][1]["truth"])
                self.assertEqual(
                    rows["ordered"][0]["state"], rows["ordered"][1]["state"]
                )
                if p in ("directory", "reserved"):
                    self.assertEqual(
                        rows["duplicate"][1]["state"], rows["ordered"][1]["state"]
                    )

    def test_prefix_only(self):
        r = simulate(
            trace(oak, "tick", "restart", pine, stop), "resident", 2, detail=True
        )
        self.assertEqual(r[0]["truth"]["A"], (1, "oak"))
        self.assertEqual(r[1]["actions"], {"A": "pine"})
