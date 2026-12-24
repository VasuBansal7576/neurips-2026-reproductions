from fractions import Fraction as F
from itertools import product
from copy import deepcopy
import csv,json
from solve import fixture,solve
from verify import verify,read

def check(cond):
    if not cond:
        raise AssertionError("audit failure")

def run():
    cfg=fixture()
    cert=solve(cfg)
    with open("results/certificate.json","w") as out:
        json.dump(cert,out,indent=2,sort_keys=True)
    winners=verify(cfg,read("results/certificate.json"))
    target=read("inputs/targets.json")
    measured={n:c["routes"] for n,c in cert.items()}
    check(measured==target["derived"])
    check(winners=={"Pe":["FFF"],"ET":["FJ"],"OW":["J"]})
    print("Exact matrix",measured,"gaps",{n:c["gap"] for n,c in cert.items()})
    lattice=list(product([F(i,10) for i in range(11)],repeat=2))
    cases=[("lattice",p,q,F(i,10)) for p,q in lattice for i in range(10)]
    for y in (F(3,5),F(18,25),F(1,2)):
        cases.extend(("probe",F(9,25),F(1,2),y+F(i,100000)) for i in (-1,0,1))
    for p,q in [(F(1,4),F(1,2)),(F(1,2),F(1,2)),(F(1,5),F(1,2))]:
        cases.extend(("probe",p+F(i,100000),q,F(1,2)) for i in (-1,0,1))
    count=tied=0
    with open("results/regions.csv","w") as f:
        w=csv.writer(f)
        w.writerow("group p q gamma Pe ET OW Pe_gap ET_gap OW_gap disjoint".split())
        for label,p,q,y in cases:
            c=dict(cfg,p=str(p),q=str(q),gamma=str(y))
            proof=solve(c)
            sets=verify(c,proof)
            disjoint=all(set(sets[a]).isdisjoint(sets[b]) for a,b in
                         (("Pe","ET"),("ET","OW"),("Pe","OW")))
            check(disjoint==(q<y and p<y*y and y*q<p<q))
            if label=="lattice":
                count+=disjoint
                tied+=any(len(s)>1 for s in sets.values())
            w.writerow([label,p,q,y]+["+".join(sets[n]) for n in ("Pe","ET","OW")]+
                       [proof[n]["gap"] for n in ("Pe","ET","OW")]+[int(disjoint)])
    print("1210 lattice points",count,"strictly distinct",tied,"any top tie; 18 probes")
    # All 4 pure assignments, including both bypassed choices.
    for name in cert:
        for a,b in product("FJ",repeat=2):
            z=deepcopy(cert)
            for state,action in zip(("s1","s2"),(a,b)):
                z[name]["policy"][state]={k:str(int(k==action)) for k in "FJ"}
            try:
                verify(cfg,z)
                ok=True
            except ValueError:
                ok=False
            check(ok==(("J" if a=="J" else "FJ" if b=="J" else "FFF") in winners[name]))
    tiedcfg=dict(cfg,p="1/4",q="1/2",gamma="1/2")
    z=solve(tiedcfg)
    for s in ("s1","s2"):
        z["Pe"]["policy"][s]={"F":"2/7","J":"5/7"}
    verify(tiedcfg,z)
    for path,value in [
        ("Pe.rows.s1.V","0"),("ET.rows.s2.residual","1/10"),("OW.gap","1"),
        ("Pe.rows.s2.Q.J","0"),("Pe.rows.s3.optimal",[]),("ET.routes.J","1"),
        ("OW.policy.s2",{"J":"2","F":"-1"}),("OW.policy.s2",{"F":"1","X":"0"}),
        ("Pe.policy.s1",{"J":"1/1000000","F":"999999/1000000"}),("OW.value",.36)]:
        z=deepcopy(cert)
        ref=z
        *prefix,key=path.split(".")
        for part in prefix:
            ref=ref[part]
        ref[key]=value
        try:
            verify(cfg,z)
        except ValueError:
            continue
        raise AssertionError(path)
    print("12 policy assignments, mixed tie, 10 adversarial certificates passed")
    return dict(claim_id=target["claim_id"],reported=target["derived"],measured=measured,
                reported_source="Organizer-derived exact fixture. Paper gives symbolic conditions.",
                tolerance=0,lattice_strict=count,lattice_ties=tied,winners=winners,
                verdict="verified",gaps={n:c["gap"] for n,c in cert.items()})
