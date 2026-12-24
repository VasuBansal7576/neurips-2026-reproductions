"""Post-hoc zero-spread diagnostic for shared4 SAFE-LSTM in partition 1.

Only reads a locally graded return. Recalibrate on estimated nonzero-spread
positions without changing the action clock, training or the primary result.
"""
from __future__ import annotations

import argparse
import csv
from fractions import Fraction
from math import isclose, isfinite
from pathlib import Path
from statistics import mean,stdev

from hns.calibration import fit_band
from hns.evidence import check_fit, check_prediction, version
from hns.metrics import ALPHAS, METRICS, SPLITS, score, to_event
from hns.persist import digest, read_json, records, save_json
from hns.report import calibration_groups
from hns.spec import LOCK, lock, partition

PLAN_SHA256="34921d7d1ab30267f0ddf7946fa0ae2193c542db6eaaf7a39dbc770533407c2a"
EPSILON=1e-8
ARM="shared4"
SEED=1
METHOD="safe_lstm"


class UndefinedMask(ValueError):
    """All originally calibrated positions would be masked."""


def require(ok,name):
    if not ok:
        raise ValueError("zero-spread audit failed for "+name)


def close(left,right,context):
    require(isclose(float(left),float(right),rel_tol=1e-12,abs_tol=1e-12),context)


