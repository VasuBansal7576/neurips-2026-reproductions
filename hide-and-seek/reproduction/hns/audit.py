"""Standalone grader. Recompute all first alarms and rational metric cells from scores + bands.

This intentionally does not import the evaluator. It checks replay and aggregation, not
the origin of the upstream tensors or the scientific validity of the chosen bands.
"""
from __future__ import annotations

import csv
from fractions import Fraction
from itertools import product
from math import ceil, isclose, sqrt
from pathlib import Path
from .persist import digest, read_json, records
METRICS = ("bACC", "wACC", "TWA")
ALPHAS = ("0.15", "0.20", "0.25")
SPLITS = ("seen", "unseen")
TARGET_DIGEST = "8f895768b9c1efeff725abcfa0ee6666f39d0a99107a4b6ef3217f10a0b80baa"


def require(ok, detail):
    if not ok:
        raise ValueError(f"independent check failed: {detail}")


def close(x, y, label):
    require(isclose(float(x), float(y), rel_tol=1e-12, abs_tol=1e-12), label)

def csv_rows(path):
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def checked_index(records, keys):
    result = {}
    for row in records:
        key = tuple(str(row[k]) for k in keys.split())
        require(key not in result, ("duplicate", key))
        result[key] = row
    return result


def check_series(row, desired):
    require(len(row["per_partition"]) == 3, "per-seed length")
    for a,b in zip(row["per_partition"], desired):
        close(a, b, "per-seed value")
    mean = sum(desired)/len(desired)
    ss = sum((x-mean)**2 for x in desired)
    close(row["mean"], mean, "partition mean")
    close(row["sd_sample"], sqrt(ss/(len(desired)-1)), "sample SD")
    close(row["sd_population"], sqrt(ss/len(desired)), "population SD")


def check_calibration(group_a, group_b, record, cfg, horizon):
    """An independent order-statistic calculation for the declared reconstruction only.

    Work by column, use exact sums before rounding to double, and use twentieths
    rather than a floating quantile argument. No claim about the authors' band fitter.
    """
    percentile = {"0.15":17,"0.20":16,"0.25":15}[record["alpha"]]
    q=cfg["quantile"]
    eps=cfg["epsilon"]
    require(record["quantile"]==q and record["epsilon"]==eps,"calibration choices")

    def order(xs,rank):
        seq=sorted(xs)
        if rank:
            position=((len(xs)+1)*percentile+19)//20
            require(position<=len(xs),"unattainable rank")
            return seq[position-1]
        lo, rem=divmod((len(seq)-1)*percentile,20)
        if not rem:
            return seq[lo]
        return float(((20-rem)*Fraction(seq[lo])+rem*Fraction(seq[lo+1]))/20)

    def element(vec,t):
        return vec[min(t,len(vec)-1)]

    a_count=len(group_a)
    means=[float(sum(Fraction(element(x,t)) for x in group_a))/a_count for t in range(horizon)]
    maxima=[max(abs(element(seq,t)-mu) for t,mu in enumerate(means)) for seq in group_a]
    threshold=max(maxima) if (a_count+1)*percentile>20*a_count else order(maxima,q!="linear")
    kept=[v for (v,g) in zip(group_a,maxima) if g<=threshold]
    require(len(kept)==record["retained_A"], "retention count")
    close(record["cutoff"],threshold,"A residual cutoff")
    ranges=[max(abs(element(y,t)-mu) for y in kept) for t,mu in enumerate(means)]
    require(ranges.count(0)==record["zero_spread_positions"],"zero spread positions")
    scale=[u+eps for u in ranges]
    dev=[max((element(seq,t)-mu)/scale[t] for t,mu in enumerate(means)) for seq in group_b]
    h=order(dev,q=="rank")
    close(record["h"],h,"B one-sided cutoff")
    observed=[mu+h*sd for mu,sd in zip(means,scale)]
    for name,seq in (("mean",means),("sigma",scale),("max_abs",maxima),("D",dev),("thresholds",observed)):
        require(len(record[name])==len(seq),"calibration length "+name)
        for a,b in zip(record[name],seq):
            close(a,b,"calibration "+name)



def statistics_check(row,values):
    check_series(row,values)
    require(len(row["leave_one_out"])==3,"leave-one-out counts")
    for k,x in enumerate(values):
        close(row["leave_one_out"][k],(sum(values)-x)/2,"leave-one-out value")


def panel_check(series,band,records_by_id,idx,options):
    hits,ok,gains=[],[],[]
    width=band["width"]
    z=band["thresholds"]
    for r in series:
        row=records_by_id[idx+(str(r["task"]),str(r["episode"]))]
        require(width==r["width"] and int(row["width"])==width and int(row["T"])==r["T"],"clock")
        require(row["success"]==str(r["success"]) and row["source_arm"]==r["arm"],"role or arm")
        seq=r["scores"]
        # Extend the final fitted threshold, never the evaluated score.
        count=ceil(r["T"]/width)
        require(len(seq)==count,"score coverage")
        times=[]
        for j,y in enumerate(seq):
            cut=z[min(j,len(z)-1)]
            if y>cut or (options["rule"]==">=" and y==cut):
                times.append(j+1)
        first=min(times) if times else None
        action=min(first*width,r["T"]) if times else None
        length=count if options["unit"]=="window" else r["T"]
        t=first if options["unit"]=="window" else action
        require(row["native_window"]==(str(first) if times else ""),"native alarm")
        require(row["first_alarm"]==(str(action) if times else ""),"action alarm")
        require(int(row["metric_length"])==length and row["metric_time"]==(str(t) if times else ""),"metric time")
        credit=Fraction(0)
        if r["success"]:
            cell="FP" if times else "TN"
            ok.append(int(not times))
        else:
            cell="TP" if times else "FN"
            hits.append(int(bool(times)))
            if times: credit=1-Fraction(t+options["origin"]-1,length)
            gains.append(credit)
        require(row["cell"]==cell,"confusion cell")
        close(row["failure_credit"],credit,"failure credit")
    tpr=Fraction(sum(hits),len(hits))
    tnr=Fraction(sum(ok),len(ok))
    beta=Fraction(len(ok),len(ok)+len(hits))
    credit=sum(gains)/len(hits)
    return dict(TP=sum(hits),FN=len(hits)-sum(hits),TN=sum(ok),FP=len(ok)-sum(ok),
                successes=len(ok),failures=len(hits),TPR=tpr,TNR=tnr,beta=beta,
                mean_failure_credit=credit,bACC=(tpr+tnr)/2,wACC=beta*tnr+(1-beta)*tpr,
                TWA=(tnr+credit)/2)


