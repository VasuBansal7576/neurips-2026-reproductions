"""Negative controls for deadline bias. All clocks act on one-based action endpoints."""
from bisect import bisect_left
from collections import Counter,defaultdict
import argparse,csv,hashlib,io,json,itertools,math
from fractions import Fraction
from functools import lru_cache
from pathlib import Path
from statistics import mean
from typing import NamedTuple
HERE=Path(__file__).resolve().parent
STUDY=HERE.parent if (HERE.parent/'protocol/primary.json').is_file() else HERE.parents[1]/'hide-seek-submission/independent'
SEEDS=(7,101,202,303,404,505,606,707,808,909)
ALPHAS=('0.15','0.20','0.25')
LEADS=(0,20,50,100,200)
F=Fraction
def need(x,msg):
    if not x:raise ValueError(msg)
def digest(raw):return hashlib.sha256(raw).hexdigest()
def splitmap(file):
    need(digest(file.read_bytes())=='69c58c463233a6fe3a78f6db9dedfa384b32cc8c28295b4715f2643e2e5dfd41','frozen split')
    m={p:{} for p in range(3)}
    for r in csv.DictReader(io.StringIO(file.read_text())):
        m[int(r['seed'])][int(r['task']),int(r['episode'])]=r['role']
    return m
class Case(NamedTuple):
    task:int
    episode:int
    failure:int
    T:int
    @property
    def key(self):return self.task,self.episode
def read_source(seed,folder=HERE/'index'):
    p=folder/f's{seed}.json'
    src=json.loads(p.read_bytes())
    other=json.loads((folder/f'check-{seed}.json').read_bytes())
    need(7==seed or seed in SEEDS,'unknown panel')
    need(src['repo']==other['repo']=='youhan-lee/vla-fd-libero-openvla' and
         src['revision']==other['revision']=='5820a42d59d105b237b85937310f0ff0ad3dd882' and
         src['seed']==other['seed']==seed and other['base_index']==digest(p.read_bytes()) and
         other['counts']==500 and len(src['rows'])==500,'panel hash or count')
    cases=[]
    for t,e,y,n,final in src['rows']:
        need(y in (0,1) and all(type(k)==int for k in [t,e,y,n,final]) and 1<=n<=520 and final==n+9+y,'invalid clock')
        cases.append(Case(t,e,y,n))
    need({q.key for q in cases}==set(itertools.product(range(10),range(50))),'missing ID')
    return tuple(sorted(cases))
def scheduled(cases,start):
    return [start if start and r.T>=start else None for r in cases]
