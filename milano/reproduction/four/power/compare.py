"""Evaluate the frozen maps under two power equations and three clock conventions."""
from pathlib import Path
from itertools import product
from collections import defaultdict
import argparse,hashlib,json,math,csv,statistics,io
import numpy as np
import bound
from bound import need,HERE
BASE=HERE.parent
SCALES=(8,80,200,800,2000)
SEEDS=(21,42,63)
RULES=('guard100','clip30','retime30')
EQUATIONS=('release','equation6')
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(name):return json.loads((HERE/name).read_bytes())
def paths(root):
    lock=read('plan.lock')
    for leaf,h in lock['inputs'].items():
        need(digest(BASE/leaf)==h,'input '+leaf)
    with np.load(BASE/'routes.npz',allow_pickle=False) as f:
        for source,layout,seed in product(('nov','both'),('one','four','plain'),SEEDS):
            key=source+'_'+layout
            xy=f[key+'_'+str(seed)]
            clock=np.arange(len(xy))*.01
            if key=='nov_one':
                with np.load(root/'results'/('warp-%s.npz'%seed),allow_pickle=False) as old:
                    need(np.max(np.abs(old['pos']-xy))<1.e-9 and np.allclose(clock,old['times'],rtol=0,atol=1.e-10),'one-disc continuity')
            yield key,seed,xy,clock*10
    for seed in SEEDS:
        leaf=f'cfm-{seed}.npz'
        p=root/'results'/leaf
        need(digest(p)==lock['learned'][leaf],'learned '+leaf)
        with np.load(p,allow_pickle=False) as f:
            yield 'learned_one',seed,f['pos'],f['times']*10

def power(speed,formula):
    # Rationalized Equation 6 is stable when speed is high.
    q=(speed/4.03)**2*.5
    if formula=='release':factor=np.sqrt((q-.5)**2+.75)
    elif formula=='equation6':factor=1/np.sqrt(np.hypot(1.,q)+q)
    else:raise ValueError('formula')
    return 79.86*(1+3*(speed/120)**2)+88.63*factor+.5*.6*1.225*.05*.503*speed**3

def score(key,seed,xy,clock,scale):
    dt=np.diff(clock)
    need(len(dt)==len(xy)-1 and np.min(dt)>0 and np.isfinite(xy).all() and np.isfinite(dt).all(),'time axis')
    length=np.hypot(*np.diff(xy,axis=0).T)*scale
    speed=length/dt
    orig=float(np.sum(dt))
    for clock_rule in RULES:
        duration=np.maximum(dt,length/30) if clock_rule=='retime30' else dt
        v=np.clip(length/duration,.01,100 if clock_rule=='guard100' else 30)
        t=float(np.sum(duration))
        for eq in EQUATIONS:
            values=power(v,eq)
            need(np.isfinite(values).all() and values.min()>0,'finite power')
            if clock_rule!='guard100':need(values.max()<=float(bound.values()[eq])+1e-9,'analytic bound')
            energy=float(np.sum(values*duration))
            yield dict(path=key,seed=seed,scale=scale,clock=clock_rule,equation=eq,power=energy/t,energy=energy/1000,
                per_distance=energy/float(np.sum(length)),seconds=t,extension=t/orig,over_pct=100*float(np.mean(speed>30)),
                cutoff_pct=100*float(np.mean(speed>100)),median_speed=float(np.median(speed)),p99_speed=float(np.percentile(speed,99)))
def run(root):
    out=[]
    for k,s,p,t in paths(root):
        for scale in SCALES:out.extend(score(k,s,p,t,scale))
    need(len(out)==630,'matrix')
    return out
def aggregate(out):
    groups=defaultdict(list)
    for r in out:groups[(r['path'],r['scale'],r['clock'],r['equation'])].append(r)
    targets=read('table.json')['controls']
    for (k,scale,c,e),g in groups.items():
        need([i['seed'] for i in g]==list(SEEDS),'seeds')
        row=dict(path=k,scale=scale,clock=c,equation=e)
        for m in list(g[0])[5:]:
            a=[i[m] for i in g]
            row[m]=statistics.fmean(a)
            row[m+'_sd']=statistics.pstdev(a)
        match=targets.get(k,{})
        reference=match['power'][0] if scale==200 and match else (
                match['scale'][SCALES.index(scale)] if 'scale' in match else None)
        row.update(paper_power=reference,absolute_error=None if reference is None else abs(row['power']-reference))
        yield row

def comparable(a,b,key='data'):
    if isinstance(a,dict):
        need(a.keys()==b.keys(),'keys '+key)
        for k,v in a.items():comparable(v,b[k],k)
    elif isinstance(a,list):
        need(len(a)==len(b),'size '+key)
        for x,y in zip(a,b):comparable(x,y,key)
    elif isinstance(a,float):need(isinstance(b,(int,float)) and math.isclose(a,b,rel_tol=3e-11,abs_tol=1.e-10),'numerical '+key)
    else:need(a==b,'identity '+key)
def csvdata(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    for r in rows:w.writerow({k:format(v,'.8f') if type(v)==float else v for k,v in r.items()})
    return f.getvalue()
def verify(root,create=False,raw=False):
    need(bound.certify()==read('bounds.json'),'power certificate')
    rows=run(root)
    if create:
        with (HERE/'per-seed.json').open('x') as h:json.dump(rows,h,sort_keys=False,allow_nan=False,indent=1);h.write('\n')
    saved=read('per-seed.json')
    comparable(rows,saved)
    mean=list(aggregate(saved))
    need(len(mean)==210,'aggregate')
    if create:
        with (HERE/'comparison.csv').open('x') as h:h.write(csvdata(mean))
    with (HERE/'comparison.csv').open() as f:
        for a,b in zip(mean,csv.DictReader(f),strict=True):
            need(set(a)==set(b),'header')
            for k,v in a.items():
                if isinstance(v,float):need(abs(v-float(b[k]))<5.1e-9,'csv '+k)
                else:need(('' if v is None else str(v))==b[k],'category '+k)
    if not raw:
        from crosscheck import confirm
        confirm(saved,read('author-summary.json'))
    return mean
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=BASE.parent)
    ap.add_argument('--create',action='store_true')
    args=ap.parse_args()
    mean=verify(args.root,args.create,args.create)
    print('PASS 21 paths × 5 scales × 3 conventions × 2 equations. Mean watts at 200 m scale.')
    for label in sorted(read('table.json')['controls'].keys()|{'nov_one','both_plain','both_four','both_one'}):
        vals=[r for r in mean if r['scale']==200 and r['path']==label]
        print(label,*(f"{v['power']:.3f}" for v in vals),'over',round(vals[0]['over_pct'],3),'ext',round(vals[-1]['extension'],4))
