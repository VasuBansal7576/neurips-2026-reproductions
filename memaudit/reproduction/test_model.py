import itertools
import unittest

import audit
import orders
from model import (
    VALID,
    B,
    build,
    check,
    cost,
    enumerate_stores,
    groups,
    optimum,
    package,
    score,
    select,
)


class Verification(unittest.TestCase):
    def test_corruption(self):
        rows, w = build(11)
        p = package(11, rows, w)
        p["candidates"][3]["cost"] += 1
        with self.assertRaises(AssertionError):
            audit.inspect_package(audit.pinned(), p)
        for xs, b in [([rows[0], rows[1]], 10), ([rows[0]], 1)]:
            with self.assertRaises(ValueError):
                check(xs, b, w)

    def test_independent_product(self):
        rows, w = build(12)
        table = enumerate_stores(rows, w)
        choices = [[None] + g for g in groups(rows)]
        full = []
        for path in itertools.product(*choices):
            store = list(filter(None, path))
            if cost(store) <= 16:
                full.append(
                    (
                        cost(store),
                        score(store, w)[0],
                        {r.representation_type for r in store},
                    )
                )
        for b in B:
            for mask in range(4):
                ban = {v for j, v in enumerate(VALID) if mask >> j & 1}
                vals = [
                    v for c, v, kinds in full if c <= b and not ban.intersection(kinds)
                ]
                xs, cert = optimum(table, b, mask)
                self.assertEqual(len(vals), cert["feasible"])
                self.assertAlmostEqual(max(vals), cert["upper_ticks"] / 1e4)
                self.assertAlmostEqual(max(vals), check(xs, b, w)[0])

    def test_clipping(self):
        rows, w = build(4)
        a, b = rows[10], rows[12]
        self.assertAlmostEqual(score([a, b], w)[3], 1.0)
        self.assertGreater(sum(score([r], w)[0] for r in (a, b)), score([a, b], w)[0])

    def test_orders(self):
        for p in orders.schedules():
            self.assertLess(p.index(3), p.index(4))
            self.assertLess(p.index(5), p.index(6))
        self.assertEqual(len(orders.masks()), 1260)

    def test_zero_budget(self):
        rows, w = build(3)
        self.assertEqual(select(rows, 0, w, "oracle_gvt"), [])
        self.assertEqual(optimum(enumerate_stores(rows, w), 0, 0)[0], ())
