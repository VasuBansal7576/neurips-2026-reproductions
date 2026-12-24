"""Rebuild viewer records from exact simulations and recorded local receiver evidence."""
import argparse
import csv
import hashlib
import json
import os
from collections import Counter,defaultdict
from fractions import Fraction as F
from pathlib import Path
import subprocess
import sys
import tempfile

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parent
SRC=ROOT/"source"
sys.path[:0]=[str(SRC),str(SRC/"revisions"),str(SRC/"restart")]
from audit import verify_all
from audit_receipts import audit as receiver_audit

PART={"0":"clear","1/4":"intermittent","1/2":"heavy"}
METRICS=("ET","OW","occupancy","hit","repeat","tokens","ET_min","ET_max")


def ensure(cond,context):
    if not cond:
        raise ValueError(context)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def encode(row):
    return json.dumps(row,sort_keys=True,separators=(",",":"),ensure_ascii=False)


def write(path,rows):
    path.write_text("".join(encode(x)+"\n" for x in rows))


def read_csv(name):
    with (SRC/"results"/(name+".csv")).open(newline="") as f:
        yield from csv.DictReader(f)


def verify_source():
    for line in (ROOT/"SOURCE.sha256").read_text().splitlines():
        sig,name=line.split("  ",1)
        ensure(digest(ROOT/name)==sig,name+" changed")


def solve():
    import study,followup
    start=Path.cwd()
    with tempfile.TemporaryDirectory() as tmp:
        try:
            os.chdir(tmp)
            Path("results").mkdir()
            study.run()
            followup.run()
            for p in (SRC/"results").glob("*.csv"):
                ensure(p.read_bytes()==(Path("results")/p.name).read_bytes(),p.name)
        finally:
            os.chdir(start)


def rerun():
    # Run in a throwaway copy. Never overwrite the recorded graph evidence.
    import shutil
    with tempfile.TemporaryDirectory() as tmp:
        work=Path(tmp)/"source"
        shutil.copytree(SRC,work)
        for test,result in (("restart/check.py","restart/result.json"),
                            ("revisions/run.py","revisions/results.json")):
            (work/result).unlink()
            subprocess.run([sys.executable,"-B",str(work/test)],check=True)
            ensure((work/result).read_bytes()==(SRC/result).read_bytes(),result)


def simulation():
    condition={}
    primary={}
    for raw in read_csv("grid"):
        cell=int(raw["cell"])
        split=PART[raw["h"]]
        r={k:int(raw[k]) for k in ("H","B","L","revision")}
        for k in ("key","durable"):
            ensure(raw[k] in ("True","False"),raw)
            r[k]=raw[k]=="True"
        r.update(cell=cell,h=raw["h"],d=raw["d"],gamma=raw["gamma"])
        if cell not in condition:
            condition[cell]=r
            yield "conditions",split,r
        ensure(condition[cell]==r,"cell disagreement")
        policy=raw["policy"]
        scores={k:raw[k] for k in METRICS}
        ensure((cell,policy) not in primary,cell)
        primary[cell,policy]=scores
        optimum=F(primary[cell,"ET"]["ET"])
        yield "outcomes",split,dict(cell=cell,policy=policy,**scores,
            regret=str(optimum-F(scores["ET"])),best_tie_regret=str(optimum-F(scores["ET_max"])))
    for name in ("adaptive","deadline"):
        for r in read_csv(name):
            cell=r["cell"]=int(r["cell"])
            yield name,PART[condition[cell]["h"]],r


