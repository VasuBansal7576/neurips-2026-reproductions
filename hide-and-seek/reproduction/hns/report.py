"""Weights-free, exact paired metrics with explicit split-specific calibration."""
from __future__ import annotations
from itertools import product
from pathlib import Path
from statistics import mean,pstdev,stdev

from .calibration import fit_band
from .metrics import ALPHAS, METHODS, METRICS, SPLITS, check_int, check_numbers, first_crossing, score, to_event
from .persist import read_json
from .spec import methods

REPLAYS=("main","strict_crossing","zero_origin","window_clock","linear_A","finite_rank_AB")
SOURCE={"seen":"cal","unseen":"seen"}
COLUMNS={"task","episode","partition","T","width","arm","method","scores","success","role"}


def layout(arm):
    """Output method name -> (source arm, underlying detector slot)."""
    active=methods(arm)
    if arm in ("uniform","full-context"):
        return {"hide_seek":("primary","hide_seek"),arm: (arm,"hide_seek")}
    return {m:(arm if m in active else "primary",m) for m in METHODS}


def conventions(replay):
    if replay not in REPLAYS: raise ValueError("unknown replay")
    return dict(quantile={"linear_A":"linear","finite_rank_AB":"rank"}.get(replay,"safe"),
                epsilon=1e-8,rule=">" if replay=="strict_crossing" else ">=",
                unit="window" if replay=="window_clock" else "step",
                origin=0 if replay=="zero_origin" else 1)


def key(r):
    return (r["task"],r["episode"])


def validate_rows(rows,roles,cfg):
    expected={r.key:r for r in roles if r.role!="train"}
    if len(rows)!=len(expected) or {key(r) for r in rows}!=set(expected):
        raise ValueError("score identities must exactly match nontraining roles")
    for r in rows:
        if set(r)!=COLUMNS or type(r["success"]) is not bool:
            raise ValueError("wrong score schema or nonboolean success")
        ref=expected[key(r)]
        for name in ("task","episode","partition","width","T"):
            check_int(r[name],name,int(name in ("width","T")))
        if ((r["partition"],r["role"],r["width"],r["method"],r["arm"])!=
                (ref.seed,ref.role,cfg.width,cfg.method,cfg.arm)):
            raise ValueError("score record differs from declared fit")
        values=r["scores"]
        check_numbers(values,"scores")
        if r["T"]>1024 or len(values)!=(r["T"]+cfg.width-1)//cfg.width:
            raise ValueError("one score per valid position is required")
        if cfg.objective=="cumulative_l1":
            prev=0.
            for j,v in enumerate(values,1):
                # GEMM prefix sums may differ in their last FP32 bits.
                tol=8*j*2**-23
                if not 0<=v<=j+tol or not -tol<=v-prev<=1+tol:
                    raise ValueError("invalid cumulative sigmoid sequence")
                prev=v
        elif min(values)<0 or max(values)>1:
            raise ValueError("score outside [0,1]")


def calibration_groups(rows,role,assignments):
    priority={r.key:r.cal_order for r in assignments}
    eligible=[r for r in rows if r["role"]==SOURCE[role] and r["success"]]
    eligible.sort(key=lambda r:(priority[key(r)],key(r)))
    n=3*len(eligible)//10
    if not 0<n<len(eligible): raise ValueError("insufficient successes for fixed 30/70 calibration")
    return eligible[:n],eligible[n:]


def panels(rows_by_method,assignments,replay="main"):
    """Fit only on calibration successes, including a calibration-only horizon.

    After its final sample the fitted band is constant. This is algebraically
    equivalent to padding all calibration series to any larger common horizon.
    """
    cfg=conventions(replay)
    seed=assignments[0].seed
    bands,alarms,results,groups=[],[],[],[]
    matching=None
    for name,rows in rows_by_method.items():
        metadata={key(r):(r["role"],r["success"],r["T"]) for r in rows}
        if len(metadata)!=len(rows) or (matching is not None and metadata!=matching):
            raise ValueError("methods must use identical keys, labels, clocks and roles")
        matching=metadata
        width=rows[0]["width"]
        for role in SPLITS:
            a,b=calibration_groups(rows,role,assignments)
            if name==next(iter(rows_by_method)):
                groups.append(dict(partition=seed,role=role,source=SOURCE[role],
                                   A=[list(key(r)) for r in a],B=[list(key(r)) for r in b]))
            horizon=max(len(r["scores"]) for r in a+b)
            evaluation=sorted((r for r in rows if r["role"]==role),key=key)
            for alpha in ALPHAS:
                idx=dict(partition=seed,method=name,role=role,alpha=alpha)
                band=fit_band([r["scores"] for r in a],[r["scores"] for r in b],horizon,alpha,
                              quantile=cfg["quantile"],epsilon=cfg["epsilon"])
                bands.append(dict(**idx,width=width,horizon=horizon,**band))
                z=band["thresholds"]
                events=[]
                for r in evaluation:
                    series=r["scores"]
                    threshold=z+[z[-1]]*max(0,len(series)-len(z))
                    hit=first_crossing(series,threshold,cfg["rule"])
                    event=to_event(r["success"],r["T"],hit,width,cfg["unit"])
                    events.append(event)
                    action=None if hit is None else min(hit*width,r["T"])
                    alarms.append(dict(**idx,source_arm=r["arm"],task=r["task"],episode=r["episode"],
                                       success=r["success"],T=r["T"],width=width,native_window=hit,
                                       first_alarm=action,cell=event.cell,metric_length=event.length,
                                       metric_time=event.first_alarm,failure_credit=event.failure_credit(cfg["origin"])))
                results.append(dict(**idx,**score(events,origin=cfg["origin"],exact=True)))
    return dict(bands=bands,alarms=alarms,panels=results,groups=groups)


def _stats(values):
    return dict(per_partition=list(map(float,values)),mean=float(mean(values)),
                sd_sample=stdev(values),sd_population=pstdev(values),
                leave_one_out=[float(mean(values[:i]+values[i+1:])) for i in range(3)])


def summarize(cases,arm,*,synthetic,replay="main"):
    slots=layout(arm)
    index={(r["partition"],r["method"],r["role"],r["alpha"]):r for r in cases}
    if len(index)!=len(cases) or set(index)!=set(product(range(3),slots,SPLITS,ALPHAS)):
        raise ValueError("missing, repeated or extra panels")
    published=read_json(Path(__file__).with_name("table1.json"))
    estimates,paired=[],[]
    for role,metric in product(SPLITS,METRICS):
        series={}
        for name in slots:
            values=[mean(index[s,name,role,a][metric] for a in ALPHAS) for s in range(3)]
            series[name]=values
            item=dict(role=role,metric=metric,method=name,**_stats(values))
            if not synthetic and arm=="primary" and replay=="main":
                target=published[role][name][metric]
                item.update(paper=target,difference_from_paper=item["mean"]-target["mean"])
            estimates.append(item)
        for other in list(slots)[1:]:
            delta=[x-y for x,y in zip(series["hide_seek"],series[other])]
            paired.append(dict(role=role,metric=metric,left="hide_seek",right=other,
                               positive=sum(x>0 for x in delta),ties=delta.count(0),**_stats(delta)))
    return dict(status="SYNTHETIC SOFTWARE CONTROL" if synthetic else "INDEPENDENT THIRD-PARTY COHORT",
                verdict=None,arm=arm,replay=replay,conventions=conventions(replay),
                partitions=[0,1,2],alphas=list(ALPHAS),estimates=estimates,paired=paired,
                note="Overlapping task partitions. Descriptive SD and leave-one-partition-out means; no independent-trial p-values.")