def audit_result(folder,raw,arm,replay,synthetic,inputs):
    hashes=read_json(folder/"digests.json")
    require(set(hashes)=={"inputs.json","summary.json","panels.csv","alarms.csv","calibration.json",
                          "bands.jsonl.gz"},"returned inventory")
    for name,want in hashes.items():
        require(digest(folder/name)==want,"digest "+name)
    require(read_json(folder/"inputs.json")==inputs,"input manifest")
    report=read_json(folder/"summary.json")
    require(report["verdict"] is None and report["arm"]==arm and report["replay"]==replay,"scope")
    require(report["status"]==("SYNTHETIC SOFTWARE CONTROL" if synthetic else "INDEPENDENT THIRD-PARTY COHORT"),
            "cohort declaration")
    require(report["partitions"]==[0,1,2] and tuple(report["alphas"])==ALPHAS,"seeds or alpha")
    options=dict(quantile="rank" if replay=="finite_rank_AB" else "linear" if replay=="linear_A" else "safe",
                 epsilon=1e-8,rule=">" if replay=="strict_crossing" else ">=",
                 unit="window" if replay=="window_clock" else "step",origin=int(replay!="zero_origin"))
    require(report["conventions"]==options,"scoring conventions")
    methods=tuple(raw[0])
    require(set(raw)=={0,1,2} and all(tuple(v)==methods for v in raw.values()),"paired comparison")
    labels="partition method role alpha"
    panels=checked_index(csv_rows(folder/"panels.csv"),labels)
    alarms=checked_index(csv_rows(folder/"alarms.csv"),labels+" task episode")
    bands=checked_index(records(folder/"bands.jsonl.gz"),labels)
    groups=checked_index(read_json(folder/"calibration.json"),"partition role")
    require(len(panels)==len(bands)==18*len(methods),"panel completeness")
    require(len(alarms)==3*3*255*len(methods) and len(groups)==6,"alarm or group completeness")
    path=Path(__file__).resolve().parents[1]/"protocol"/"splits.csv"
    order={(int(r["seed"]),int(r["task"]),int(r["episode"])):int(r["cal_order"]) for r in csv_rows(path)}
    values={}
    for seed,method,role in product(range(3),methods,SPLITS):
        data=raw[seed][method]
        source={"seen":"cal","unseen":"seen"}[role]
        success=[r for r in data if r["role"]==source and r["success"]]
        success.sort(key=lambda r:(order[seed,r["task"],r["episode"]],r["task"],r["episode"]))
        ids=[[r["task"],r["episode"]] for r in success]
        k=len(ids)*3//10
        group=groups[str(seed),role]
        require(group["source"]==source and group["A"]==ids[:k] and group["B"]==ids[k:],"calibration sets")
        train=[r["scores"] for r in success]
        horizon=max(map(len,train))
        test=[r for r in data if r["role"]==role]
        for alpha in ALPHAS:
            idx=(str(seed),method,role,alpha)
            band=bands[idx]
            require(band["horizon"]==horizon,"band horizon")
            check_calibration(train[:k],train[k:],band,options,horizon)
            ref=panel_check(test,band,alarms,idx,options)
            for kname,v in ref.items():
                close(panels[idx][kname],v,"metric "+kname)
            values[idx]=ref
    estimates=checked_index(report["estimates"],"role metric method")
    paired=checked_index(report["paired"],"role metric left right")
    require(len(estimates)==6*len(methods) and len(paired)==6*(len(methods)-1),"all estimates")
    ref=Path(__file__).with_name("table1.json")
    require(digest(ref)==TARGET_DIGEST,"Table 1 reference digest")
    published=read_json(ref)
    for role,metric in product(SPLITS,METRICS):
        series={}
        for m in methods:
            series[m]=[sum(values[str(s),m,role,a][metric] for a in ALPHAS)/3 for s in range(3)]
            row=estimates[role,metric,m]
            statistics_check(row,series[m])
            if not synthetic and arm=="primary" and replay=="main":
                target=published[role][m][metric]
                require(row["paper"]==target,"published target")
                close(row["difference_from_paper"],sum(series[m])/3-target["mean"],"published gap")
            else:
                require("paper" not in row and "difference_from_paper" not in row,"no paper claim here")
        for m in methods[1:]:
            row=paired[role,metric,"hide_seek",m]
            delta=[x-y for x,y in zip(series["hide_seek"],series[m])]
            statistics_check(row,delta)
            require(row["positive"]==sum(x>0 for x in delta) and row["ties"]==delta.count(0),"paired directions")
    return dict(status=report["status"],arm=arm,replay=replay,verified=True,panels=len(panels),
                alarm_rows=len(alarms),score_series=sum(len(x) for d in raw.values() for x in d.values()),
                estimates=len(estimates),contrasts=len(paired),manifest_sha256=digest(folder/"digests.json"))
