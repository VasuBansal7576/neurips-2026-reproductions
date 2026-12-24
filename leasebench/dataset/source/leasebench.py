"""LeaseBench: exact, offline scheduler diagnostics. Python 3.9+ stdlib."""
from dataclasses import dataclass, asdict, replace
from fractions import Fraction as F
from functools import lru_cache
from typing import NamedTuple
from collections import defaultdict
import argparse,json

@dataclass(frozen=True)
class Case:
    H:int=6
    B:int=3
    L:int=2
    h:F=F(1,4)
    d:F=F(1,2)
    durable:bool=True
    key:bool=True
    gamma:F=F(13,20)
    revision:int=4

    def __post_init__(self):
        if not all(type(x) is int and 1<=x<=24 for x in (self.H,self.B,self.L,self.revision)):
            raise ValueError("H, B, L and revision must be integers in [1,24]")
        if not all(isinstance(x,F) and 0<=x<=1 for x in (self.h,self.d,self.gamma)):
            raise ValueError("h, d, gamma must be rational probabilities")
        if type(self.key)!=bool or type(self.durable)!=bool:
            raise ValueError("use JSON booleans")

    @classmethod
    def load(cls,data):
        if set(data)!=set(cls.__annotations__):
            raise ValueError("supply exactly the Case fields")
        return cls(**{k:F(v) if k in ('h','d','gamma') and isinstance(v,str) else v
                      for k,v in data.items()})

class State(NamedTuple):
    budget:int
    ready:bool=False
    life:int=0
    accepted:bool=False
    hit:bool=False
    repeat:bool=False

def legal(c,s):
    if not s.budget:
        return ["wait"]
    return ["wait"]+([] if s.ready else ["collect"])+([] if c.key and s.accepted else ["send"])

def rule(name,c,t,s):
    if name not in ("fast","eager","gate"):
        raise ValueError("unknown rule")
    if s.life or "send" not in legal(c,s):
        return "wait"
    if name!="fast" and not s.ready and s.budget>=2 and t<c.H:
        return "collect"
    if name=="gate" and t+c.L<=c.H:
        return "wait"
    return "send"

def shocks(c,t,s):
    # Integer masses sum to h.denominator * d.denominator at every tick.
    D,A=c.d.denominator,c.h.denominator
    rev=c.d.numerator if t==c.revision else 0
    for weight,x in ((D-rev,s),(rev,State(s.budget,False,0,False,s.hit,s.repeat))):
        if weight:
            if c.h:
                yield weight*c.h.numerator,True,x if c.durable else x._replace(ready=False)
            if c.h<1:
                yield weight*(A-c.h.numerator),False,x

def transition(c,s,a):
    # Each tuple is integer mass out of 10, next state, valid now, first hit now.
    if a not in legal(c,s):
        raise ValueError("illegal action "+str(a))
    p=(9 if s.ready else 5) if a=="send" else 0
    for w,ok in ((p,True),(10-p,False)):
        if not w:
            continue
        lease=c.L if ok else s.life
        yield w,State(s.budget-(a!="wait"), a=="collect" or (a=="wait" and s.ready),
                      max(0,lease-1),s.accepted or ok,s.hit or ok,
                      s.repeat or (s.accepted and ok)),bool(lease),ok and not s.hit

NAMES=("ET","OW","occupancy","hit","repeat","tokens","ET_min","ET_max")
def weighted(branches):
    out=[0]*len(NAMES)
    for p,v in branches:
        for i,x in enumerate(v):
            out[i]+=p*x
    return tuple(out)

class Planner:
    """Integer Bellman recursion. At t all action returns use the same denominator."""
    def __init__(self,c):
        self.c=c
        self.base=c.d.denominator*c.h.denominator*10
        self.weights={i:c.gamma.numerator**(i-1)*c.gamma.denominator**(c.H-i)
                      for i in range(1,c.H+1)}
        self.den=(1,self.weights[1],sum(self.weights.values()),1,1,1,1,1)
        self.value=lru_cache(None)(self._value)
        self.choices=lru_cache(None)(self._choices)
        self.action=lru_cache(None)(self._action)

    def _action(self,name,t,s,a):
        branches=[]
        for w,n,live,first in transition(self.c,s,a):
            mass=self.base**(self.c.H-t)
            final=t==self.c.H
            v=list((0,)*8 if final else self.value(name,t+1,n))
            v[1]+=mass*self.weights[t]*first
            v[2]+=mass*self.weights[t]*live
            v[5]+=mass*(a!="wait")
            if final:
                v[0]=v[6]=v[7]=int(live)
                v[3],v[4]=int(n.hit),int(n.repeat)
            branches.append((w,v))
        return weighted(branches)

    def _choices(self,name,t,s):
        if name not in NAMES[:3]:
            a=rule(name,self.c,t,s)
            return a,self.action(name,t,s,a)
        idx=NAMES.index(name)
        options={a:self.action(name,t,s,a) for a in legal(self.c,s)}
        best=max(v[idx] for v in options.values())
        ties=[a for a in options if options[a][idx]==best]
        a=min(ties,key=lambda x:options[x][5])
        return a,options[a][:6]+(min(options[b][6] for b in ties),max(options[b][7] for b in ties))

    def _value(self,name,t,s):
        return weighted((p,self.action(name,t,x,"wait") if blocked else self.choices(name,t,x)[1])
                        for p,blocked,x in shocks(self.c,t,s))

    def policy(self,name):
        return lambda t,s:self.choices(name,t,s)[0]

    def score(self,name):
        return {k:F(v,self.base**self.c.H*d) for k,v,d in
                zip(NAMES,self.value(name,1,State(self.c.B)),self.den)}

    def q(self,t,s):
        return {a:F(self.action("ET",t,s,a)[0],10*self.base**(self.c.H-t))
                for a in legal(self.c,s)}

