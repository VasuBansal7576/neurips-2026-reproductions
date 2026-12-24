"""Run the fixed factorial design. All expectations and contrasts are rational."""
import csv,json
from itertools import product
from dataclasses import replace,asdict
from statistics import mean
from fractions import Fraction as F
from leasebench import Case,Planner,forward,NAMES
from histories import expand

POLICIES=("ET","OW","occupancy","fast","eager","gate")

def grid():
    for H in (4,6):
        for b,L,h,d,dur,key,g in product((2,3,4),(2,H),(F(0),F(1,4),F(1,2)),
                (F(0),F(1,2),F(1)),(False,True),(False,True),(F(13,20),F(9,10))):
            yield Case(H,b,L,h,d,dur,key,g,H//2+1)

def check(cond,*info):
    if not cond:
        raise AssertionError(info)

def write(name,rows):
    with open("results/"+name+".csv","w") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def contrast(values):
    return dict(n=len(values),mean=mean(values),min=min(values),max=max(values),
                win=sum(x>0 for x in values),tie=values.count(0),loss=sum(x<0 for x in values))

def run():
    scores={}
    raw=[]
    shocks=[]
    paths=[]
    for i,c in enumerate(grid(),1):
        plan=Planner(c)
        scores[c]=r={}
        for name in POLICIES:
            v=r[name]=plan.score(name)
            policy=plan.policy(name)
            flow=forward(c,policy,plan)
            check(flow["metrics"]=={k:v[k] for k in NAMES[:6]},c,name,flow,v)
            check(v["ET_min"]<=v["ET"]<=v["ET_max"]<=r["ET"]["ET"],i,name)
            check(not c.key or not v["repeat"],i,name)
            if not c.d and c.L==c.H:
                check(v["ET"]==v["hit"],i,name)
            if c.h==F(1,4) and c.d==F(1,2) and c.B==3 and c.gamma==F(13,20):
                count,out=expand(c,policy)
                check(out==flow["metrics"],i,name)
                paths.append(dict(cell=i,policy=name,leaves=count,**out))
            raw.append(dict(cell=i,**asdict(c),policy=name,**v))
        if c.L==c.H:
            check(r["gate"]==r["eager"],i)
        if c.H==6:
            short=replace(c,H=4)
            replan=Planner(short)
            for name in ("gate","ET"):
                old,new=plan.policy(name),replan.policy(name)
                frozen=forward(short,old)
                adapted=forward(short,lambda t,s:old(t,s) if t<=2 else new(t,s))
                gain=adapted["ET"]-frozen["ET"]
                if name=="ET":
                    check(gain>=0,i)
                shocks.append(dict(cell=i,policy=name,gain=gain,
                    **{"frozen_"+k:x for k,x in frozen.items()},
                    **{"updated_"+k:x for k,x in adapted.items()}))
        if i%144==0:
            print("passed through cell",i,flush=True)
    check(len(scores)==864)
    for c,r in scores.items():
        if not c.h:
            check(r==scores[replace(c,durable=not c.durable)],c)
        if c.B<4:
            check(r["ET"]["ET"]<=scores[replace(c,B=c.B+1)]["ET"]["ET"],c)
        if c.key:
            check(r["ET"]["ET"]<=scores[replace(c,key=False)]["ET"]["ET"],c)
    write("grid",raw)
    write("deadline",shocks)
    write("paths",paths)
    summary={"cells":len(scores),"forward_checks":len(raw),"history_checks":len(paths),
             "leaves":sum(x["leaves"] for x in paths)}
    summary["means"]={name:{k:mean(r[name][k] for r in scores.values()) for k in NAMES}
                      for name in POLICIES}
    effects={}
    for name in POLICIES:
        for field in ("durable","key"):
            for k in ("ET","repeat"):
                effects[field+" on minus off "+name+" "+k]=contrast([
                    r[name][k]-scores[replace(c,**{field:False})][name][k]
                    for c,r in scores.items() if getattr(c,field)])
    for name in ("OW","occupancy"):
        for k in ("ET","ET_min","ET_max"):
            effects["durable regret "+name+" "+k]=contrast([
                r["ET"]["ET"]-r[name][k] for c,r in scores.items() if c.durable])
    for name in ("gate","ET"):
        effects["replan "+name]=contrast([x["gain"] for x in shocks if x["policy"]==name])
    for name in ("fast","eager","ET"):
        for k in ("ET","repeat","tokens"):
            effects["short gate minus "+name+" "+k]=contrast([
                r["gate"][k]-r[name][k] for c,r in scores.items() if c.L==2])
    summary["effects"]=effects
    groups=[]
    for H,Lkind,h,d,key,dur in product((4,6),("short","full"),(F(0),F(1,4),F(1,2)),
            (F(0),F(1,2),F(1)),(False,True),(False,True)):
        rows=[r for c,r in scores.items() if (c.H,c.L,c.h,c.d,c.key,c.durable)==
              (H,2 if Lkind=="short" else H,h,d,key,dur)]
        check(len(rows)==6)
        groups.append(dict(H=H,lease=Lkind,h=h,d=d,key=key,durable=dur,
                           **{name:mean(r[name]["ET"] for r in rows) for name in POLICIES}))
    write("groups",groups)
    print(json.dumps(summary,default=str,indent=2))
    return summary
