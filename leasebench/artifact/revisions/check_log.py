"""Audit a normalized external receiver ledger for a single versioned slot, without a prescribed schedule."""
import argparse
import json
from pathlib import Path
import sys


def need(condition,message):
    if not condition:
        raise ValueError(message)


def obj(row,fields):
    need(type(row) is dict and set(row)==set(fields.split()),"unexpected ledger fields")


def integer(n):
    return type(n) is int and n>=0


def audit_ledger(ledger):
    obj(ledger,"instructions attempts effects")
    instructions,attempts,effects=[ledger[k] for k in ("instructions","attempts","effects")]
    need(all(type(s) is list for s in (instructions,attempts,effects)) and instructions,"missing arrays")
    prev=0
    authority={}
    for row in instructions:
        obj(row,"v after_attempt")
        v,i=row["v"],row["after_attempt"]
        need(integer(v) and v>prev and integer(i) and i<=len(attempts) and
             (not authority or i>=max(authority)), "invalid instruction sequence")
        authority[i]=v
        prev=v
    need(0 in authority,"no initial instruction")
    history={}
    seen=set()
    issues=[]
    current=0
    for i,a in enumerate(attempts,1):
        obj(a,"id v active status receipt")
        current=authority.get(i-1,current)
        v,key,status=a["v"],a["receipt"],a["status"]
        need(all(integer(a[k]) for k in ("id","v","active","receipt")) and a["id"]==i
             and a["active"]==current and v>0,"attempt order or authority mismatch")
        if status=="rejected":
            need(key==0,"rejection references an effect")
            continue
        if status=="committed":
            need(key==len(history)+1 and key<=len(effects),"missing or reordered effect")
            effect=effects[key-1]
            obj(effect,"id v active token")
            need(all(integer(effect[k]) for k in ("id","v","active")) and
                 effect["id"]==key and effect["v"]==v and effect["active"]==current and
                 type(effect["token"]) is str and effect["token"],"inconsistent commit")
            if current!=v:
                issues.append([i,"stale_write"])
            if v in seen:
                issues.append([i,"repeat_version"])
            history[key]=v
            seen.add(v)
        else:
            need(status=="reused" and key in history,"unknown status or receipt")
            if history[key]!=v:
                issues.append([i,"wrong_receipt"])
    need(len(history)==len(effects),"orphan effect")
    latest=prev
    if latest not in seen:
        issues.append([0,"missing_current"])
    if history and history[len(history)]!=latest:
        issues.append([0,"wrong_final"])
    return dict(safe=not issues,latest=latest,final=history.get(len(history)),issues=issues)


def unique(pairs):
    need(len(dict(pairs))==len(pairs),"duplicate key")
    return dict(pairs)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("ledger",type=Path)
    args=p.parse_args()
    try:
        data=json.loads(args.ledger.read_text(),object_pairs_hook=unique)
        need(type(data) is dict,"expected a JSON object")
        result=audit_ledger(data.get("receiver",data))
    except (ValueError,OSError) as exc:
        print(str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return int(not result["safe"])


if __name__=="__main__":
    raise SystemExit(main())
