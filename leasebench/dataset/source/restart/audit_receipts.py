"""Check one logical request against a receiver's exported transaction ledger."""
import argparse
import json
from pathlib import Path


def audit(logical, ledger):
    """Times are positive logical ticks. A receipt is valid through expires inclusive."""
    def need(x, why):
        if not x:
            raise ValueError(why)

    def number(n):
        return type(n) is int and n > 0

    need(type(logical) is dict and set(logical)=={"request","handoff","accepted"}, "logical fields")
    request=logical["request"]
    need(type(request) is str and request.strip() and number(logical["handoff"])
         and type(logical["accepted"]) is bool, "logical types")
    need(type(ledger) is dict and set(ledger)=={"attempts","effects"}, "ledger fields")
    for field in ledger:
        need(type(ledger[field]) is list, "ledger must contain arrays")
    effects={}
    ids=set()
    writers=set()
    for row in ledger["effects"]:
        need(type(row) is dict and set(row)=={"id","request","tick","expires"}, "effect fields")
        need(row["request"]==request and number(row["id"]) and number(row["tick"])
             and number(row["expires"]) and row["tick"]<=row["expires"], "effect types or scope")
        need(row["id"] not in effects, "duplicate effect ID")
        effects[row["id"]]=row
    for row in ledger["attempts"]:
        need(type(row) is dict and set(row)=={"id","request","receipt","inserted"}, "attempt fields")
        need(row["request"]==request and number(row["id"]) and number(row["receipt"])
             and type(row["inserted"]) is int and row["inserted"] in (0,1), "attempt types or scope")
        need(row["id"] not in ids and row["receipt"] in effects, "duplicate attempt or unknown receipt")
        ids.add(row["id"])
        if row["inserted"]:
            need(row["receipt"] not in writers, "multiple writers for same receipt")
            writers.add(row["receipt"])
    need(writers==set(effects), "effect without creating attempt")
    handoff=logical["handoff"]
    live=[k for k,v in effects.items() if v["tick"]<=handoff<=v["expires"]]
    return dict(attempts=len(ids), commits=len(effects), duplicate=len(effects)>1,
                reused=len(ids)-len(effects), acknowledgment_mismatch=logical["accepted"]!=bool(effects),
                valid_at_handoff=bool(live), live_receipts=sorted(live))


def unique(items):
    if len(items)!=len(dict(items)):
        raise ValueError("duplicate key")
    return dict(items)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path)
    args=p.parse_args()
    data=json.loads(args.file.read_text(),object_pairs_hook=unique)
    if not isinstance(data,dict) or set(data)!={"logical","ledger"}:
        raise ValueError("expected logical and ledger")
    result=audit(**data)
    print(json.dumps(result,sort_keys=True))
    return int(result["duplicate"] or result["acknowledgment_mismatch"] or not result["valid_at_handoff"])


if __name__=="__main__":
    raise SystemExit(main())
