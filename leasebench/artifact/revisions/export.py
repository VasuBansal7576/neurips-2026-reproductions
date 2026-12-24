"""Write observed, validated fixtures and a file:// compatible browser view."""
import json
from pathlib import Path
from audit import load,verify_all

root=Path(__file__).resolve().parent
cases=load(root/"results.json")["cases"]
scores=verify_all(cases)
(root/"fixtures").mkdir(exist_ok=True)
for case,score in zip(cases,scores):
    name="_".join(case[x] for x in ("cut","order","mode"))
    (root/"fixtures"/(name+".json")).write_text(json.dumps(case,sort_keys=True,indent=2)+"\n")
(root/"cases.js").write_text("const revisionCases="+json.dumps([dict(**r,score=s)
    for r,s in zip(cases,scores)],sort_keys=True,separators=(",",":"))+";\n")
for mode in ("slot","version","guarded"):
    rows=[s for r,s in zip(cases,scores) if r["mode"]==mode and r["order"]!="unchanged"]
    print(mode,len(rows),{k:sum(s[k] for s in rows) for k in rows[0]})
