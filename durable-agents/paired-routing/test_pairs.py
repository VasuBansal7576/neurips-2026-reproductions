from itertools import product
from io import StringIO
import unittest
from pairs import Q,actual,derive,feasible,sign,outcome


class Audit(unittest.TestCase):
    def test_coin_flips(self):
        # Independent exhaustive two-tailed test (distance to the mid-point).
        for n in range(12):
            counts=[sum(bits) for bits in product((0,1),repeat=n)]
            for x in range(n+1):
                right=sum(abs(2*k-n)>=abs(2*x-n) for k in counts)
                self.assertEqual(sign(x,n-x),Q(right,2**n))

    def test_complete_inversion(self):
        # Generate all paired panels through five observations without using the overlap formula.
        for n in range(1,6):
            groups={}
            for cells in product(range(4),repeat=n):
                both,u,v,none=(cells.count(k) for k in range(4))
                groups.setdefault((both+u,both+v),set()).add((both,u,v,none))
            for (a,b),tables in groups.items():
                for p in sorted(set(f'{float(sign(u,v)):.3f}' for _,u,v,_ in tables)):
                    expected={t for t in tables if abs(sign(t[1],t[2])-Q(p))<=Q(1,2000)}
                    got={(r['both'],r['only_a'],r['only_b'],r['neither']) for r in feasible(n,a,b,p)}
                    self.assertEqual(got,expected)

    def test_printed(self):
        rows=derive()['paired']
        self.assertEqual([len(r['tables']) for r in rows],[1,129,1,1])
        self.assertEqual([r['tables'][0]['only_b'] for r in rows if len(r['tables'])==1],[7,24,13])
        self.assertEqual(rows[0]['tables'],feasible(80,36,39,'0.55'))
        self.assertEqual(rows[-1]['tables'][0]['sign_fraction'],'15/8192')
        self.assertEqual(rows[1]['at_80_percent'],['-1/5','383/5'])
        self.assertEqual(rows[2]['tables'][0]['oracle_solves'],146)

    def test_independent_published_aggregates(self):
        t=derive()
        for r in t['paired']:
            for x in r['tables']:
                self.assertEqual(x['both']+x['only_a'],r['a'])
                self.assertEqual(x['both']+x['only_b'],r['b'])
                self.assertEqual(x['neither']+x['oracle_solves'],r['n'])
                self.assertAlmostEqual(float(Q(x['sign_fraction'])), float(r['p']),delta=.0005)
        self.assertTrue(all(Q(x['worst_rounded_ratio_lower_bound'])>3 for x in t['cost']))

    def test_fail_closed(self):
        for args in [(0,0,0,'1.000'),(3,4,1,'0.1'),(4,4,0,'1.000'),(4,4,2,'1'),(4,4,2,.2)]:
            with self.assertRaises(ValueError):feasible(*args)

    def test_route_from_rows(self):
        # For every router on this miniature data, the prediction matches direct grading.
        rows=[(1,1),(1,0),(0,1),(0,1),(0,0)]
        for picks in product('ab',repeat=len(rows)):
            f='case,a,b,pick\n'+''.join(f'{i},{a},{b},{p}\n' for i,((a,b),p) in enumerate(zip(rows,picks)))
            saved=actual(StringIO(f))
            self.assertEqual(outcome(saved,Q(saved['correct_on_decisive'],saved['decisive_cases'])),saved['versus_b'])
            self.assertLessEqual(saved['chosen'],saved['oracle'])
        self.assertEqual(actual(StringIO('case,a,b,pick\nX,1,1,b\n'))['decisive_cases'],0)

    def test_reject_incomplete(self):
        for row in ('','P,0,1,a\nP,0,1,a','X,1,,a','X,2,0,a','Y,1,1,b,extra','Z,0,0','N,0,1,z'):
            with self.assertRaises(ValueError):actual(StringIO('case,a,b,pick\n'+row))

    def test_reversed_arms(self):
        for d in derive()['paired']:
            got=feasible(d['n'],d['b'],d['a'],d['p'])
            for r,s in zip(d['tables'],got):
                self.assertEqual((r['only_a'],r['sign_fraction']),(s['only_b'],s['sign_fraction']))
                self.assertEqual(Q(r['threshold_vs_b'])+Q(s['threshold_vs_b']),1)

if __name__=='__main__':unittest.main()
