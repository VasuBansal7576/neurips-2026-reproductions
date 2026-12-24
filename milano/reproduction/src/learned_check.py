"""Secondary learned-arm checks. The primary decision is frozen separately."""
from __future__ import annotations
import argparse
import json
from pathlib import Path

import numpy as np

from analysis import ROOT, SEEDS, read_primary, collect, require, write_json
from appendix_check import reference_metrics

REFERENCE={
    "l1":[.438,.002],
    "fourier":[.0037,.00009],
    "max_depth":[.008,.010],
    "entries":[2.67,2.5],
    "dwell_s":[.27,.25],
    "path_inside":[3.87,.3],
}


def auxiliary(folder,target):
    rows=[]
    for seed in SEEDS:
        p=read_primary(folder,"cfm",seed)
        row=reference_metrics(p,target)
        rows.append(dict(seed=seed,**row))
    return dict(method="OT-CFM +NFZ",target="single disc",rows=rows,
                paper_mean_population_sd=REFERENCE,
                measured={k:collect([r[k] for r in rows]) for k in REFERENCE})


def comparison(pdf,folder):
    from scipy.spatial import cKDTree
    from panel import region, residual, measure
    d=residual(pdf,(2,1))
    indices={}
    for seed in SEEDS:
        primary=read_primary(folder,"cfm",seed)
        with np.load(folder/f"cfm-{seed}-fresh.npz",allow_pickle=False) as z:
            require(int(z["seeds"][0])==1001,"Control label")
            alternate=z["pos"][0]
        for draw,p in ((42,primary),(1001,alternate)):
            require(p.shape==(25400,2) and np.isfinite(p).all(),"Path shape")
            xy=p[::3]
            points=(xy[region(xy[:,0],xy[:,1])]*[1,-1]+1)*336
            indices[(f"draw {draw}",seed)]=(points,cKDTree(points))
    report=measure(d,indices)
    report.update(panel_row=3,panel_column=2,method="OT-CFM +NFZ",label=21)
    return report


def report(path=None):
    folder=ROOT/"results"
    target=np.load(ROOT/"data/target.npy",allow_pickle=False)
    out={"appendix":auxiliary(folder,target)}
    for k,v in out["appendix"]["measured"].items():
        print(k,"reported",REFERENCE[k],"measured",v["mean"],v["sd"])
    if path:
        a=comparison(path,folder)
        out["overlap"]=a
        for row in a["rows"]:
            if row["threshold"]==32 and row["tolerance_px"]==3:
                print(json.dumps(row,sort_keys=True))
    return out

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--pdf",type=Path,help="Optional pinned v1 PDF for the image diagnostic")
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.out.exists():raise FileExistsError("Use a new output file")
    write_json(a.out,report(a.pdf))
