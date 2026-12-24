"""Small exhaustions and deliberate corruptions of the duration proof."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import combinations_with_replacement as combos, product
from pathlib import Path
import csv, io, json, math, shutil, tempfile, unittest
import lengths, clock, timing, proof

HERE=Path(__file__).resolve().parent

class IntegerVectors(unittest.TestCase):
    def test_extrema(self):
        trials=0
        for cap in range(2,8):
            for n in range(2,7):
                vectors=list(combos(range(1,cap+1),n))
                for t in range(1,cap+2):
                    observed=defaultdict(list)
                    for v in vectors:
                        count=sum(x>=t for x in v)
                        for k in range(count+1):
                            observed[sum(v),k].append(sum(x*x for x in v))
                    for s in range(n,n*cap+1):
                        for k in range(n+1):
                            q=observed.get((s,k))
                            target=None if not q else (min(q),max(q))
                            self.assertEqual(lengths.envelope(n,cap,s,t,k),target)
                            trials+=1
        print('Exhaustive integer extrema',trials)
    def test_deadline(self):
        for n in (79,245):
            for df in [0,1]:
                x=lengths.Summary(n,5200,0,df)
                self.assertTrue(x.satisfies([520]*n))
                self.assertFalse(x.satisfies([519]+[520]*(n-1)))
                self.assertEqual(lengths.min_ge(x,520)[0],n)
        # Correctly reject the same shortcut when there is room for one short failure.
        x=lengths.Summary(500,5200,0,1)
        self.assertTrue(x.satisfies([519]+[520]*499))
        self.assertRaises(ValueError,clock.failure_check,x)
        for df in (0,1):
            s=lengths.Summary(255,2853,779,df)
            self.assertEqual([lengths.max_ge(s,t)[0] for t in (516,517,520)],[26,25,25])
            self.assertEqual([lengths.min_ge(s,t)[0] for t in (516,517,520)],[0,0,0])
            self.assertEqual(s,s.reflect().reflect())
        self.assertRaises(ValueError,lengths.max_ge,s,0)
        self.assertRaises(ValueError,lengths.max_ge,s,522)
        self.assertRaises(ValueError,lengths.Summary,255,2853,779,2)
    def test_subset(self):
        # No sampling independence. Distinct elements only.
        for n in range(3,12):
            for errors in range(n+1):
                for m in range(1,n+1):
                    observed=min(sum(i>=errors for i in group) for group in __import__('itertools').combinations(range(n),m))
                    self.assertEqual(observed,max(0,m-errors))
        # Same 150 draws with repetition could be all one late success.
        self.assertLess(len(set([0]*150)),150)
    def test_shift(self):
        # A compatible vector achieving the exact upper count for one timing convention.
        for df in [0,1]:
            n,x=lengths.max_ge(lengths.Summary(255,2853,779,df),516)
            self.assertEqual(n,26)
            self.assertLessEqual(sum(t>=517 for t in x),25)
            self.assertTrue(F(124,150)<F(8275,10000)<F(8285,10000)<F(125,150))
        # The fallback assumptions have counterexamples to the stronger result.
        # Keep rounded means; disregard the variance. Here 139 successes last 520.
        v=[520]*139+lengths.balanced(116,72750-139*520)
        self.assertTrue(abs(F(sum(v),255)-F(2853,10))<F(1,20))
        self.assertFalse(lengths.Summary(255,2853,779,0).satisfies(v))
        self.assertEqual(sum(x==520 for x in v),139)

class Early(unittest.TestCase):
    def test_single_and_mixed_cells(self):
        # For each failure use 0 for a miss, otherwise the integer alarm action.
        cells=[]
        for d in range(2,6):
            for f in range(2,6):
                for v in combos(range(d+1),f):
                    r=F(sum(t!=0 for t in v),f)
                    j=F(sum(d-t for t in v if t),f*d)
                    q=[F(sum(t!=0 and d-t>=h*d for t in v),f) for h in self.levels]
                    for s in (F(1,2),F(3,4),F(1)):
                        b=(r+s)/2
                        a=(j+s)/2
                        if F(1,2)<a<b<1:
                            cells.append((r,j,b,a,q))
        cases=0
        for i,(r,j,b,a,q) in enumerate(cells):
            for p in [0,1]:
                if p:
                    rr,jj,bb,aa,qq=cells[(17*i+11)%len(cells)]
                    r,j,b,a=[(x+y)/2 for x,y in zip([r,j,b,a],[rr,jj,bb,aa])]
                    q=[(x+y)/2 for x,y in zip(q,qq)]
                self.assertEqual(2*(b-a),r-j)
                bb,aa=F(round(1000*b),1000),F(round(1000*a),1000)
                if aa-timing.TOL<=F(1,2) or bb+timing.TOL>=1 or aa+timing.TOL>=bb-timing.TOL:
                    continue
                res=timing.bounds(bb,aa)
                for k,x in [('recall',r),('alarm_time_mass',r-j),('lead_per_hit',j/r),('lead_per_failure',j)]:
                    self.assertLessEqual(res[k+'_min'],x)
                    self.assertGreaterEqual(res[k+'_max'],x)
                for h,x in zip(self.levels,q):
                    self.assertLessEqual(timing.lower(bb,aa,h),x)
                cases+=1
        print('Single-cell and mixed-cell checks',cases)
    levels=[F(0),F(1,100),F(1,5),F(2,5),F(1,2),F(1)]
    def test_metric_conventions(self):
        b,a=F(834,1000),F(663,1000)
        self.assertEqual(timing.lower(b,a,F(1,5)),F(239,1000))
        self.assertEqual(timing.bounds(b,a)['lead_per_hit_min'],F(325,669))
        self.assertRaises(ValueError,timing.cell,b,b)
        self.assertRaises(ValueError,timing.cell,F(4,10),F(45,100))
        self.assertRaises(ValueError,timing.exact,b,a,F(-1))
        # Different cohorts break the identity. A runaway accuracy metric also does.
        b1=F(1)  # first group, all detections at final action and no false positives
        a2=F(3,4) # unrelated group with half the horizon remaining on all detections
        self.assertNotEqual(2*(b1-a2),1)

class Files(unittest.TestCase):
    def test_rejections(self):
        with tempfile.TemporaryDirectory() as td:
            tmp=Path(td)
            for x in 'scope.lock timing.lock sources.json table1.json auxiliary.json QUESTION.md TIMING-QUESTION.md frontier.csv limits.json focus.csv synthetic.json warning.csv summary.csv'.split():
                shutil.copyfile(HERE/x,tmp/x)
            failures=0
            def reject(filename,b,stage):
                nonlocal failures
                f=tmp/filename
                orig=f.read_bytes()
                self.assertNotEqual(orig,b)
                f.write_bytes(b)
                with self.assertRaises((ValueError,KeyError,IndexError)):
                    stage(tmp)
                f.write_bytes(orig)
                failures+=1
            for x in ['scope.lock','timing.lock','sources.json','auxiliary.json','table1.json']:
                reject(x,(tmp/x).read_bytes()+b' ',proof.source)
            for name,k,sub,row_no in [
                ('frontier.csv','action','515',519),('frontier.csv','lead','1',519),
                ('frontier.csv','fp_high','24',519),('frontier.csv','wacc_min_150','1.0',519),
                ('frontier.csv','sd_divisor','n-1',0),('frontier.csv','twa_max_any','0.6',519),
                ('focus.csv','wacc_min_all','0.92',0),('summary.csv','recall_min','0.80',0),
                ('warning.csv','minimum_fraction','0.4',323),('warning.csv','exact','1/2',323)]:
                r=proof.rows(tmp,name)
                r[row_no][k]=sub
                stage=proof.check_frontier if name in ['frontier.csv','focus.csv'] else proof.check_timing
                reject(name,clock.as_csv(r).encode(),stage)
            z='synthetic.json'
            for mode in range(3):
                v=json.loads((tmp/z).read_bytes())
                rec=v['solutions']['OpenVLA/population']['success_extremes']
                if mode==0:
                    rec['520'][1][0][0]+=1
                elif mode==1:
                    rec['520'][1]=rec['520'][0]
                else:
                    rec['1'][1][0][1]+=1
                reject(z,json.dumps(v).encode(),proof.check_frontier)
            self.assertRaises(ValueError,proof.exclusion,255,2853,779,0,520,25)
            self.assertRaises(ValueError,proof.exclusion,255,2853,779,1,516,26)
            print('Detected edits and false exclusions',failures+2)

if __name__=='__main__':
    unittest.main()
