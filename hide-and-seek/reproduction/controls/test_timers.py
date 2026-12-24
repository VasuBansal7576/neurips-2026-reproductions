import csv,io,itertools,math,random,unittest
from fractions import Fraction as R
import timers as q
def brute(cases,cost,lead=None,task=False):
    choices=[range(1,max(i.T for i in cases)+2)]*((1+max(i.task for i in cases)) if task else 1)
    allpairs=set()
    for clocks in itertools.product(*choices):
        price=0;value=R()
        for row in cases:
            t=clocks[row.task] if task else clocks[0]
            if row.T<t:continue
            if not row.failure:price+=1
            elif lead is None:value+=1-R(t,row.T)
            elif row.T-t>=lead:value+=1
        allpairs.add((price,value))
    best=max(y for x,y in allpairs if x<=cost)
    mix=max([best]+[v+(w-v)*R(cost-i,j-i) for (i,v),(j,w) in itertools.product(allpairs,repeat=2) if i<=cost<j])
    return tuple(float(v/sum(r.failure for r in cases)) for v in (best,mix))
def fresh(rows,trigger):
    f=[x.T for x in rows if x.failure];s=[x.T for x in rows if not x.failure]
    t=trigger if trigger is not None else math.inf
    tn=sum(T<t for T in s);tp=sum(T>=t for T in f)
    return {'tp':tp,'fp':len(s)-tn,'fn':len(f)-tp,'tn':tn,
            'bACC':(tn/len(s)+tp/len(f))/2,'wACC':(tn+tp)/len(rows),
            'TWA':(tn/len(s)+sum(1-t/T for T in f if t<=T)/len(f))/2,
            **{'recall'+str(k):sum(t<=T-k for T in f)/len(f) for k in q.LEADS}}
class Clock(unittest.TestCase):
    def test_hull(self):
        rng=random.Random(137);tested=0
        for i in range(45):
            cases=tuple(q.Case(t%2,t,f,rng.randint(1,7)) for t,f in enumerate([1,1,0,0,0,1,0]))
            for l in (0,1,3,7,None):
                h=q.envelope(cases,l)
                for b in (0,1,2,3,4):
                    self.assertEqual(tuple(h[b].values()),brute(cases,b,l)+brute(cases,b,l,True))
                    tested+=1
        self.assertEqual(tested,1125)
    def test_cal(self):
        # Rank not available. If available, do not alarm on a tied duration.
        x=[q.Case(0,i,0,12) for i in range(12)]
        self.assertIsNone(q.calibrate(x[:3],'0.20'))
        self.assertEqual(q.calibrate(x,'0.20'),13)
        self.assertEqual(q.calibrate(x,'0.20',4),16)
        self.assertEqual(q.calibrate(x+[q.Case(1,2,1,100)],'0.20'),13)
    def test_active(self):
        x=[q.Case(0,1,0,4),q.Case(0,2,1,5)]
        self.assertEqual(q.grade(x,q.scheduled(x,5))['TWA'],.5)
        self.assertEqual(q.grade(x,q.scheduled(x,5))['bACC'],1)
        self.assertEqual(q.grade(x,q.scheduled(x,4))['bACC'],.5)
        self.assertRaises(ValueError,q.grade,x,[5,3])
    def test_panels(self):
        m=q.splitmap(q.STUDY/'protocol/splits.csv')
        cohorts={seed:q.read_source(seed) for seed in q.SEEDS}
        table=q.simple(m)
        for row in csv.DictReader(io.StringIO(table['calibrated.csv'])):
            seed=int(row['dataset_seed']);part=int(row['partition']);tr=int(row['trigger']) if row['trigger'] else None
            cases=[x for x in cohorts[seed] if m[part][x.key]==row['role']]
            if row['name'].startswith('cal_timer'):
                lengths=sorted(x.T for x in cohorts[seed] if not x.failure and m[part][x.key]=='cal')
                i=((len(lengths)+1)*(100-int(round(float(row['alpha'])*100)))+99)//100
                if i>len(lengths):self.assertIsNone(tr)
                else:
                    target=lengths[i-1]+1
                    if row['name'].endswith('4'):target=((target+3)//4)*4
                    self.assertEqual(tr,target)
            for k,v in fresh(cases,tr).items():self.assertAlmostEqual(float(row[k]),v,places=12)
        flat=tuple(v for panel in cohorts.values() for v in panel)
        for r in csv.DictReader(io.StringIO(table['by_panel.csv'])):
            trig=int(r['timer']) if r['timer'] else None
            group=flat if r['panel']=='pooled' else flat[500:] if r['panel']=='extension' else cohorts[int(r['panel'])]
            for k,v in fresh(group,trig).items():self.assertAlmostEqual(float(r[k]),v,places=12)
    def test_timers(self):
        # All failed rollouts are censored at the same limit. Check the closed-form
        # timely recall bound: zero or one for a shared fixed timer, a line for mixtures.
        for seed in q.SEEDS:
            panel=q.read_source(seed)
            self.assertEqual({a.T for a in panel if a.failure},{520})
            for l in q.LEADS:
                n=sum(a.T>=520-l for a in panel if not a.failure)
                vals=q.envelope(panel,l)
                for b,r in enumerate(vals):
                    self.assertEqual(r['clock'],float(b>=n))
                    self.assertEqual(r['mixture'],1 if not n else min(1,b/n))
if __name__=='__main__':unittest.main(verbosity=2)
