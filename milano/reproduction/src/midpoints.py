"""Post-hoc query of the saved fields at unsampled latent midpoints.

See provenance/MIDPOINT-PLAN.md. Never add these points to the primary data.
"""
from __future__ import annotations

import os
for k in ("OMP_NUM_THREADS","VECLIB_MAXIMUM_THREADS","OPENBLAS_NUM_THREADS","BLIS_NUM_THREADS","MKL_NUM_THREADS"):
    os.environ[k]="1"

import argparse
import json
from pathlib import Path
import numpy as np
from analysis import ROOT, SEEDS, require, sha, read_primary, write_json
from score import in_disc
from milano import latent


def flagged(xy):
    """Euclidean projection on each segment within a cycle."""
    cycles=xy.reshape(127,200,2)
    a,b=cycles[:,:-1],cycles[:,1:]
    v=b-a
    n2=(v*v).sum(axis=-1)
    proj=(([.19,.03]-a)*v).sum(axis=-1)
    t=np.divide(proj,n2,out=np.zeros_like(proj),where=n2>0)
    mid=a+t[...,None]*v
    closest=np.hypot(mid[...,0]-.19,mid[...,1]-.03)
    outside=~in_disc(xy).reshape(127,200)
    hit=outside[:,:-1]&outside[:,1:]&(t>0)&(t<1)&(closest<.1)
    require(not hit[:,99].any() and np.array_equal(hit[:,:99],hit[:,100:][:,::-1]),"Unequal mirror flags")
    return np.nonzero(hit[:,:99])


def calculate():
    from experiment import settings
    from learn import Fit
    print("Local checkpoint diagnostic",settings("cpu"))
    pmf=np.load(ROOT/"data/target.npy",allow_pickle=False)
    src=latent(42)
    angles=np.random.default_rng(42).uniform(0,2*np.pi,128)[1:]
    geometry=json.loads((ROOT/"diagnostics/sensitivity.json").read_text())["geometry"]["cfm"]
    results=[]
    for i,s in enumerate(SEEDS):
        xy=read_primary(ROOT/"results","cfm",s)
        cycles,offsets=flagged(xy)
        require(len(cycles)*2==geometry[i]["within_cycle"]["hidden_crossings"] and geometry[i]["seed"]==s,"Selection mismatch")
        start=cycles*200+offsets
        phase=(offsets+1)/100.
        radii=np.sqrt(.05**2+(1-.05**2)*phase)
        mid=radii[:,None]*np.stack((np.cos(angles[cycles]),np.sin(angles[cycles])),axis=-1)
        queries=np.stack((src[start],mid,src[start+1]),axis=1)
        payload=(ROOT/f"results/weights-{s}.npz").read_bytes()
        expected=json.loads((ROOT/f"results/run-{s}.json").read_text())["artifact_sha256"]
        require(sha(payload)==expected[f"weights-{s}.npz"],"Weight digest")
        fit=Fit(pmf,s,"cpu")
        fit.restore(payload,resume=False)
        new=fit.predict(queries.reshape(-1,2)).reshape(len(start),3,2)
        endpoints=xy[np.stack((start,start+1),axis=-1)]
        maxerr=float(np.max(np.abs(new[:,[0,2]]-endpoints)))
        require(maxerr<=1.e-4,"Model does not reproduce surrounding positions")
        inside=in_disc(new[:,1])
        dist=np.hypot(new[:,1,0]-.19,new[:,1,1]-.03)
        rows=[]
        for j,index in enumerate(start):
            rows.append(dict(cycle_index=int(cycles[j]),first_sample=int(index),second_sample=int(index+1),
                             phase=float(phase[j]),mapped_midpoint=new[j,1].tolist(),
                             distance=float(dist[j]),inside=bool(inside[j])))
        record=dict(seed=s,weight_sha256=sha(payload),unique_intervals=len(rows),hits=int(inside.sum()),
                    min_absolute_boundary_gap=float(np.min(np.abs(dist-.1))),endpoint_max_error=maxerr,rows=rows)
        results.append(record)
        print("fit",s,"distinct selected intervals",len(rows),"midpoints inside",record["hits"],
              "closest absolute boundary gap",record["min_absolute_boundary_gap"],"endpoint max error",maxerr)
    return dict(role="post-hoc, geometry-conditioned queries only",series=results,
                plan_sha256=sha((ROOT/"provenance/MIDPOINT-PLAN.md").read_bytes()))


def check(expected,found):
    require(found["plan_sha256"]==expected["plan_sha256"],"Plan digest")
    for a,b in zip(expected["series"],found["series"],strict=True):
        for key in ("seed","weight_sha256","unique_intervals","hits"):require(a[key]==b[key],key)
        for x,y in zip(a["rows"],b["rows"],strict=True):
            for key in ("cycle_index","first_sample","second_sample","phase","inside"):require(x[key]==y[key],key)
            np.testing.assert_allclose(x["mapped_midpoint"],y["mapped_midpoint"],rtol=0,atol=1.e-4)
            require(abs(x["distance"]-y["distance"])<=1.5e-4,"Distance mismatch")
    print("PASS exact selection, classifications and independent checkpoint queries within 1e−4")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,help="Write an additional record to a new path. Default validates the archive.")
    a=p.parse_args()
    if a.out and a.out.exists():raise FileExistsError("Use a new file")
    result=calculate()
    if a.out:write_json(a.out,result)
    else:check(json.loads((ROOT/"diagnostics/midpoints.json").read_text()),result)
