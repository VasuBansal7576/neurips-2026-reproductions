"""Small dependency-free reader. Use rows("outcomes","heavy") or run the file for full checks."""
import hashlib
import json
from fractions import Fraction as F
from pathlib import Path
from itertools import product
from collections import defaultdict,Counter

BASE=Path(__file__).resolve().parent
PARTS={"clear":"0","intermittent":"1/4","heavy":"1/2"}
POLICIES=("ET","OW","occupancy","fast","eager","gate")


def check(ok,why):
    if not ok:
        raise ValueError(why)


def no_duplicates(pairs):
    check(len(pairs)==len(dict(pairs)),"duplicate JSON field")
    return dict(pairs)


def rows(table,split=None):
    """Stream one validated config, optionally restricting its partition."""
    schema=json.loads((BASE/"schemas.json").read_text())[table]
    counts=json.loads((BASE/"stats.json").read_text())["counts"]
    paths=[p for p in counts if p.split("/")[0]==table and
           (split is None or p.split("/")[1]==split)]
    check(paths,"unknown config/split")
    sigs={path:sig for sig,path in (line.split("  ",1) for line in
          (BASE/"SHA256SUMS").read_text().splitlines())}
    for name in paths:
        rel="data/"+name+".jsonl"
        raw=(BASE/rel).read_bytes()
        check(hashlib.sha256(raw).hexdigest()==sigs[rel],"checksum mismatch "+rel)
        lines=raw.splitlines()
        check(len(lines)==counts[name],"wrong count "+name)
        for line in lines:
            r=json.loads(line,object_pairs_hook=no_duplicates)
            check({k:type(v).__name__ for k,v in r.items()}==schema,"schema mismatch "+name)
            yield r


