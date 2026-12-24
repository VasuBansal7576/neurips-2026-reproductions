import itertools
import json
import unittest
from pathlib import Path

import example_policy
from generate import generate
from replay import Limit, Record, Store, enforce, replay, shrink, unique, validate


class Checks(unittest.TestCase):
    def setUp(self):
        self.t = json.loads(Path("example.json").read_text())

    def test_pairing(self):
        for s in range(16):
            streams = [generate(s, 5, o, 8) for o in ("first", "mix", "last")]
            for t in streams:
                validate(t)
            self.assertEqual(
                len(
                    {tuple(sorted(json.dumps(x) for x in t["events"])) for t in streams}
                ),
                1,
            )

    def test_resurrection(self):
        naive = replay(self.t, "latest", 2)
        self.assertEqual([x["stale"] for x in naive], [0, 2, 2])
        self.assertEqual(replay(self.t, example_policy, 2), naive)
        self.assertTrue(all(x["stale"] == 0 for x in replay(self.t, "guard", 2)))
        mini = shrink(self.t, "latest", 2, 1)
        self.assertEqual(len(mini["events"]), 4)

    def test_honest_failures(self):
        t = {
            "base": {"a": "old"},
            "events": [{"key": "a", "version": 1, "route": "next"}, "tick"],
        }
        row = replay(t, "masks", 1)[0]
        self.assertEqual(
            [row[k] for k in ("markers", "retained", "done", "stale", "miss")],
            [1, 0, 0, 0, 1],
        )
        self.assertEqual(replay(t, "latest", 1)[0]["done"], 1)
        self.assertEqual(replay(t, "joint", 2)[0]["markers"], 1)
        self.assertEqual(replay(t, "joint", 1)[0]["stale"], 1)

        class BadReader:
            store = example_policy.store
            act = lambda s, b, c: dict(b, unknown="bad")

        out = replay(t, BadReader, 1)[0]
        self.assertEqual(
            (out["retained"], out["done"], out["stale"], out["unknown"]), (1, 0, 1, 1)
        )

    def test_validation(self):
        e = self.t["events"][0]
        for bad in [
            dict(e, version=True),
            dict(e, version=2),
            dict(e, secret=2),
            dict(e, route=""),
            dict(e, route=None, key="missing"),
        ]:
            with self.assertRaises(ValueError):
                validate(dict(self.t, events=[bad, "tick"]))
        with self.assertRaises(ValueError):
            json.loads('{"a":1,"a":2}', object_pairs_hook=unique)
        ob = Record("a", 1, "value")
        for items in [
            (ob, ob),
            (Record("a", 2, "future"),),
            (Record("a", 1, "value", True),),
        ]:
            with self.assertRaises(ValueError):
                enforce(Store(), Store(items), ob, Limit(1))

    def test_exhaustive(self):
        # Every 4-step trace over two keys with 3 actions, including returns to base.
        for seq in itertools.product(range(6), repeat=4):
            t = dict(base={"a": "v0", "b": "v0"}, events=[])
            v = dict(a=0, b=0)
            truth = t["base"].copy()
            gold = []
            for x in seq:
                k = "ab"[x % 2]
                v[k] += 1
                route = [None, "v0", "v" + str(v[k])][x // 2]
                t["events"] += [dict(key=k, version=v[k], route=route), "tick"]
                if route:
                    truth[k] = route
                else:
                    truth.pop(k, None)
                gold.append(truth.copy())
            for b, p in itertools.product([1, 2, 3], [1, 2]):
                for row, target in zip(
                    replay(t, "guard", b, p, True), gold, strict=True
                ):
                    self.assertTrue(row["actions"].items() <= target.items())
                    self.assertEqual(len(row["actions"]), row["done"])
                    self.assertEqual(row["miss"], len(target) - row["done"])
                    self.assertLessEqual(row["used"], b)


if __name__ == "__main__":
    unittest.main()