def forward(c,policy,oracle=None):
    """Forward flow, also useful for testing custom callbacks. No stochastic sampling."""
    dist={State(c.B):1}
    out=[0]*6
    base=10*c.h.denominator*c.d.denominator
    mistakes=[]
    for t in range(1,c.H+1):
        after=defaultdict(int)
        for s,mass in dist.items():
            for w,blocked,x in shocks(c,t,s):
                a="wait" if blocked else policy(t,x)
                if oracle and not blocked:
                    q=oracle.q(t,x)
                    loss=max(q.values())-q[a]
                    if loss:
                        reach=F(mass*w*10,base**t)
                        mistakes.append(dict(t=t,state=x._asdict(),chosen=a,Q=q,
                                             reach=reach,weighted_loss=reach*loss))
                for r,n,valid,first in transition(c,x,a):
                    prob=mass*w*r
                    after[n]+=prob
                    scaled=prob*base**(c.H-t)
                    out[1]+=scaled*first*c.gamma**(t-1)
                    out[2]+=scaled*valid*c.gamma**(t-1)
                    out[5]+=scaled*(a!="wait")
                    if t==c.H:
                        out[0]+=prob*valid
                        out[3]+=prob*n.hit
                        out[4]+=prob*n.repeat
        dist=after
        if sum(dist.values())!=base**t:
            raise ArithmeticError("probability mass")
    out[2]/=sum(c.gamma**i for i in range(c.H))
    metrics={k:F(v,base**c.H) for k,v in zip(NAMES,out)}
    if oracle:
        regret=oracle.score("ET")["ET"]-metrics["ET"]
        if sum(m["weighted_loss"] for m in mistakes)!=regret:
            raise ArithmeticError("performance difference")
        return dict(metrics=metrics,regret=regret,
                    decisions=sorted(mistakes,key=lambda x:-x["weighted_loss"]))
    return metrics

def replay(c,events):
    """Validate a realized event log and price one-step deviations, not causal attribution."""
    if not isinstance(events,list) or len(events)!=c.H:
        raise ValueError("one event per tick required")
    plan=Planner(c)
    s=State(c.B)
    rows=[]
    for t,row in enumerate(events,1):
        if set(row)!={"t","revision","blocked","action","accepted"} or type(row["t"])!=int or row["t"]!=t:
            raise ValueError("invalid tick or fields")
        rev,blocked,ok=[row[k] for k in ("revision","blocked","accepted")]
        if any(type(x)!=bool for x in (rev,blocked,ok)):
            raise ValueError("event flags must be boolean")
        if (rev and (t!=c.revision or not c.d)) or (t==c.revision and c.d==1 and not rev):
            raise ValueError("impossible revision")
        if (blocked and not c.h) or (not blocked and c.h==1):
            raise ValueError("impossible interruption")
        if rev:
            s=State(s.budget,False,0,False,s.hit,s.repeat)
        if blocked and not c.durable:
            s=s._replace(ready=False)
        a=row["action"]
        if (blocked and a!="wait") or a not in legal(c,s) or (ok and a!="send"):
            raise ValueError("impossible action or acceptance at "+str(t))
        q={"wait":plan.q(t,s)["wait"]} if blocked else plan.q(t,s)
        n,valid,first=next((n,v,f) for _,n,v,f in transition(c,s,a)
                           if (v and n.life==c.L-1 and a=="send")==ok)
        rows.append(dict(t=t,before=s._asdict(),Q=q,chosen=a,loss=max(q.values())-q[a],
                         valid=valid,first=first,repeat=n.repeat))
        s=n
    return dict(ticks=rows,ET=int(rows[-1]["valid"]),hit=s.hit,repeat=s.repeat,
                tokens=c.B-s.budget)

def load_json(path):
    def strict(pairs):
        if len(pairs)!=len(dict(pairs)):
            raise ValueError("duplicate key")
        return dict(pairs)
    with open(path) as f:
        return json.load(f,object_pairs_hook=strict)

def adaptive(c,estimate):
    """Gate plus a two-tick comparison. Estimate the next tick's block probability."""
    if not 0<=estimate<=1:
        raise ValueError("invalid estimate")
    def choose(t,s):
        base=rule("gate",c,t,s)
        if (base=="collect" and t==c.H-1 and c.L>=2 and
                (c.revision<=t or c.revision>c.H or not c.d) and estimate>F(3,13)):
            return "send"
        return base
    return choose

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("case")
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--trace")
    group.add_argument("--policy",choices=(*NAMES[:3],"fast","eager","gate","adaptive"),default="eager")
    args=parser.parse_args()
    case=Case.load(load_json(args.case))
    planner=Planner(case)
    result=replay(case,load_json(args.trace)) if args.trace else forward(case,adaptive(case,case.h) if args.policy=="adaptive" else planner.policy(args.policy),planner)
    print(json.dumps(result,default=str,indent=2))

