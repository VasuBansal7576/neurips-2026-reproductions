"""Secondary checks of Tables 7 and 8, independent of the official evaluator."""
import argparse
from pathlib import Path
import json
import numpy as np

from milano import SEEDS,read_grid,make_target
from warp import TimeWarp
from score import score


def spectral(xy,pmf):
    # The reference normalizes by elapsed intervals N-1 instead of point count N.
    k=np.arange(8)
    h=np.where(k==0,1.,np.sqrt(.5))
    def basis(x):
        return np.cos(np.pi*x[:,None]*k)/h
    grid=basis(np.linspace(0.,1.,len(pmf)))
    f=np.einsum("ik,ij->kj",grid,pmf,optimize=False)
    f=np.einsum("kj,jl->kl",f,grid,optimize=False)
    f/=f[0,0]
    t=np.einsum("ik,il->kl",basis((xy[:,1]+1)/2),basis((xy[:,0]+1)/2),
                optimize=False)/(len(xy)-1)
    if not (np.isfinite(f).all() and np.isfinite(t).all()):
        raise FloatingPointError("Nonfinite spectral basis")
    return float(np.sum((t-f)**2*(1.+k[None,:]**2+k[:,None]**2)**(-1.5)))


def intersection(xy):
    # Length along the polyline clipped to the circle, computed by projections.
    p=xy[:-1]-[.19,.03]
    d=xy[1:]-xy[:-1]
    length=np.linalg.norm(d,axis=1)
    good=length>=1e-12
    length=length[good]
    p=p[good]
    u=d[good]/length[:,None]
    parallel=-(p*u).sum(axis=1)
    perp=p[:,0]*u[:,1]-p[:,1]*u[:,0]
    half=np.sqrt(np.maximum(.1**2-perp**2,0.))
    return float(np.maximum(0.,np.minimum(parallel+half,length)-np.maximum(0.,parallel-half)).sum())


def reference_metrics(xy,pmf):
    z,achieved=score(xy,pmf,return_grid=True)
    dist=np.linalg.norm(xy-[.19,.03],axis=1)
    return {**z,'l1':float(np.abs(achieved-pmf).sum()),'fourier':spectral(xy,pmf),
            'max_depth':max(0.,float(.10-dist.min())), 'dwell_s':z["inside"]*.1,
            'path_inside':intersection(xy)}


def run(grid):
    t=make_target(grid)
    records=[]
    for name,pmf in [('masked',t),('unmasked',make_target(grid,None))]:
        w=TimeWarp(pmf)
        rows=[dict(seed=s,**reference_metrics(w.sample(s),t)) for s in SEEDS]
        summary={k:dict(mean=float(np.mean([a[k] for a in rows])),sd=float(np.std([a[k] for a in rows])))
                 for k in ('rho','inside_pct','l1','fourier','entries','max_depth','dwell_s','path_inside')}
        records.append(dict(planning_input=name,evaluation_input='masked',rows=rows,summary=summary))
    return records


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--out',type=Path,required=True)
    a=p.parse_args()
    grid=read_grid(Path(__file__).resolve().parents[1]/'data/milano_grid_corrected.npy')
    records=run(grid)
    for r in records:
        print(r['planning_input'],{k: [round(v['mean'],6),round(v['sd'],6)] for k,v in r['summary'].items()})
    a.out.write_text(json.dumps(records,indent=2)+'\n')
