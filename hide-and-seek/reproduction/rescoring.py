"""Pair first alarms across scoring conventions on one unchanged set of outputs.

Run after grading the main result and each of the requested replays.
"""
from __future__ import annotations

import argparse
from collections import Counter,defaultdict
from csv import DictReader
from itertools import product
from pathlib import Path
from hns.grading import csv_bytes
from hns.persist import digest, put, read_json
from hns.report import REPLAYS

GROUP = ("partition","method","role","alpha")
KEY = GROUP + ("task","episode")
COUNTS = ("episodes","gained_TP","lost_TP","gained_FP","lost_FP","earlier_both","later_both",
          "decision_changed","endpoint_changed","credit_changed")


def load_alarms(path):
    with path.open(newline="",encoding="utf-8") as f:
        rows=list(DictReader(f))
    index={tuple(r[k] for k in KEY):r for r in rows}
    if len(index)!=len(rows) or len(index)!=6885:
        raise ValueError("incomplete alarm ledger")
    return index


def changes(base,comparison,replay):
    if replay not in REPLAYS[1:] or base.keys()!=comparison.keys():
        raise ValueError("different episode or scoring grid")
    panels=defaultdict(Counter)
    for key,r in base.items():
        alt=comparison[key]
        if any(r[k]!=alt[k] for k in KEY+("T","width","source_arm","success")):
            raise ValueError("underlying metadata changed")
        panel=panels[key[:4]]
        panel["episodes"]+=1
        tag="FP" if r["success"]=="True" else "TP"
        a,b=r["first_alarm"],alt["first_alarm"]
        if bool(a)!=bool(b):
            panel["decision_changed"]+=1
            panel[("gained_" if b else "lost_")+tag]+=1
        elif a and b and a!=b:
            panel["earlier_both" if int(b)<int(a) else "later_both"]+=1
        panel["endpoint_changed"]+=int(a!=b)
        panel["credit_changed"]+=int(float(r["failure_credit"])!=float(alt["failure_credit"]))
    expected=set(product(("0","1","2"),("hide_seek","safe_mlp","safe_lstm"),
                          ("seen","unseen"),("0.15","0.20","0.25")))
    if set(panels)!=expected:
        raise ValueError("incomplete panel grid")
    return [dict(replay=replay,**dict(zip(GROUP,k)),**{field:c[field] for field in COUNTS})
            for k,c in sorted(panels.items())]


def reviewed(folder, name):
    audit=read_json(folder/"audit.json")
    if (not audit["verified"] or audit["arm"]!="primary" or audit["replay"]!=name or
            audit["manifest_sha256"]!=digest(folder/"digests.json")):
        raise ValueError("missing completed primary audit")
    files=read_json(folder/"digests.json")
    if any(digest(folder/k)!=files[k] for k in ("inputs.json","alarms.csv")):
        raise ValueError("changed score inputs or alarm evidence")
    return files["inputs.json"],load_alarms(folder/"alarms.csv")


def write_changes(source,replays,destination):
    main,base=reviewed(source/"main","main")
    if not replays or len(set(replays))!=len(replays) or not set(replays)<=set(REPLAYS[1:]):
        raise ValueError("choose distinct score-only sensitivity conventions")
    rows=[]
    for replay in replays:
        reference,comparison=reviewed(source/replay,replay)
        if main!=reference:
            raise ValueError("changed prediction inputs")
        rows.extend(changes(base,comparison,replay))
    return put(destination,csv_bytes(rows))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fresh",type=Path,required=True,help="your existing graded output root")
    p.add_argument("--out",type=Path,required=True,help="a new CSV in a private working directory")
    p.add_argument("--replays",nargs="+",default=REPLAYS[1:],choices=REPLAYS[1:])
    a=p.parse_args()
    if a.out.exists() or a.out.is_symlink():
        p.error("use a new file")
    print(write_changes(a.fresh/"reports"/"primary",a.replays,a.out))