def calibrate(cases,alpha,width=1):
    # After the q-th success length. No look-ahead to the final test length.
    success=sorted(c.T for c in cases if not c.failure)
    q=math.ceil((len(success)+1)*(1-F(alpha)))
    need(q>0 and width in (1,4),'calibration')
    return None if q>len(success) else (success[q-1]//width+1)*width
def grade(cases,alarms):
    fp=tp=0;credit=F(0);count=sum(r.failure for r in cases);s=len(cases)-count
    need(s and count,'both outcomes required')
    hits=[0]*len(LEADS)
    for q,t in zip(cases,alarms,strict=True):
        if t is None:continue
        need(type(t)==int and 0<t<=q.T,'alarm at nonexistent step')
        if not q.failure:fp+=1;continue
        tp+=1;credit+=F(q.T-t,q.T)
        for j,lead in enumerate(LEADS):hits[j]+=int(q.T-t>=lead)
    tnr=F(s-fp,s);r=F(tp,count)
    return dict(failures=count,successes=s,tp=tp,fp=fp,fn=count-tp,tn=s-fp,specificity=float(tnr),
        bACC=float((r+tnr)/2),wACC=(s-fp+tp)/len(cases),TWA=float((tnr+credit/count)/2),
        credit=float(credit/count),**{'recall'+str(l):n/count for l,n in zip(LEADS,hits,strict=True)})
def options(cases,lead):
    """Non-dominated time-only operating points. Y is a SUM over failures."""
    successes=sorted(c.T for c in cases if not c.failure)
    fail=Counter(c.T for c in cases if c.failure)
    best={0:F(0)}
    # A timer's cost only decreases following a success length. Between
    # adjacent costs an earlier alarm always weakly dominates a later one.
    for t in sorted({1}|{x+1 for x in successes}):
        cost=len(successes)-bisect_left(successes,t)
        if lead is None:v=sum((F(n*max(T-t,0),T) for T,n in fail.items()),F(0))
        else:v=F(sum(n for T,n in fail.items() if T-t>=lead))
        best[cost]=max(best.get(cost,F(0)),v)
    return pareto(best)
def pareto(pairs):
    keep={};top=F(-1)
    for c,v in sorted(pairs.items()):
        if v>top:keep[c]=top=v
    return keep
def add_tables(a,b):
    c={}
    for i,x in a.items():
        for j,y in b.items():
            if i+j not in c or c[i+j]<x+y:c[i+j]=x+y
    return pareto(c)
def hull(points):
    h=[]
    for z in sorted(points.items()):
        while len(h)>1:
            x,y=h[-2];a,b=h[-1];u,v=z
            if (b-y)*(u-a)>(v-b)*(a-x):break
            h.pop()
        h.append(z)
    return h
def upper(points,maxcost):
    h=hull(points);ans=[]
    for i in range(maxcost+1):
        d=max(v for x,v in points.items() if x<=i)
        mix=h[-1][1]
        for (x,y),(u,v) in itertools.pairwise(h):
            if i<=u:
                mix=y+(v-y)*F(i-x,u-x)
                break
        need(d<=mix,'mixture cannot do worse')
        ans.append((d,mix))
    return ans
@lru_cache(maxsize=200)
def envelope(cases,lead):
    p=sum(q.failure for q in cases);n=len(cases)-p
    tables={t:options([c for c in cases if c.task==t],lead) for t in {q.task for q in cases}}
    joint={0:F(0)}
    for opts in tables.values():joint=add_tables(joint,opts)
    shared=options(cases,lead)
    x=upper(shared,n);y=upper(joint,n)
    need(all(a<=b for xx,yy in zip(x,y) for a,b in zip(xx,yy)),'task-aware envelope')
    return [{k:float(v/p) for k,v in zip(('clock','mixture','by_task','by_task_mix'),s+t,strict=True)}
            for s,t in zip(x,y,strict=True)]
def compare(cases,alarms):
    row=grade(cases,alarms)
    for lead in (*LEADS,None):
        tag='credit' if lead is None else 'recall'+str(lead)
        for k,limit in envelope(cases,lead)[row['fp']].items():
            row[tag+'_'+k]=limit
            row[tag+'_minus_'+k]=row[tag]-limit
    return row
def parts(panel,assign,p):
    return {role:tuple(q for q in panel if assign[p][q.key]==role) for role in ('cal','seen','unseen')}
def clocks(block,alpha):
    return {'cal_timer':calibrate(block['cal'],alpha),'cal_timer4':calibrate(block['cal'],alpha,4),
            'always':1,'never':None,'deadline':520,'minus20':500,'minus50':470,'minus100':420,'minus200':320}
def csv_text(rows):
    f=io.StringIO(newline='')
    out=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');out.writeheader();out.writerows(rows)
    return f.getvalue()
def simple(assign):
    cohorts={seed:read_source(seed) for seed in SEEDS}
    allrows=tuple(r for v in cohorts.values() for r in v)
    sample=[(str(seed),cases) for seed,cases in cohorts.items()]+[('pooled',allrows),('extension',allrows[500:])]
    baseline=[]
    for k,v in sample:
        for t in (1,320,420,470,500,520,None):
            baseline.append(dict(panel=k,timer=t,**grade(v,scheduled(v,t))))
    calibrated=[];identity=[]
    for seed,rows in cohorts.items():
        for p in range(3):
            block=parts(rows,assign,p)
            for alpha in ALPHAS:
                timers=clocks(block,alpha)
                for role in ('seen','unseen'):
                    group=block[role]
                    for name,t in timers.items():
                        if seed!=7 and not name.startswith('cal_timer'):continue
                        calibrated.append(dict(dataset_seed=seed,partition=p,role=role,alpha=alpha,name=name,trigger=t,
                            n_cal_success=sum(1-q.failure for q in block['cal']),**grade(group,scheduled(group,t))))
        totals=[dict(task=t,failures=sum(q.failure for q in rows if q.task==t),lengths=len({q.T for q in rows if q.task==t})) for t in range(10)]
        identity.append(dict(seed=seed,signature=digest(csv_text([q._asdict() for q in rows]).encode()),totals=totals))
    pairwise=[]
    for a,b in itertools.combinations(SEEDS,2):
        u,v=cohorts[a],cohorts[b]
        pairwise.append(dict(first=a,second=b,matched_length_and_flag=sum(i==j for i,j in zip(u,v,strict=True)),
                             same_success=sum(not x.failure and x==y for x,y in zip(u,v,strict=True))))
    return {'by_panel.csv':csv_text(baseline),'calibrated.csv':csv_text(calibrated),
            'related.json':json.dumps({'seeds':identity,'matched_ids':pairwise},indent=2)+'\n'}
def write(out,rendered,update=False):
    if update:out.mkdir(parents=True,exist_ok=True)
    for name,content in rendered.items():
        f=out/name
        if update:
            with f.open('x') as fp:fp.write(content)
        need(f.read_text()==content,'wrong '+name)
        print(name,digest(content.encode()))
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--write',action='store_true');p.add_argument('--folder',type=Path,default=HERE/'results')
    p.add_argument('--split',type=Path,default=STUDY/'protocol/splits.csv')
    a=p.parse_args()
    write(a.folder,simple(splitmap(a.split)),a.write)
