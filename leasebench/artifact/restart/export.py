"""Build the offline browser table and two CLI fixtures solely from recorded outcomes."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
rows=[]
for r in json.loads((root/"result.json").read_text())["cases"]:
    first,last=r["runs"][0],r["runs"][-1]
    events=last["messages"][-1]["events"]
    logical=sum(e["accepted"] for e in events)
    restart=last["messages"][0].get("recovered_after")
    rows.append(dict(policy=r["policy"],protected=r["protected"],cut=r["cut"],
                     accepted=logical,handoff=r["handoff"],restart=restart,
                     at_exit=None if restart is None else len(first["effects"]),
                     attempts=len(last["attempts"]),commits=len(last["effects"]),
                     receipts=[x["receipt"] for x in last["attempts"]]))
    if r["policy"]=="gate" and r["cut"]=="after_commit":
        name="protected" if r["protected"] else "duplicate"
        data={"logical":{"request":"report-v1","handoff":4,"accepted":bool(logical)},
              "ledger":{k:last[k] for k in ("attempts","effects")}}
        (root/(name+".json")).write_text(json.dumps(data,indent=2,sort_keys=True)+"\n")
(root/"cases.js").write_text("const restartCases="+json.dumps(rows,separators=(",",":"))+";\n")