def reference(a,b,alpha,keep):
    """Order-statistic oracle over original time indices and repeated endpoints."""
    q={"0.15":17,"0.20":16,"0.25":15}[alpha]
    def at(row,j):
        return row[min(j,len(row)-1)]
    centers={j:float(sum(Fraction(at(s,j)) for s in a))/len(a) for j in keep}
    residual=[max(abs(at(s,j)-centers[j]) for j in keep) for s in a]
    rank=min(len(a),((len(a)+1)*q+19)//20)
    limit=sorted(residual)[rank-1]
    retained=[s for s,d in zip(a,residual) if d<=limit]
    spreads={j:max(abs(at(s,j)-centers[j]) for s in retained) for j in keep}
    scale={j:u+EPSILON for j,u in spreads.items()}
    deviations=sorted(max((at(s,j)-centers[j])/scale[j] for j in keep) for s in b)
    lo,rem=divmod((len(b)-1)*q,20)
    hi=min(lo+1,len(b)-1)
    h=float(((20-rem)*Fraction(deviations[lo])+rem*Fraction(deviations[hi]))/20)
    cut={j:centers[j]+scale[j]*h for j in keep}
    return cut,h,len(retained),[j for j in keep if spreads[j]==0]


def calibrate(a,b,alpha,masked=()):
    require(a and b and all(len(s)>0 for s in a+b),"calibration support")
    H=max(map(len,a+b))
    excluded=set(masked)
    require(excluded<=set(range(H)),"valid mask indices")
    keep=[j for j in range(H) if j not in excluded]
    if not keep:
        raise UndefinedMask("undefined diagnostic because every column was masked")
    def restrict(group):
        return [[x[min(j,len(x)-1)] for j in keep] for x in group]
    small_a=restrict(a)
    band=fit_band(small_a,restrict(b),len(keep),alpha,quantile="safe",epsilon=EPSILON)
    retained=[x for x,d in zip(small_a,band["max_abs"]) if d<=band["cutoff"]]
    # Use the actual spread before epsilon. Equality of sigma to epsilon can
    # also arise when a positive residual was too small for FP64 addition.
    zeros=[j for k,j in enumerate(keep) if all(x[k]==band["mean"][k] for x in retained)]
    expanded=[None]*H
    for j,v in zip(keep,band["thresholds"],strict=True):
        expanded[j]=v
    alt,h,n,oracle_zero=reference(a,b,alpha,keep)
    close(h,band["h"],"independent B quantile")
    require(n==len(retained)==band["retained_A"] and zeros==oracle_zero,"profile support")
    for j in keep:
        # Exact agreement matters here. A near-equality test alone can conceal
        # a disagreement about a threshold tie.
        require(isfinite(expanded[j]) and alt[j]==expanded[j],"independent threshold")
    return dict(thresholds=expanded, h=h, retained=n, zero=zeros)


def crossing(values,band):
    # Native positions are one-based. Carry the final mask beyond calibration.
    for j,v in enumerate(values):
        bound=band[min(j,len(band)-1)]
        if bound is not None and v>=bound:
            return j+1,v==bound
    return None,False


def assess(rows,band):
    events=[]
    hit=[]
    tied=0
    for r in rows:
        k,tie=crossing(r["scores"],band)
        tied+=int(tie)
        events.append(to_event(r["success"],r["T"],k,r["width"],"step"))
        hit.append(k)
    return dict(events=events, native=hit, tied=tied, metrics=score(events))


def compare_events(original,masked):
    out=dict.fromkeys(("gained_TP","lost_TP","gained_FP","lost_FP","earlier_both","later_both"),0)
    for a,b in zip(original,masked,strict=True):
        require(a.success==b.success and a.length==b.length,"paired event labels and clocks")
        x,y=a.first_alarm,b.first_alarm
        if x==y:
            continue
        if x is None:
            out["gained_"+b.cell]+=1
        elif y is None:
            out["lost_"+a.cell]+=1
        else:
            out["earlier_both" if y<x else "later_both"]+=1
    out["endpoint_changed"]=sum(out.values())
    out["decision_changed"]=out["endpoint_changed"]-out["earlier_both"]-out["later_both"]
    return out


def replacement(gaps,b,m):
    """A deterministic range if only one of three partition scores is uncertain."""
    require(len(gaps)==3 and 0<=b<=1 and 0<=m<=1 and all(-1<=v<=1 for v in gaps),"one-partition bound")
    new=list(gaps)
    new[SEED]+=b-m
    g=mean(gaps)
    return dict(gap=g,masked_gap=mean(new),sd=stdev(gaps),masked_sd=stdev(new),
                old_baseline=b,masked_baseline=m,minimum=g+(b-1)/3,maximum=g+b/3)


def rows_of(path):
    with path.open(newline="",encoding="utf-8") as f:
        return list(csv.DictReader(f))


def reconstruct(root):
    report=root/"reports"/ARM/"main"
    receipt=read_json(report/"audit.json")
    require(receipt["verified"] and receipt["arm"]==ARM and receipt["replay"]=="main" and
            receipt["status"]=="INDEPENDENT THIRD-PARTY COHORT" and
            receipt["manifest_sha256"]==digest(report/"digests.json"),"complete independent report")
    manifest=read_json(report/"digests.json")
    names={"alarms.csv","panels.csv","bands.jsonl.gz","inputs.json","summary.json","calibration.json"}
    require(set(manifest)==names and all(digest(report/file)==manifest[file] for file in names),"report members")
    source=read_json(report/"inputs.json")
    require(source["protocol_sha256"]==LOCK and source["code_sha256"]==version() and
            source["cohort_sha256"]==lock()["cohort"]["sha256"],"study scope")
    relative=Path(ARM)/f"p{SEED}"/METHOD
    folder=root/relative
    for filename in ("fit.json","epochs.jsonl.gz","predict.json","scores.jsonl.gz"):
        require(digest(folder/filename)==source["inventory"][(relative/filename).as_posix()],"private source identity")
    fit,cfg=check_fit(folder,SEED,ARM,METHOD,verify_draws=False)
    assignments=partition(SEED)
    evaluated=check_prediction(folder,fit,cfg,assignments)
    require(not fit["identity"]["synthetic"] and cfg.width==4 and cfg.stream=="hns","target fit")
    def matches(r):
        return int(r["partition"])==SEED and r["method"]==METHOD
    original_bands={(r["role"],r["alpha"]):r for r in records(report/"bands.jsonl.gz") if matches(r)}
    panels={(r["role"],r["alpha"]):r for r in rows_of(report/"panels.csv") if matches(r)}
    alarms={(r["role"],r["alpha"],int(r["task"]),int(r["episode"])):r
            for r in rows_of(report/"alarms.csv") if matches(r)}
    ids={r["role"]:r for r in read_json(report/"calibration.json") if r["partition"]==SEED}
    require(len(panels)==len(original_bands)==6 and len(alarms)==765,"affected cells")
    comparisons=[]
    for role in SPLITS:
        group_a,group_b=calibration_groups(evaluated,role,assignments)
        for label,group in (("A",group_a),("B",group_b)):
            require([[r["task"],r["episode"]] for r in group]==ids[role][label],"calibration IDs")
        a,b=([r["scores"] for r in group] for group in (group_a,group_b))
        test=[r for r in evaluated if r["role"]==role]
        for alpha in ALPHAS:
            idx=role,alpha
            original=calibrate(a,b,alpha)
            logged=original_bands[idx]
            require(logged["thresholds"]==original["thresholds"] and logged["h"]==original["h"] and
                    logged["retained_A"]==original["retained"] and
                    logged["zero_spread_positions"]==len(original["zero"]),"original band")
            ordinary=assess(test,original["thresholds"])
            for k,v in ordinary["metrics"].items():
                close(v,panels[idx][k],"original metric "+k)
            for r,o,k in zip(test,ordinary["events"],ordinary["native"],strict=True):
                historical=alarms[idx+(r["task"],r["episode"])]
                require((historical["first_alarm"] or None)==(str(o.first_alarm) if k else None) and
                        (historical["native_window"] or None)==(str(k) if k else None) and
                        historical["cell"]==o.cell,"ordinary decision")
            removed=set(original["zero"])
            H=len(original["thresholds"])
            affected=sum(k is not None and min(k,H)-1 in removed for k in ordinary["native"])
            item=dict(role=role,alpha=alpha,zero_columns=len(removed),zero_extension=H-1 in removed,
                      original_h=original["h"],original_retained=original["retained"],
                      original=ordinary["metrics"],original_ties=ordinary["tied"],
                      original_first_at_zero=affected)
            try:
                modified=calibrate(a,b,alpha,removed)
            except UndefinedMask:
                comparisons.append(dict(**item,status="undefined",reason="all columns masked"))
                continue
            alternative=assess(test,modified["thresholds"])
            require(all(k is None or min(k,H)-1 not in removed for k in alternative["native"]),
                    "forbidden masked endpoint")
            comparisons.append(dict(**item,status="computed",masked_h=modified["h"],
                masked_retained=modified["retained"],masked=alternative["metrics"],
                masked_ties=alternative["tied"],remaining_zero_columns=len(modified["zero"]),
                changes=compare_events(ordinary["events"],alternative["events"])))

    pairs=[]
    summary=read_json(report/"summary.json")
    for role in SPLITS:
        selected=[r for r in comparisons if r["role"]==role]
        for metric in METRICS:
            baseline=mean(r["original"][metric] for r in selected)
            row=next(r for r in summary["paired"] if
                     (r["role"],r["metric"],r["right"])==(role,metric,METHOD))
            if not all(r["status"]=="computed" for r in selected):
                pairs.append(dict(role=role,metric=metric,status="undefined"))
                continue
            masked=mean(r["masked"][metric] for r in selected)
            bounds=replacement(row["per_partition"],baseline,masked)
            close(bounds["gap"],row["mean"],"overall original gap")
            pairs.append(dict(role=role,metric=metric,status="computed",**bounds))
    return dict(schema="hns-zero-spread-1",post_hoc=True,scope="Numerical diagnostic only",
                plan_sha256=PLAN_SHA256,source_manifest_sha256=receipt["manifest_sha256"],
                arm=ARM,method=METHOD,partition=SEED,epsilon=EPSILON,cells=comparisons,
                overall=pairs)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fresh",type=Path,required=True,help="independently graded private output directory")
    p.add_argument("--out",type=Path,required=True,help="new diagnostic JSON")
    args=p.parse_args()
    if args.out.is_symlink() or args.out.exists():
        p.error("use a new file")
    result=reconstruct(args.fresh)
    print("Post-hoc numerical diagnostic, unchanged fits")
    for r in result["cells"]:
        if r["status"]!="computed":
            print(r["role"],r["alpha"],"undefined")
            continue
        print(r["role"],r["alpha"],"zero columns",r["zero_columns"],"extension",r["zero_extension"],
              "h",r["original_h"],r["masked_h"],"retained",r["original_retained"],r["masked_retained"],
              "ties",r["original_ties"],r["masked_ties"],"new zero",r["remaining_zero_columns"],
              "old flags",r["original_first_at_zero"],"changes",r["changes"],
              *[f'{m} {r["original"][m]:.6f} -> {r["masked"][m]:.6f}' for m in METRICS])
    for r in result["overall"]:
        if r["status"]=="computed":
            print(r["role"],r["metric"],"HnS minus shared4 SAFE-LSTM, pp",
                  *[f'{k} {100*r[k]:+.4f}' for k in ("gap","masked_gap","minimum","maximum")])
    print("aggregate sha256",save_json(args.out,result))