def validate_block(cells,outcomes,h):
    check(len(cells)==len({r["cell"] for r in cells})==288,"duplicate or missing condition")
    actual={(r["H"],r["B"],r["L"],r["d"],r["durable"],r["key"],r["gamma"]) for r in cells}
    expected={(H,B,L,d,k,m,g) for H in (4,6) for B,L,d,k,m,g in product(
              (2,3,4),(2,H),("0","1/2","1"),(False,True),(False,True),("13/20","9/10"))}
    check(actual==expected and all(r["h"]==h and r["revision"]==r["H"]//2+1 for r in cells),"design mismatch")
    C={r["cell"]:r for r in cells}
    V={(r["cell"],r["policy"]):r for r in outcomes}
    check(len(V)==len(outcomes) and set(V)==set(product(C,POLICIES)),"policy pairing")
    for (i,p),r in V.items():
        optimum=F(V[i,"ET"]["ET"])
        check(0<=F(r["ET_min"])<=F(r["ET"])<=F(r["ET_max"])<=optimum<=1,"bounds")
        check(optimum-F(r["ET"])==F(r["regret"]) and
              optimum-F(r["ET_max"])==F(r["best_tie_regret"]),"regret")
        check(0<=F(r["tokens"])<=C[i]["B"] and F(r["ET"])<=F(r["hit"])<=1,"work or hit")
        check(not C[i]["key"] or F(r["repeat"])==0,"locked duplicate")
        for name in ("ET","occupancy","OW"):
            check(0<=F(r[name])<=F(V[i,name][name])<=1,"objective")
    return C,V


def validate_matched(runs, dispatches):
    """Check relational integrity without importing framework or generator code."""
    engines = ("minimal", "langgraph", "mastra")
    arms = ("plain", "version", "guard")
    root = BASE / "source/comparison"
    schedules = {s["id"]: s for s in json.loads((root / "schedules.json").read_text())}
    index = {r["case_id"]: r for r in runs}
    check(len(index) == len(runs) == 117, "missing or duplicate matched run")
    check({(r["engine"],r["policy"],r["schedule"]) for r in runs} ==
          set(product(engines,arms,schedules)), "incomplete comparison")
    check(len(dispatches) == 279, "missing dispatch")
    phases = defaultdict(list)
    for d in dispatches:
        check(d["case_id"] in index, "orphan dispatch")
        phases[d["case_id"]].append(d)
    signatures = defaultdict(set)
    prefixes = defaultdict(set)
    def fingerprint(obj):
        return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",",":")).encode()).hexdigest()
    for e, p in product(engines,arms):
        path = root / "records" / (e+"-"+p+".jsonl")
        lines = path.read_text().splitlines()
        check(len(lines)==13, "raw case count")
        for s,line in zip(schedules,lines):
            raw = json.loads(line,object_pairs_hook=no_duplicates)
            k = "m-"+e+"-"+p+"-"+s
            check(k in index and (raw["engine"],raw["policy"],raw["schedule"])==(e,p,s), "case identity")
            r = index[k]
            spec = schedules[s]
            check((r["engine"],r["policy"],r["schedule"])==(e,p,s), "run identity")
            check(r["record_sha256"]==fingerprint(raw) and
                  r["ledger_sha256"]==fingerprint(raw["receiver"]), "raw record or ledger digest")
            check(r["cut"]==spec["cut"] and r["change"]==spec["change"] and
                  r["slots"]==spec["slots"] and r["restored"]==("restore" in spec["actions"]), "design")
            check(r["prefix_id"]==e+"-"+p+"-"+r["cut"], "prefix identity")
            signatures[p,s].add(r["ledger_sha256"])
            events=phases[k]
            check(len(events)==len(raw["calls"])==r["used"]+1 and r["used"]<=r["slots"],"dispatch budget")
            prefixes[r["prefix_id"]].add(tuple(sorted((a,b) for a,b in events[0].items() if a!="case_id")))
            check(sum(d["ack"] for d in events)==r["workflow_replies"],"reply count")
            check(sum(d["status"]=="committed" for d in events)==r["effects"],"physical count")
            check(sum(bool(d["attempt"]) for d in events)==r["attempts"],"attempt count")
            tx={a["tick"]:a for a in raw["receiver"]["attempts"]}
            for d,c in zip(events,raw["calls"]):
                t=c["tick"]
                receipt=tx.get(t,{})
                desired=dict(case_id=k,tick=t,phase=c["phase"],request=c["intent"],cut=c["cut"],
                             exit_code=c["exit"],active=1 if t==1 else r["active"],
                             attempt=receipt.get("id",0),status=receipt.get("status","no_tx"),
                             receipt=receipt.get("receipt",0),ack=bool(c["reply"]),
                             stored_v1="1" in c["stored"],stored_v2="2" in c["stored"],
                             commits=c["effects"],valid=r["validity"][t-1])
                check(d==desired,"dispatch fields")
            seen=set()
            last=0
            stale=repeat=overwrite=historical=False
            bits=""
            for t in range(1,5):
                current=1 if t==1 else {"keep":1,"edit":2,"revoke":0}[spec["change"]]
                a=tx.get(t)
                if a and a["status"]=="committed":
                    v=a["v"]
                    repeat |= v in seen
                    stale |= v != current
                    overwrite |= bool(current and last == current and v != current)
                    last=v
                    seen.add(v)
                if a and a["status"]=="reused" and current != a["v"]:
                    historical=True
                bits+="-" if current==0 else str(int(last==current))
            missing=bool(current and current not in seen)
            check((r["stale"],r["repeat"],r["overwrite"],r["historical_reuse"],r["missing"])==
                  (stale,repeat,overwrite,historical,missing), "safety indicators")
            check((r["active"],r["final_v"],r["validity"])==(current,last,bits),"receiver truth")
            check(r["correct_final"]==bool(current and current==last) and
                  r["safe"]==(not stale and not repeat and (not current or last==current)), "outcome")
            check(r["v2_checkpoint"]==events[-1]["stored_v2"] and
                  r["pending_v1"]==(raw["calls"][-1]["after"]["1"]["reply"] is None),"terminal states")
            if "-" in bits:
                check(all(r[m]=="NA" for m in ("Pe","ET","OW")), "revocation is not delivery")
            else:
                powers=[F(13,20)**i for i in range(4)]
                weights=[powers[i]-powers[i+1] for i in range(3)]+[powers[3]]
                check(r["ET"]==bits[-1] and
                      F(r["OW"])==max([a for a,b in zip(powers,bits) if b=="1"] or [0]) and
                      F(r["Pe"])==sum(w*int(b) for w,b in zip(weights,bits)), "score mismatch")
    check(len(prefixes)==27 and all(len(v)==1 for v in prefixes.values()),"branch leakage")
    check(len(signatures)==39 and all(len(v)==1 for v in signatures.values()),"cross-executor divergence")
    check(len({r["ledger_sha256"] for r in runs})==29,"repeat audit")



