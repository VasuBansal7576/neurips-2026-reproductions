"""Independent oracle and CI check for the 21 declared workflow cases. No graph imports."""
import argparse
import json
import sys
from pathlib import Path

# Manually derived event words, columns are slot, version, guarded.
# A/B append that version. a/b return its historical receipt. - refuses.
# The first character after an 'after' cut's initial A is the first *recovery* action.
MODES = ("slot","version","guarded")
WORDS = {
    ("none","unchanged"):   ("A",   "A",   "A"),
    ("before","unchanged"): ("A",   "A",   "A"),
    ("after","unchanged"):  ("Aa",  "Aa",  "Aa"),
    ("before","old_first"): ("Aa",  "AB",  "-B"),
    ("before","new_first"): ("Bb",  "BA",  "B-"),
    ("after","old_first"):  ("Aaa", "AaB", "A-B"),
    ("after","new_first"):  ("Aaa", "ABa", "AB-"),
}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def equal(a,b,where):
    # Strict numeric types. In Python True == 1, but JSON booleans are not integers.
    require(json.dumps(a,sort_keys=True)==json.dumps(b,sort_keys=True),where)


def unique(pairs):
    require(len(pairs)==len(dict(pairs)),"duplicate key")
    return dict(pairs)


def load(path):
    return json.loads(Path(path).read_text(),object_pairs_hook=unique)


def audit(case):
    """Check evidence against a finite script and assess the observed effect ledger."""
    require(type(case) is dict and set(case)=={"mode","cut","order","logical","receiver"},"case schema")
    m,c,o=case["mode"],case["cut"],case["order"]
    require(m in MODES and (c,o) in WORDS,"unknown schedule")
    word=WORDS[c,o][MODES.index(m)]
    # Compile the hand-derived words into independent witness tables using indices,
    # with no calls to the workflow, receiver implementation or its transition code.
    active=2 if o!="unchanged" else 1
    skip=int(c=="after")
    instructions=[{"v":1,"after_attempt":0}]
    if active==2:
        instructions.append({"v":2,"after_attempt":skip})
    requests=([1]*skip)+{"unchanged":[1],"old_first":[1,2],"new_first":[2,1]}[o]
    effects=[]
    attempts=[]
    jobs=[]
    if c!="none":
        jobs.append(dict(phase="submit",code=87,attempts=skip,commits=skip,exit_at=c))
    require(len(requests)==len(word),"bad oracle")
    for ix,(op,v) in enumerate(zip(word,requests),1):
        current=1 if ix<=skip else active
        applied={"a":1,"b":2,"-":0}[op.lower()]
        receipt=0 if not applied else sum(s.isupper() for s in word[:word.index(op.upper())+1])
        status="rejected" if op=="-" else ("committed" if op.isupper() else "reused")
        if op.isupper():
            token="report" if m=="slot" else "report/"+str(v)
            effects.append(dict(id=receipt,v=applied,active=current,token=token))
        attempts.append(dict(id=ix,v=v,active=current,status=status,receipt=receipt))
        if ix>skip:
            phase="submit" if c=="none" else ("replace" if v==2 else "resume")
            jobs.append(dict(phase=phase,code=0,pending=["dispatch"] if phase=="resume" else [],
                             attempts=ix,commits=len(effects),
                             reply=dict(attempt=ix,request=v,status=status,receipt=receipt,applied=applied)))
    equal(case["receiver"],dict(instructions=instructions,effects=effects,attempts=attempts),"receiver mismatch")
    equal(case["logical"],jobs,"checkpoint or acknowledgment mismatch")
    ledger=case["receiver"]["effects"]
    delivered=[r["v"] for r in ledger]
    stale=sum(r["active"]!=r["v"] for r in ledger)
    wrong=sum(a["receipt"]>0 and delivered[a["receipt"]-1]!=a["v"] for a in case["receiver"]["attempts"])
    repeats=len(delivered)-len(set(delivered))
    last=delivered[-1] if delivered else 0
    missing=active not in delivered
    safe=not(stale or wrong or repeats or missing or last!=active)
    return dict(stale_writes=stale, wrong_receipts=wrong, repeats=repeats, missing_current=missing,
                final_current=last==active, safe=safe, commits=len(delivered))


def verify_all(cases):
    require(type(cases) is list and len(cases)==21,"expected 21 cases")
    outcomes=[audit(x) for x in cases]
    require({(r["mode"],r["cut"],r["order"]) for r in cases}==
            {(m,c,o) for m in MODES for c,o in WORDS},"missing or repeated case")
    return outcomes


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input",type=Path)
    parser.add_argument("--suite",action="store_true",help="verify all 21 cases including intentional failures")
    args=parser.parse_args()
    try:
        record=load(args.input)
        if args.suite:
            outcomes=verify_all(record["cases"])
            print(json.dumps(dict(validated=len(outcomes),unsafe=sum(not r["safe"] for r in outcomes))))
            return 0
        result=audit(record)
        print(json.dumps(result,sort_keys=True))
        return int(not result["safe"])
    except (ValueError,KeyError,IndexError,OSError,TypeError) as exc:
        print("Invalid input:",str(exc),file=sys.stderr)
        return 2


if __name__=="__main__":
    raise SystemExit(main())
