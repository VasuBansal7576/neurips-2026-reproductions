import unittest
from collections import Counter
from itertools import combinations
from hns.splits import generate, encode, validate


class PartitionTests(unittest.TestCase):
    def test_reused_identities_across_independent_fits(self):
        rows=generate()
        for roles,unique,overlap in [
            ({"train"},400,[94,83,93]),
            ({"cal"},99,[2,3,1]),
            ({"seen"},248,[22,23,25]),
            ({"unseen"},350,[50,0,50]),
            ({"seen","unseen"},444,[132,113,135]),
        ]:
            ids=[{r.key for r in rows if r.seed==s and r.role in roles} for s in range(3)]
            self.assertEqual(len(set.union(*ids)),unique)
            self.assertEqual([len(a&b) for a,b in combinations(ids,2)],overlap)

    def test_three_paired_label_free_partitions(self):
        rows=generate()
        self.assertEqual(len(rows),1500)
        self.assertEqual(encode(rows),encode(generate()))
        for seed,held in enumerate(({0,3,5},{5,7,8},{6,8,9})):
            sub=[r for r in rows if r.seed==seed]
            self.assertEqual(len({(r.task,r.episode) for r in sub}),500)
            self.assertEqual({r.task for r in sub if r.role=="unseen"},held)
            for t in range(10):
                actual=Counter(r.role for r in sub if r.task==t)
                self.assertEqual(actual,{"unseen":50} if t in held else {"train":30,"cal":5,"seen":15})
        validate(rows)
        with self.assertRaises(ValueError):
            validate([rows[1], *rows[1:]])
