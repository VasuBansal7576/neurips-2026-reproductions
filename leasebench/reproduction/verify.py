"""Untrusted certificate checker for the fixed graph. No solver import or floats."""
import json, sys
from fractions import Fraction as R
from pathlib import Path

def require(x,msg):
    if not x:
        raise ValueError(msg)

def rational(x):
    require(isinstance(x,str) and len(x)<=128,"expected rational string")
    return R(x)

def unique(pairs):
    d=dict(pairs)
    require(len(pairs)==len(d),"duplicate key")
    return d

def read(path):
    return json.loads(Path(path).read_text(),object_pairs_hook=unique)

def verify(cfg,cert):
    p,q,y=[rational(cfg[t]) for t in ("p","q","gamma")]
    require(0<=p<=1 and 0<=q<=1 and 0<=y<1,"domain")
    require({k:v for k,v in cfg.items() if k not in ("p","q","gamma")}==dict(
        K=2,start="s1",goal="g",failure="T",clock="after transition",
        edges={"s1":{"J":{"g":"p","T":"1-p"},"F":{"s2":"1"}},
               "s2":{"J":{"g":"q","T":"1-q"},"F":{"s3":"1"}},
               "s3":{"F":{"g":"1"}},"g":{"stay":{"g":"1"}},"T":{"stay":{"T":"1"}}}),
        "outside verified fixture family")
    require(set(cert)=={"Pe","ET","OW"},"objectives")
    sets={}
    for name,c in cert.items():
        require(set(c)=={"rows","routes","gap","policy","value"},"fields")
        # Independent distribution of first entry: successful mass at ticks 1,2,3.
        # g absorbs. ET counts all mass through 2. Pe integrates the geometric tail.
        scores={"J":p,"FJ":q if name=="ET" else y*q,"FFF":y*y if name=="Pe" else R(0)}
        require({a:rational(b) for a,b in c["routes"].items()}==scores,"path score")
        hi,runner,_=sorted(scores.values(),reverse=True)
        require(rational(c["value"])==hi and rational(c["gap"])==hi-runner,"value/gap")
        sets[name]=sorted(a for a,v in scores.items() if v==hi)
        pi=c["policy"]
        rows=c["rows"]
        states={"s1","s2","s3"} if name=="Pe" else {"s1","s2"}
        require(set(pi)==set(rows)==states,"state coverage")
        V={s:rational(rows[s]["V"]) for s in states}
        require(V["s1"]==hi,"start value")
        d=R(1) if name=="ET" else y
        rhs={"s1":{"F":d*V["s2"],"J":p},"s2":{"F":y*V.get("s3",0),"J":q},
             "s3":{"F":R(1)}}
        for s in states:
            r=rows[s]
            require(set(r)=={"V","Q","optimal","residual"},"row fields")
            require({a:rational(z) for a,z in r["Q"].items()}==rhs[s],"Bellman Q")
            require(rational(r["residual"])==V[s]-max(rhs[s].values())==0,"Bellman residual")
            require(r["optimal"]==sorted(a for a,z in rhs[s].items() if z==V[s]),"argmax")
            require(set(pi[s])==set(rhs[s]),"illegal or missing action")
            weights=list(map(rational,pi[s].values()))
            require(min(weights)>=0 and sum(weights)==1,"simplex")
        a,b=rational(pi["s1"]["J"]),rational(pi["s2"]["J"])
        mass={"J":a,"FJ":(1-a)*b,"FFF":(1-a)*(1-b)}
        require(sum(mass[t]*scores[t] for t in mass)==hi,"suboptimal policy")
    return sets

if __name__=="__main__":
    print(verify(read(sys.argv[1]),read(sys.argv[2])))