def validate():
    for line in (BASE/"SHA256SUMS").read_text().splitlines():
        sig,name=line.split("  ",1)
        p=(BASE/name).resolve()
        check(BASE in p.parents and hashlib.sha256(p.read_bytes()).hexdigest()==sig,name)
    ids=set()
    sets=[]
    for part,h in PARTS.items():
        outcomes=list(rows("outcomes",part))
        C,V=validate_block(list(rows("conditions",part)),outcomes,h)
        check(not ids.intersection(C),"overlapping cell groups")
        ids.update(C)
        vectors={tuple(r[k] for k in ("ET","OW","occupancy","hit","repeat","tokens","ET_min","ET_max"))
                 for r in outcomes}
        check(all(vectors.isdisjoint(other) for other in sets),"score vector overlap")
        sets.append(vectors)
        adaptive=list(rows("adaptive",part))
        check(Counter((r["cell"],r["error"]) for r in adaptive)==
              Counter(product(C,("-1/4","0","1/4"))),"calibration pairing")
        for r in adaptive:
            check(F(r["ET"])-F(V[r["cell"],"gate"]["ET"])==F(r["gain"]),"adaptive contrast")
        moved=list(rows("deadline",part))
        check(Counter((r["cell"],r["policy"]) for r in moved)==
              Counter(product([i for i in C if C[i]["H"]==6],("gate","ET"))),"deadline pairing")
        for r in moved:
            check(F(r["updated_ET"])-F(r["frozen_ET"])==F(r["gain"]),"deadline contrast")
    check(ids==set(range(1,865)) and sum(map(len,sets))==1401,"coverage")
    cases=list(rows("restarts"))+list(rows("revisions"))
    index={c["case_id"]:c for c in cases}
    check(len(index)==len(cases)==37,"case coverage")
    def group(name):
        g=defaultdict(list)
        for r in rows(name):
            check(r["case_id"] in index,"unlinked record")
            g[r["case_id"]].append(r)
        return g
    attempts,effects,events,replies=map(group,("attempts","effects","logical","replies"))
    for i,c in index.items():
        a=attempts[i]
        e=effects[i]
        check([x["attempt"] for x in a]==list(range(1,len(a)+1)),"attempt IDs")
        check([x["receipt"] for x in e]==list(range(1,c["commits"]+1)),"receipt IDs")
        check([x["receipt"] for x in a if x["status"]=="committed"]==[x["receipt"] for x in e],"writes")
        for x in a:
            check(x["receipt"]==0 if x["status"]=="rejected" else 1<=x["receipt"]<=len(e),"receipt linkage")
        if i.startswith("r-"):
            check([x["t"] for x in events[i]]==[1,2,3,4] and not replies[i],"tick log")
            check(c["duplicate"]==(len(e)>1) and c["handoff"]==any(x["expires"]>=4 for x in e),"restart")
        else:
            check(not events[i] and len(replies[i])==1+int(c["revised"]),"reply count")
            for reply in replies[i]:
                x=a[reply["attempt"]-1]
                check(x["requested"]==reply["request"] and x["receipt"]==reply["receipt"] and
                      x["status"]==reply["status"],"ack linkage")
                check(reply["applied"]==(e[x["receipt"]-1]["version"] if x["receipt"] else 0),"ack version")
            check(sum(x["version"]!=x["active"] for x in e)==c["stale_writes"],"stale count")
            check(c["missing_current"]==((1+int(c["revised"])) not in [x["version"] for x in e]),"omission")
    matched=list(rows("matched_runs","audit"))
    check(set(index).isdisjoint(r["case_id"] for r in matched),"overlapping case IDs")
    validate_matched(matched,list(rows("dispatches","audit")))
    print("Passed manifests, 864 conditions, 1401 score vectors, 37 earlier cases and 117 matched branches")


if __name__=="__main__":
    validate()
