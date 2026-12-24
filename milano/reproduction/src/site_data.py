"""Package exact numeric arrays for file:// use in a static Space.

The optional one-screen lesson needs only the analytical baseline. The main
comparison always requires an independently graded, complete experiment.
"""
from __future__ import annotations

import argparse
import base64
import json
from pathlib import Path
import numpy as np

from analysis import ROOT, SEEDS, read_primary, sha
from score import score


def blob(array):
    a=np.ascontiguousarray(array,dtype="<f8")
    data=a.tobytes()
    return dict(data=base64.b64encode(data).decode("ascii"), sha256=sha(data), count=a.size)


def save(file,data):
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text("globalThis.Evidence="+json.dumps(data,separators=(",",":"),allow_nan=False)+";\n")


def inputs():
    masked = np.load(ROOT/"data/target.npy",allow_pickle=False)
    full = np.load(ROOT/"data/unmasked.npy",allow_pickle=False)
    return masked,full


def lesson(file,local=False):
    fields=inputs()
    data={"targets":[blob(x) for x in fields],"samples":[],"scores":[], "seed":21}
    for i,pmf in enumerate(fields):
        if local:
            from warp import TimeWarp
            p=TimeWarp(pmf).sample(21)
        elif i==0:
            p=read_primary(ROOT/"results","warp",21)
        else:
            with np.load(ROOT/"diagnostics/warp-unmasked-21.npz",allow_pickle=False) as z:
                p=z["pos"]
        data["samples"].append(blob(p))
        data["scores"].append([score(p,t) for t in fields])
    save(file,data)


def study(file):
    primary=json.loads((ROOT/"results.json").read_text())
    sensitivity=json.loads((ROOT/"diagnostics/sensitivity.json").read_text())
    extra=json.loads((ROOT/"diagnostics/excursions.json").read_text())
    if (extra["role"]!="secondary" or extra["cycles"]!=64 or extra["samples_per_cycle"]!=200
            or set(extra["fresh"])!={"cfm-21","cfm-42","cfm-63","warp"}):
        raise ValueError("Invalid excursion control")
    probes=json.loads((ROOT/"diagnostics/midpoints.json").read_text())
    if probes["plan_sha256"]!=sha((ROOT/"provenance/MIDPOINT-PLAN.md").read_bytes()):
        raise ValueError("Unexpected probe definition")
    data={"targets":[blob(x) for x in inputs()],"samples":{},"report":primary,"probes":probes["series"],
          "sensitivity":sensitivity,"excursions":extra}
    for s in SEEDS:
        points={m:read_primary(ROOT/"results",m,s) for m in ("cfm","warp")}
        with np.load(ROOT/f"diagnostics/warp-unmasked-{s}.npz",allow_pickle=False) as z:
            points["unmasked"]=z["pos"]
        data["samples"][str(s)]={key:blob(x) for key,x in points.items()}
    save(file,data)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("kind",choices=("study","lesson"))
    p.add_argument("file",type=Path)
    p.add_argument("--analytic-only",action="store_true",help="Preview the analytical lesson before the GPU export")
    args=p.parse_args()
    if args.kind=="lesson":
        lesson(args.file,args.analytic_only)
    elif args.analytic_only:
        p.error("The study needs all original primary data")
    else:
        study(args.file)
