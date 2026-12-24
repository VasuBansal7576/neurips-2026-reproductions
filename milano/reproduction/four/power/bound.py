"""Rational certificates of upper bounds with the published speed limit. Standard library only."""
import json,argparse,math
from fractions import Fraction as Q
from pathlib import Path
HERE=Path(__file__).resolve().parent
def need(q,w):
    if not q:raise ValueError(w)
def upper_sqrt(x):
    # A strict upper bound with nonnegative rational x. Verify both sides by squaring.
    m=10**12
    h=math.isqrt(x.numerator*m*m//x.denominator)
    need(Q(h*h,m*m)<=x<Q((h+1)**2,m*m),'root bracket')
    return Q(h+1,m)
def values():
    v=Q(30)
    common=Q('79.86')*(1+3*(v/120)**2)+Q('.5')*Q('.6')*Q('1.225')*Q('.05')*Q('.503')*v**3
    t=v**2/(2*Q('4.03')**2)
    # u=speed^2/(2 v0^2) in [0,t]. sqrt(1+u^2)-u <= 1, since 1+u^2 <= (1+u)^2.
    # 1+u^2-u is convex and at least .75, so its maximum is at an endpoint.
    return {'equation6':common+Q('88.63'),'release':common+Q('88.63')*upper_sqrt(max(1,1+t*t-t))}
def certify():
    table=json.loads((HERE/'table.json').read_bytes())['means']
    need(len(table)==12 and all(len(v)==2 and min(v)>0 for v in table.values()),'full powers')
    rows=[(k+' / '+z,v) for k,pair in table.items() for z,v in zip(('one','four'),pair)]
    cert={}
    for label,bound in values().items():
        exact=[key for key,v in rows if v>bound]
        reduced=[key for key,v in rows if v*Q('0.99')>bound]
        cert[label]=dict(rational=str(bound),upper_whole_watts=math.ceil(bound),above=exact,above_after_1pct_reduction=reduced,total=len(rows))
    return cert
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--create',action='store_true')
    args=p.parse_args();data=certify()
    target=HERE/'bounds.json'
    if args.create:
        with target.open('x') as h:json.dump(data,h,sort_keys=True,indent=2);h.write('\n')
    need(data==json.loads(target.read_bytes()),'certificate mismatch')
    for k,r in data.items():
        print(k,float(Q(r['rational'])),len(r['above']),'of',r['total'],'above,',len(r['above_after_1pct_reduction']),'after -1%')
