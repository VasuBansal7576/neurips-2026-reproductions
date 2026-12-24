"""Scored draw-by-draw comparison as specified in provenance/EXCURSIONS.md."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import math
import numpy as np

from analysis import (ROOT, SEEDS, ANGLES, SHAPES, score, collect, summary,
                      matched, require, compare_json, sha, write_json)


def differences(ln,l64,w64,wn):
    """Every term is positive in the direction of benefit to the learned arm."""
    out={}
    require({r["angle_seed"] for r in (ln,l64,w64,wn)}=={ln["angle_seed"]},"Misaligned draw")
    for name,metric,sign in (("rho_gain","rho",1),("reduction_pp","inside_pct",-1)):
        a,b,c,d = [sign*r[metric] for r in (ln,l64,w64,wn)]
        parts=dict(learned_minus_prefix=a-b,equal_count=b-c,warp_even_minus_full=c-d)
        require(math.isclose(sum(parts.values()),a-d,rel_tol=0,abs_tol=1e-12),"Inconsistent terms")
        out[name]=dict(native=a-d,**parts)
    return out


def score_file(folder,tag,pmf,reference):
    method=tag.split("-")[0]
    file=folder/f"{tag}-fresh.npz"
    rows=[]
    full=[]
    with np.load(file,allow_pickle=False) as archive:
        p=archive["pos"]
        require(np.array_equal(archive["seeds"],ANGLES) and
                p.shape==(len(ANGLES),math.prod(SHAPES[method]),2),"Bad samples")
        for seed,xy in zip(ANGLES,p,strict=True):
            full.append(dict(angle_seed=seed,**score(xy,pmf)))
            select=matched(xy,method)
            require(len(select)==12800,"Wrong control size")
            rows.append(dict(angle_seed=seed,**score(select,pmf)))
    compare_json(reference["rows"],full,tag)
    return dict(rows=rows,summary=summary(rows),zero_hit_draws=sum(r["inside"]==0 for r in rows),
                source_sha256=sha(file.read_bytes()))


def assemble(folder,pmf,report):
    native=report["controls"]["fresh"]
    tags=["warp",*(f"cfm-{s}" for s in SEEDS)]
    subset={t:score_file(folder,t,pmf,native[t]) for t in tags}
    comparisons=[]
    for seed in SEEDS:
        key=f"cfm-{seed}"
        buffers=[d[k]["rows"] for d,k in ((native,key),(subset,key),(subset,"warp"),(native,"warp"))]
        parts=[dict(angle_seed=values[0]["angle_seed"],**differences(*values))
               for values in zip(*buffers,strict=True)]
        diff=[dict(angle_seed=r["angle_seed"],rho_gain=r["rho_gain"]["equal_count"],
                   reduction_pp=r["reduction_pp"]["equal_count"]) for r in parts]
        wins=[(r["rho_gain"]>0,r["reduction_pp"]>0) for r in diff]
        detail={k:{name:collect([r[k][name] for r in parts]) for name in parts[0][k]}
                for k in ("rho_gain","reduction_pp")}
        comparisons.append(dict(seed=seed,higher_rho=sum(x for x,y in wins),lower_inside=sum(y for x,y in wins),
                                both=sum(x and y for x,y in wins),differences=diff,
                                components=parts,descriptive=detail,shared_baseline=True))
    return dict(role="secondary",cycles=64,samples_per_cycle=200,draws_per_fit=16,fresh=subset,
                fresh_comparison=comparisons,
                registration_sha256=sha((ROOT/"provenance/EXCURSIONS.md").read_bytes()))


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,help="Write to a new file. Otherwise verify the archived calculation.")
    a=p.parse_args()
    pmf=np.load(ROOT/"data/target.npy",allow_pickle=False)
    report=json.loads((ROOT/"results.json").read_text())
    data=assemble(ROOT/"results",pmf,report)
    for r in data["fresh_comparison"]:
        print(r["seed"],r["both"],"of 16 both improve at equal counts")
        for k,v in r["descriptive"].items():
            print(k,"mean",json.dumps({name:x["mean"] for name,x in v.items()}))
    if a.out:
        if a.out.exists():raise FileExistsError("Use a new file")
        write_json(a.out,data)
    else:
        compare_json(json.loads((ROOT/"diagnostics/excursions.json").read_text()),data)
        print("PASS all native and 12,800-position fresh draws, all components and checksums")


if __name__=="__main__":
    main()
