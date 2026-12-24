"""Check issued numerical log events against the returned data, offline.

Only milestone updates were printed by the full workers. All 9,000
optimization updates and all 9,000 assignment records are in the data.
No output lines are re-created or fixed in place by these checks.
"""
from __future__ import annotations

from collections import Counter
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import numpy as np

R=Path(__file__).resolve().parents[1]
SEEDS=(21,42,63)


def expect(ok,reason):
    if not ok:raise ValueError(reason)


def digest(data):
    return sha256(data).hexdigest()


def obj(p):
    return json.loads(p.read_bytes())


def read(name):
    return (R/"logs"/(name+".log")).read_text()


def messages(text,tag):
    return [json.loads(x[len(tag)+1:]) for x in text.splitlines() if x.startswith(tag+" ")]


def pilot():
    info=obj(R/"provenance/pilot-observations.json")
    for key,stem in (("A","05-pilot"),("B","06-pilot-recovery")):
        data=read(stem)
        done,=messages(data,"DONE")
        rows=messages(data,"STEP")
        expect(done==info[key]["summary"] and rows==info[key]["steps"],"Pilot output disagrees with observations")
        expect([r["step"] for r in rows]==list(range(1,33)),"Truncated pilot")
        payload="".join(json.dumps(r,sort_keys=True,allow_nan=False)+"\n" for r in rows).encode()
        expect(digest(payload)==done["artifact_sha256"]["steps-pilot.jsonl"],"Pilot optimizer log digest")
        expect("BlobCreate" in data and "401" in data,"Pilot export failure not visible")
        print("PASS",key,"32 pilot updates, worker summary, step digest and failed export retained")


def source():
    data=read("12-activity-remote")
    receipt=obj(R/"data/source-audit.json")
    records=[line.split()[1:] for line in data.splitlines() if line.startswith("DAY ")]
    recorded={r["name"]:[str(r[k]) for k in ("rows","slots","outside_calendar_rows","sha256")]
              for r in receipt["rows"]}
    expect(len(records)==len(recorded)==62,"Wrong daily count")
    expect({n:v for n,*v in records}==recorded,"Daily results disagree")
    expect(receipt["aggregate_sha256"]==digest((R/"data/monthly-sums.npz").read_bytes()),"Aggregate digest")
    print("PASS all 62 daily receipts and aggregate digest")


def parse_pair_events(log):
    # Parallel provider stdout can coalesce labels as 'PAIRPAIR {…} {…}'.
    # Read every full object using its unique first key. Preserve raw log bytes.
    decoder=json.JSONDecoder()
    entries=[decoder.raw_decode(log,m.start())[0] for m in re.finditer(r'\{"assignment_s":',log)]
    expect(log.count("PAIR")==len(entries),"Check incomplete or interleaved PAIR output")
    result={(v["seed"],v["step"]):v for v in entries}
    expect(len(result)==len(entries),"Repeated pairing record")
    return result


def cpu(folder,log,partial=False):
    milestones=parse_pair_events(log)
    accepted=re.findall(r"RECEIVED (\d+) (\d+) (\d+) (\d+) ([0-9a-f]{64})",log)
    count=0
    returned=set()
    expect(accepted,"No CPU returns")
    for ss,aa,bb,n,d in accepted:
        seed,a,b=map(int,(ss,aa,bb))
        expect(seed in SEEDS and a%250==0 and b==a+250 and b<=3000,"Unknown assignment interval")
        expect((seed,a) not in returned,"Duplicate assignment block")
        returned.add((seed,a))
        path=folder/f"block-{seed}-{a:04d}.npz"
        data=path.read_bytes()
        expect(len(data)==int(n) and digest(data)==d,"Assignment receipt mismatch")
        with np.load(path,allow_pickle=False) as bank:
            rows=json.loads(str(bank["records"]))
        expect(len(rows)==250,"Missing pair records")
        for step in [a+1,*range(a+50,b+1,50)]:
            expect(milestones.pop((seed,step))==rows[step-a-1],"Pair milestone changed")
            count+=1
    if not partial:
        expect(len(returned)==36 and not milestones and count==216,"Incomplete CPU records")
    print("PASS",len(returned),"assignment receipts and",count,"numerical milestones including coalesced lines")


def fits():
    for seed in SEEDS:
        report=obj(R/f"results/run-{seed}.json")
        records=[json.loads(x) for x in (R/f"results/steps-{seed}.jsonl").read_text().splitlines()]
        log=read(f"{20+SEEDS.index(seed)}-gpu{seed}")
        done,=messages(log,"DONE")
        setup,=messages(log,"SETUP")
        expect(done==report and all(done[k]==v for k,v in setup.items()),"Configuration or worker summary mismatch")
        actual=messages(log,"STEP")
        expect(len(records)==3000,"Incomplete training log")
        expect(actual==[r for r in records if r["step"]==1 or r["step"]%50==0],"Training milestones disagree")
        expect("Exact recomputation passed" in log and f"STAGE {seed} success True" in log,"Incomplete transfer log")
        print("PASS fit",seed,len(actual),"logged training milestones and worker report")


def accounting():
    report=obj(R/"provenance/compute.json")
    for row in report["jobs"]:
        expect(digest((R/row["log"]).read_bytes())==row["log_sha256"],"Archived provider output hash")
        for file,d in row.get("outputs_sha256",{}).items():
            folder="assignments" if file.startswith("block-") else "results"
            expect(digest((R/folder/file).read_bytes())==d,"Provider return digest mismatch")
        if not row["stage"].startswith("Pilot"):
            for file,d in row.get("code_sha256",{}).items():
                path=R/file if file.endswith(".lock") else R/"src"/file
                expect(digest(path.read_bytes())==d,"Changed provider code")
    expect(len(report["jobs"])==7,"Expected seven stage receipts")
    print("PASS compute receipts, sanitized log digests, full-run code and returned files")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--pilots-and-source",action="store_true")
    p.add_argument("--without-accounting",action="store_true")
    args=p.parse_args()
    pilot();source()
    if not args.pilots_and_source:
        cpu(R/"assignments",read("10-cpu"))
        fits()
        if not args.without_accounting:accounting()
