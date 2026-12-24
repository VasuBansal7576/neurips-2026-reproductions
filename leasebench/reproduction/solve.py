"""Backward induction on the explicit graph, eliminating absorbing tails exactly."""
from fractions import Fraction as F
import json
from pathlib import Path
from functools import lru_cache

def fixture():
    return json.loads(Path(__file__).with_name("inputs").joinpath("fixture.json").read_text())

def solve(cfg):
    p,q,g = (F(cfg[k]) for k in ("p","q","gamma"))
    if not (0 <= p <= 1 and 0 <= q <= 1 and 0 <= g < 1):
        raise ValueError("invalid probability or discount")
    symbols = {"p":p,"q":q,"1-p":1-p,"1-q":1-q,"1":F(1)}
    edges = cfg["edges"]
    cert = {}
    for obj in ("Pe","ET","OW"):
        k = 3 if obj=="Pe" else cfg["K"]
        def continuation(t,n,v):
            if obj=="Pe":
                return (1-g)*int(n=="g") + g*v
            if obj=="ET":
                return int(n=="g") if t==k else v
            return F(1) if n=="g" else g*v

        @lru_cache(None)
        def backup(t,s,route):
            if t==k or s in ("g","T"):
                # At t=k, ET's payoff has already been collected.
                return (F(s=="g" and (obj=="Pe" or (obj=="ET" and t<k))),{})
            qs = {}
            for a,dist in edges[s].items():
                qs[a] = sum(symbols[r]*continuation(t+1,n,backup(t+1,n,route)[0])
                            for n,r in dist.items())
            return (qs[route[t]] if t<len(route) else max(qs.values())), qs

        rows = {}
        policy = {}
        for t,s in enumerate(("s1","s2","s3")[:k]):
            v,qs = backup(t,s,"")
            best = sorted(a for a in qs if qs[a]==v)
            rows[s] = dict(V=str(v),Q={a:str(x) for a,x in qs.items()},
                           optimal=best,residual=str(v-max(qs.values())))
            policy[s] = {a:str(int(a==best[0])) for a in qs}
        routes = {r:str(backup(0,"s1",r)[0]) for r in ("J","FJ","FFF")}
        ranking = sorted(map(F,routes.values()),reverse=True)
        cert[obj] = dict(rows=rows,policy=policy,routes=routes,
                         gap=str(ranking[0]-ranking[1]),value=str(ranking[0]))
    return cert

if __name__=="__main__":
    print(json.dumps(solve(fixture()),indent=2,sort_keys=True))
