#!/usr/bin/env python3
"""Read and re-score the original Milano research traces using NumPy alone.

Examples:
  python verify.py
  python verify.py --id primary-cfm-21 --export points.csv
  python verify.py --id fresh-warp-1003 --export points.csv
  python verify.py --id diagnostic-warp-21 --score-full-field
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import math
import os
from pathlib import Path

for variable in ("OPENBLAS_NUM_THREADS","OMP_NUM_THREADS","MKL_NUM_THREADS","VECLIB_MAXIMUM_THREADS"):
    os.environ[variable]="1"

import numpy as np
from score import score, in_disc, reconstruct

ROOT=Path(__file__).resolve().parent
SEEDS=(21,42,63)
FRESH=tuple(range(1001,1017))
RAW_FILE_SHA="e64a0de34ab0a1bb872564dbd3487904e65701464a5dcf2dfe204e1547fa1a71"
FULL_FIELD_HASH="ecb0d6dcee20ccda525445b210f156b8cfe2c0426f93f9d0cf018a5545315762"
TARGET_HASH="7c27abfec997102ff48514f618d5fa0e289deb1ac6880d17cc6a2e1c9faef7dc"


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def digest(x):
    return hashlib.sha256(np.ascontiguousarray(x,dtype="<f8").tobytes()).hexdigest()


def layout():
    """Stable public keys, explicit separation between fit and evaluation RNG."""
    for s in SEEDS:
        yield f"primary-cfm-{s}", "primary", "OT-CFM +NFZ", s, 42, True, f"runs/cfm-{s}.npz", None
        yield f"primary-warp-{s}", "primary", "time-warp", None, s, True, f"runs/warp-{s}.npz", None
    for s in SEEDS:
        yield f"diagnostic-warp-{s}", "diagnostic", "time-warp", None, s, False, f"runs/warp-unmasked-{s}.npz", None
    for j,a in enumerate(FRESH):
        yield f"fresh-warp-{a}", "angle_control", "time-warp", None, a, True, "runs/warp-fresh.npz", j
    for s in SEEDS:
        for j,a in enumerate(FRESH):
            yield f"fresh-cfm-{s}-{a}", "angle_control", "OT-CFM +NFZ", s, a, True, f"runs/cfm-{s}-fresh.npz", j


def target(root):
    raw_file=root/"fields/milano_grid_corrected.npy"
    require(hashlib.sha256(raw_file.read_bytes()).hexdigest()==RAW_FILE_SHA,"Wrong released activity file")
    p=np.load(root/"fields/target.npy",allow_pickle=False)
    raw=np.load(root/"fields/milano_grid_corrected.npy",allow_pickle=False)
    u=np.load(root/"fields/unmasked.npy",allow_pickle=False)
    require(raw.shape==p.shape==u.shape==(100,100) and all(a.dtype==np.float64 for a in (raw,p,u)),
            "Expected three 100 by 100 float64 grids")
    require(digest(u)==FULL_FIELD_HASH,"Incorrect unmasked field")
    require(digest(p)==TARGET_HASH and p.shape==(100,100),"Wrong benchmark PMF")
    np.testing.assert_allclose(reconstruct(raw),p,rtol=0,atol=1.e-17)
    require((p==0).sum()==73 and np.isclose(u.sum(),1.,atol=1.e-14,rtol=0),"Incorrect mask")
    require((u>0).all(),"Unmasked field contains zero cells")
    masked=u.copy()
    masked[p==0]=0.
    np.testing.assert_allclose(masked/masked.sum(),p,rtol=0,atol=1.e-17)
    return p,u


def records(root, only=None):
    pmf, _=target(root)
    previous=None
    position=None
    for uid,role,method,fit,angle,mask,path,j in layout():
        if only is not None and uid!=only: continue
        learned=method.startswith("OT-CFM")
        n=25400 if learned else 25600
        cycles,period=(127,200) if learned else (64,400)
        if path!=previous:
            with np.load(root/path,allow_pickle=False) as archive:
                expected_keys={"pos","times","domain","method","seed"} if j is None else {"pos","seeds"}
                require(set(archive.files)==expected_keys and len(archive.files)==len(expected_keys),"Unexpected arrays")
                position=archive["pos"]
                require(position.shape==((n,2) if j is None else (len(FRESH),n,2)),"Malformed angle batch")
                if j is None:
                    require(int(archive["seed"])==(fit or angle),"Incorrect file seed")
                    expected="cfm" if learned else ("warp" if mask else "warp-unmasked")
                    require(str(archive["method"])==expected,"Incorrect file method")
                    require(np.array_equal(archive["domain"],[-1.,1.,-1.,1.]),"Incorrect domain")
                    np.testing.assert_allclose(archive["times"],np.arange(n)*.01,atol=1.e-12,rtol=0)
                else:
                    require(np.array_equal(archive["seeds"],FRESH),"Incorrect angle order")
            previous=path
        xy=position if j is None else position[j]
        require(xy.shape==(n,2) and xy.dtype==np.float64,"Malformed point array")
        result=score(xy,pmf)
        yield dict(id=uid,role=role,method=method,fit_seed=fit,angle_seed=angle,plan_mask=int(mask),
                   score_mask=1,cycles=cycles,points_per_cycle=period,**result,path=path,draw_index=j,
                   pos_sha256_le=digest(xy),target_sha256_le=digest(pmf)), xy


def export(path, points, period):
    flags=in_disc(points)
    with path.open("x",newline="",encoding="utf-8") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow(["sample_index","cycle_index","within_cycle","x","y","inside_disc","in_square"])
        for i,(x,y) in enumerate(points):
            w.writerow([i,i//period,i%period,float(x),float(y),int(flags[i]),int(abs(x)<=1 and abs(y)<=1)])


def verify(root, only=None, output=None, score_full=False):
    with (root/"measurements.csv").open(newline="",encoding="utf-8") as f:
        reader=csv.DictReader(f)
        columns=reader.fieldnames or []
        require(bool(columns) and len(columns)==len(set(columns)),"Invalid measurement columns")
        rows=list(reader)
    index={r["id"]:r for r in rows}
    keys=[r[0] for r in layout()]
    require(len(rows)==len(index)==73 and set(index)==set(keys),"Expected exactly 73 distinct traces")
    require(only is None or only in index,"Unknown ID. See measurements.csv")
    require(only is not None or not (output or score_full),"Select one ID for export or the alternate scoring field")
    _,full=target(root)
    results=[]
    for r,xy in records(root,only):
        expected=index[r["id"]]
        require(set(r)==set(expected),"Unexpected columns")
        for key,value in r.items():
            if isinstance(value,float):
                ok=math.isclose(value,float(expected[key]),rel_tol=0,abs_tol=1.e-11)
            else:
                ok=expected[key]==("" if value is None else str(value))
            require(ok,f"Disagreement at {r['id']}, {key}")
        results.append(r)
        if only is not None or r["role"]=="primary":
            print(f"{r['id']:<24} {r['rho']:.9f}  {r['inside']:4}/{r['n']} = {r['inside_pct']:.7f}%  "
                  f"excluded from histogram {r['outside_square']}")
        if score_full:
            v=score(xy,full)
            print("Diagnostic only. Unmasked scoring field",v)
        if output: export(output,xy,r["points_per_cycle"])
    if only is None:
        for method in ("OT-CFM +NFZ","time-warp"):
            native=[r for r in results if r["role"]=="primary" and r["method"]==method]
            require(len(native)==3,"Incomplete training comparison")
            for key in ("rho","inside_pct"):
                x=[r[key] for r in native]
                print(method,key,float(np.mean(x)),"±",float(np.std(x,ddof=0)))
    print("PASS",len(results),"independently measured trajectory records")
    return results


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--id",help="Single trace ID from measurements.csv")
    p.add_argument("--export",type=Path,help="New CSV file for one selected trace")
    p.add_argument("--score-full-field",action="store_true",help="Also score against the unmasked target")
    a=p.parse_args()
    verify(ROOT,a.id,a.export,a.score_full_field)
