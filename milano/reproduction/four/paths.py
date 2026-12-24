"""One baseline, two geometries. The fits and scoring in the main study are untouched."""
from pathlib import Path
import numpy as np
import hashlib,sys,json,math,argparse
HERE=Path(__file__).resolve().parent
SEEDS=(21,42,63)
DISCS={'one':((.19,.03,.1),),'four':((.5,0,.2),(-.5,0,.2),(0,.5,.2),(0,-.5,.2))}
def need(q,w):
    if not q:raise ValueError(w)
def sha(b):return hashlib.sha256(b).hexdigest()
def check(f,source=None):
    f=Path(f)
    h=json.loads((HERE/'question.lock').read_bytes())['sha256'][source or f.name]
    need(sha(f.read_bytes())==h,'changed file '+f.name)
def checked_root(root):
    check(HERE/'QUESTION.md')
    for p in ['src/warp.py','src/score.py','data/milano_grid_corrected.npy','data/monthly-sums.npz']:check(root/p)
    sys.path.insert(0,str(root/'src'))
def normalized(grid,geom):
    from scipy.ndimage import gaussian_filter
    a=gaussian_filter(grid,1.5).clip(min=1.e-12)
    nodes=np.linspace(-1.,1.,100)
    for x,y,r in geom:
        a[(nodes[None,:]-x)**2+(nodes[:,None]-y)**2<r**2]=0
    return a/a.sum()
def clipped(path,geom):
    # Integrate the in-circle length of each linear segment using the quadratic roots.
    a=path[:-1]
    v=np.diff(path,axis=0)
    d2=(v*v).sum(1)
    ok=d2>1.e-24
    tot=0.
    for x,y,r in geom:
        offset=a[ok]-np.array([x,y])
        b=(offset*v[ok]).sum(1)
        c=(offset*offset).sum(1)-r*r
        delta=(b*b-d2[ok]*c).clip(min=0)**.5
        left=np.clip((-b-delta)/d2[ok],0,1)
        right=np.clip((-b+delta)/d2[ok],0,1)
        tot+=float(((right-left)*np.sqrt(d2[ok])).sum())
    return tot
def evaluate(path,pmf,geom):
    from score import occupancy,smooth,pearson
    hist=occupancy(path,100)
    need(int(hist.sum())==25600 and path.shape==(25600,2),'path positions')
    occ=smooth(hist)
    occ/=occ.sum()
    depth=np.maximum.reduce([r-np.linalg.norm(path-[x,y],axis=1) for x,y,r in geom])
    h=depth>=0
    inc=int(h[0])+int((h[1:]&~h[:-1]).sum())
    return dict(rho=pearson(occ,pmf),hits=int(h.sum()),inside_pct=100*float(h.mean()),
                entries=inc,dwell_s=float(h.sum())/10,depth=max(0.,float(depth.max())),length=clipped(path,geom))
def generate(root):
    checked_root(root)
    from warp import TimeWarp
    grid=np.load(root/'data/milano_grid_corrected.npy',allow_pickle=False)
    with np.load(root/'data/monthly-sums.npz',allow_pickle=False) as f:
        full=(f['nov']+f['dec']).sum(0).reshape(100,100)/(61*144)
    arrays={}
    for dates,g in [('nov',grid),('both',full)]:
        for name,layout in dict(plain=(),**DISCS).items():
            key=dates+'_'+name
            pmf=normalized(g,layout)
            arrays[key]=pmf
            tw=TimeWarp(pmf)
            for seed in SEEDS:
                arrays[key+'_'+str(seed)]=tw.sample(seed,cycles=64,per_leg=200)
    return arrays
def score_all(arrays):
    out=[]
    for dates in ('nov','both'):
        for name,layout in DISCS.items():
            for treatment in ('masked','plain'):
                for evaluation in ('masked','plain'):
                    target=arrays[dates+'_'+(name if evaluation=='masked' else 'plain')]
                    for seed in SEEDS:
                        key='_'.join((dates,name if treatment=='masked' else 'plain',str(seed)))
                        out.append(dict(geometry=name,calendar=dates,plan=treatment,score=evaluation,
                                        seed=seed,path=key,**evaluate(arrays[key],target,layout)))
    return out
def same(obj,original):
    if isinstance(obj,dict):
        need(set(obj)==set(original),'keys')
        for k,v in obj.items():same(v,original[k])
    elif isinstance(obj,list):
        need(len(obj)==len(original),'count')
        for v,w in zip(obj,original):same(v,w)
    elif type(obj) is float:need(math.isclose(obj,original,rel_tol=1.e-10,abs_tol=1.e-10),'summary mismatch')
    else:need(obj==original,'identity')
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=HERE.parent)
    parser.add_argument('--write',action='store_true',help='Use only in a fresh copy before initial packaging.')
    q=parser.parse_args()
    curves=generate(q.root.resolve())
    data=score_all(curves)
    if q.write:
        with (HERE/'routes.npz').open('xb') as fp:np.savez_compressed(fp,**curves)
        with (HERE/'observations.json').open('x') as fp:json.dump(data,fp,indent=2,sort_keys=True,allow_nan=False);fp.write('\n')
    with np.load(HERE/'routes.npz',allow_pickle=False) as chunk:
        need(set(chunk)==set(curves),'fields')
        for k,v in curves.items():np.testing.assert_allclose(v,chunk[k],rtol=0,atol=1.e-9)
    same(data,json.loads((HERE/'observations.json').read_bytes()))
    print('PASS 18 unique routes and 48 paired evaluations.')
    for geo in DISCS:
        for treatment in ['masked','plain']:
            rows=[v for v in data if v['geometry']==geo and v['plan']==treatment and v['score']=='masked' and v['calendar']=='nov']
            print(geo,treatment,' '.join(k+' '+format(np.mean(v),'.6g')+' +/- '+format(np.std(v),'.6g')
                    for k in ['rho','inside_pct','entries','dwell_s','depth','length'] for v in ([x[k] for x in rows],)))
