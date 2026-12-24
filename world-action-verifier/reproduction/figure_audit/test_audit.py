from fractions import Fraction as F
from itertools import product
from math import sqrt, isclose
from statistics import mean,stdev,pstdev
from copy import deepcopy
from pathlib import Path
import hashlib,json,unittest
import moments,grid,bounds
from moments import HERE,Box,box,MODES,NAMES,recover

class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fig=json.loads((HERE/'coordinates.json').read_text())

    def test_math_enclosure(self):
        for ax,bx in [((-3,2),(2,3)),((-6,-3),(-3,-1)),((0,3),(-2,-1))]:
            a,b=[Box(*map(F,x)) for x in (ax,bx)]
            for u,v in product(range(ax[0],ax[1]+1),range(bx[0],bx[1]+1)):
                self.assertTrue((a*b).has(u*v) and (a/b).has(F(u,v)) and (a-b).has(u-v) and a.sq().has(u**2))
        with self.assertRaises(ValueError):box(1)/box(0,1)

    def test_unchanged_sources_and_plans(self):
        for name in ['plan.lock','bounds.lock']:
            for raw in (HERE/name).read_text().splitlines()[1:]:
                sha,path=raw.split('  ',1)
                if '/' not in path:
                    self.assertEqual(hashlib.sha256((HERE/path).read_bytes()).hexdigest(),sha)
        self.assertEqual(self.fig[0]['legend_sha256'],self.fig[1]['legend_sha256'])

    def test_mutated_whisker(self):
        p=deepcopy(self.fig[0])
        p['cells']['Random']['upper']='171.98'
        with self.assertRaisesRegex(ValueError,'midpoint'):recover(p)

    def test_mutated_axis(self):
        p=deepcopy(self.fig[1]);p['axis_y'][1]='103.1'
        with self.assertRaisesRegex(ValueError,'middle tick'):recover(p)

    def test_mutated_entire_bar(self):
        p=deepcopy(self.fig[1])
        for k in ('upper','lower','top'):
            p['cells']['Random'][k]=str(F(p['cells']['Random'][k])+F(1,100))
        a,b=recover(self.fig[0])['Random'],recover(p)['Random']
        self.assertFalse(moments.diff_rec(a,b,5,MODES[0]).has(0))

    def test_grid_certificates(self):
        rows=grid.report()
        self.assertEqual(len(rows),5)
        self.assertTrue(all(r['worst_control_pdf_error']<5e-7 and
                            r['at_least_this_many_distinct_synthetic_controls']>=2 for r in rows.values()))
        for xs in product(range(3),repeat=4):
            t=sum(xs);q=sum(v*v for v in xs)
            self.assertIn(tuple(sorted(xs)),grid.examples(t,q,limit=99))

    def test_deletion_under_three_conventions(self):
        for original in [(2,7,3,2,5),(5,9,2,8),(1,4,11,6,5,10)]:
            for mode in MODES:
                def xys(xs):
                    sd={'sample SD':stdev(xs),'population SD':pstdev(xs),
                        'standard error':stdev(xs)/sqrt(len(xs))}[mode]
                    return (box(F(mean(xs)),F(1,10**10)),box(F(sd),F(1,10**10)),None,None)
                for j in range(len(original)):
                    rem=original[:j]+original[j+1:]
                    self.assertTrue(moments.diff_rec(xys(original),xys(rem),len(original),mode).has(0))

    def test_equal_size_one_replacement_necessary(self):
        for xs in product((1,3,6),repeat=5):
            ys=xs[:-1]+(7,)
            def rec(z):return box(F(sum(z),len(z))),box(F(stdev(z)),F(1,10**10))
            self.assertTrue(moments.one_replaced(rec(xs),rec(ys),5))
        result=moments.report()
        self.assertEqual([k for k,r in result['rows'].items() if not r['one_replaced_five_to_five_necessary_condition']],['Ours','Oracle'])

    def test_all_small_gap_panels(self):
        # Independent enumerated outcomes. Any actual panel must obey the
        # centered-deviation bound. Include zeros, which count as non-wins.
        for n in range(2,7):
            for d in product((-1,0,1,3),repeat=n):
                if sum(d)<=0:continue
                g=F(sum(d),n)
                ss=sum((v-g)**2 for v in d)
                self.assertLessEqual(sum(v<=0 for v in d),bounds.max_nonwins(n,g,ss))

    def test_attainment_with_explicit_arrays(self):
        # Check all 36 two-level constructions using floating sample statistics
        # without consulting the closed-form interval calculation.
        for label,p in bounds.report().items():
            n=int(label[-1]);panel=self.fig[0 if label.startswith('v1') else 1]
            for mode,comparisons in p.items():
                for r in comparisons.values():
                    k=r['possible_nonwins'] or 1
                    std0=sqrt((n-k)/(n*k));std1=-sqrt(k/(n*(n-k)))
                    raw=[std0]*k+[std1]*(n-k)
                    rad={'sample SD':sqrt(n-1),'population SD':sqrt(n),'standard error':sqrt(n*(n-1))}[mode]
                    pair=[]
                    for name,sign in ((r['lower_mean'],1),(r['higher_mean'],-1)):
                        m,h=map(float,moments.center(panel,name))
                        vals=[m+sign*h*rad*a for a in raw]
                        self.assertTrue(min(vals)>=0 and isclose(mean(vals),m))
                        half={'sample SD':stdev(vals),'population SD':pstdev(vals),'standard error':stdev(vals)/sqrt(n)}[mode]
                        self.assertTrue(isclose(half,h));pair.append(vals)
                    self.assertEqual(sum(a<b for a,b in zip(*pair)),r['min_strict_wins'])

    def test_expected_contrasts(self):
        b=bounds.report()
        for n in (4,5):
            m=b[f'v2 n={n}']
            self.assertTrue(m[MODES[0]]['Random']['all_pairs_separated'])
            self.assertFalse(m[MODES[2]]['Random']['all_pairs_separated'])
        self.assertFalse(b['v2 n=5'][MODES[1]]['Random']['all_pairs_separated'])

if __name__=='__main__':unittest.main()