def measured():
    old=json.loads((SRC/"restart/result.json").read_text())["cases"]
    for r in old:
        ident="r-"+r["policy"]+"-"+str(int(r["protected"]))+"-"+r["cut"]
        last=r["runs"][-1]
        events=last["messages"][-1]["events"]
        logical=sum(x["accepted"] for x in events)
        score=receiver_audit(dict(request="report-v1",handoff=4,accepted=bool(logical)),
                             {k:last[k] for k in ("attempts","effects")})
        ensure(score["commits"]==r["physical_commits"] and score["valid_at_handoff"]==bool(r["handoff"]),ident)
        if r["cut"]!="none":
            ensure(r["runs"][0]["status"]==86 and last["messages"][0]["pending"]==["step"],ident)
        yield "restarts","audit",dict(case_id=ident,policy=r["policy"],protected=r["protected"],
            cut=r["cut"],logical_acceptances=logical,recovered_after=last["messages"][0].get("recovered_after",-1),
            attempts=score["attempts"],commits=score["commits"],duplicate=score["duplicate"],
            handoff=score["valid_at_handoff"])
        for a in last["attempts"]:
            yield "attempts","audit",dict(case_id=ident,attempt=a["id"],requested=1,active=1,
                    status="committed" if a["inserted"] else "reused",receipt=a["receipt"])
        for a in last["effects"]:
            yield "effects","audit",dict(case_id=ident,receipt=a["id"],version=1,active=1,
                                          tick=a["tick"],expires=a["expires"])
        for event in events:
            yield "logical","restart",dict(case_id=ident,**event)
    new=json.loads((SRC/"revisions/results.json").read_text())["cases"]
    for r,score in zip(new,verify_all(new)):
        ident="v-"+r["cut"]+"-"+r["order"]+"-"+r["mode"]
        yield "revisions","audit",dict(case_id=ident,mode=r["mode"],cut=r["cut"],order=r["order"],
                revised=r["order"]!="unchanged",**score)
        for a in r["receiver"]["attempts"]:
            yield "attempts","audit",dict(case_id=ident,attempt=a["id"],requested=a["v"],active=a["active"],
                                          status=a["status"],receipt=a["receipt"])
        for a in r["receiver"]["effects"]:
            yield "effects","audit",dict(case_id=ident,receipt=a["id"],version=a["v"],active=a["active"],
                                          tick=-1,expires=-1)
        for job in r["logical"]:
            if job["code"]==0:
                yield "replies","audit",dict(case_id=ident,phase=job["phase"],**job["reply"])


def tables():
    groups=defaultdict(list)
    for key,part,row in simulation():
        groups[key,part].append(row)
    for key,part,row in measured():
        groups[key,part].append(row)
    # Run the independent fixed-word audit in an isolated module namespace.
    result=subprocess.check_output([sys.executable,"-B",str(SRC/"comparison/summarize.py"),"--tables"])
    tables=json.loads(result,object_pairs_hook=None)
    ensure(set(tables)=={"matched_runs","dispatches"},"unexpected projection")
    for key,rows in tables.items():
        groups[key,"audit"].extend(rows)
    return groups


def report(groups):
    info={}
    for (key,split),rows in sorted(groups.items()):
        ensure(len(rows)==len(set(map(encode,rows))),"duplicate full records")
        info[key+"/"+split]=len(rows)
    signatures={}
    for part in PART.values():
        rows=groups["outcomes",part]
        signatures[part]=Counter(tuple(r[k] for k in METRICS) for r in rows)
    combined=sum(signatures.values(),Counter())
    cross=sum(sum(k in v for v in signatures.values())>1 for k in combined)
    stripped={}
    for (key,part),rows in groups.items():
        if "case_id" in rows[0]:
            stripped[key]=len({encode({k:v for k,v in r.items() if k!="case_id"}) for r in rows})
    matched=groups["matched_runs","audit"]
    return dict(counts=info,unique_workflow_rows_without_case_id=stripped,
                distinct_matched_ledgers=len({r["ledger_sha256"] for r in matched}),
                distinct_matched_crash_prefixes=len({r["prefix_id"] for r in matched if r["cut"]!="none"}),
                repeated_matched_ledgers=len(matched)-len({r["ledger_sha256"] for r in matched}),
                unique_score_vectors=len(combined),extra_score_occurrences=sum(combined.values())-len(combined),
                vectors_in_multiple_partitions=cross,distinct_by_partition={k:len(v) for k,v in signatures.items()})


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--solve",action="store_true",help="also recompute the exact simulation")
    p.add_argument("--graphs",action="store_true",help="also repeat both real process tests in a temporary copy")
    args=p.parse_args()
    verify_source()
    if args.solve:
        solve()
    if args.graphs:
        rerun()
    groups=tables()
    stats=report(groups)
    schemas={}
    for (name,part),rows in sorted(groups.items()):
        path=ROOT/"data"/name/(part+".jsonl")
        path.parent.mkdir(parents=True,exist_ok=True)
        write(path,rows)
        schema={k:type(v).__name__ for k,v in rows[0].items()}
        ensure(all({k:type(v).__name__ for k,v in r.items()}==schema for r in rows),name)
        ensure(schemas.setdefault(name,schema)==schema,name)
    for name,data in (("stats",stats),("schemas",schemas)):
        (ROOT/(name+".json")).write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    print(json.dumps(stats,indent=2))


if __name__=="__main__":
    main()
