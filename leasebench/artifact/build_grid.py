"""Regenerate the browser's compact score table from this folder, offline."""
import json
from pathlib import Path
from itertools import product
from leasebench import Case,Planner,F,adaptive,forward

def compact(metrics):
    return [str(metrics[k]) for k in ("ET","hit","repeat","tokens")]

def build():
    grid={}
    for H in (4,6):
        for B,L,h,d,dur,key,g in product((2,3,4),(2,H),(F(0),F(1,4),F(1,2)),
                (F(0),F(1,2),F(1)),(False,True),(False,True),(F(13,20),F(9,10))):
            case=Case(H,B,L,h,d,dur,key,g,H//2+1)
            p=Planner(case)
            idx="|".join(str(v).lower() for v in vars(case).values())
            row=[len(grid)+1]
            for name in ("ET","OW","occupancy","fast","eager","gate"):
                row.append(compact(p.score(name)))
            row.append(compact(forward(case,adaptive(case,h),p)["metrics"]))
            grid[idx]=row
    Path("grid.js").write_text("const example="+Path("events.json").read_text()+
                               ";\nconst grid="+json.dumps(grid,separators=(",",":"))+";\n")
    print("Wrote",len(grid),"conditions")
if __name__=="__main__":
    build()
