"""Conditional five-decimal compatibility via integer arithmetic. No inferred histories."""
from fractions import Fraction as F
from math import isqrt,ceil,floor
from decimal import Decimal,localcontext
import argparse,json
from moments import NAMES,UNITS,HERE,scale,recover,candidates,need
HALF=F(1,2_000_000)

def squares(panel,key,n,t):
    # Sum of squared observations in units of 10^-10. Work only on the
    # nominal affine map from the raw tick mark and text baselines.
    _,_,_,intercept,S=scale(panel)
    c=panel['cells'][key];M=intercept+S*F(t,n*UNITS)
    h1=F(c['upper'])-M;h2=M-F(c['lower'])
    if abs(M-F(c['top']))>HALF:return []
    lo=max(h1,h2)-HALF;hi=min(h1,h2)+HALF
    if not 0<=lo<=hi:return []
    def q(h):return F(t*t,n)+(n-1)*(UNITS*h/S)**2
    return [u for u in range(ceil(q(lo)),floor(q(hi))+1) if (u-t)%2==0]

def impossible(v):
    # A sum of three squares cannot be 4^a (8b+7).
    if v<0:return True
    while v and v%4==0:v//=4
    return v%8==7

def examples(total,q,limit=2):
    # Integer Hadamard contrasts. Certificates are artificial, non-unique
    # mathematical examples only and are intentionally never written as data.
    target=4*q-total**2
    if impossible(target):return set()
    found=set()
    for x in range(total%2,isqrt(target//3)+1,2):
        remain=target-x*x
        for y in range(x,isqrt(remain//2)+1,2):
            w=remain-y*y
            z=isqrt(w)
            if z*z!=w or (z-total)%2:continue
            for c in (z,-z):
                nums=[total+x+y+c,total+x-y-c,total-x+y-c,total-x-y+c]
                if min(nums)<0 or any(v%4 for v in nums):continue
                points=tuple(sorted(v//4 for v in nums))
                need(sum(points)==total and sum(v*v for v in points)==q,'Hadamard certificate')
                found.add(points)
                if len(found)>=limit:return found
    return found

def independent_check(panel,key,points):
    # Recalculate means and direct centered sample variance at 50 places,
    # then project back into PDF space from the text label coordinates.
    with localcontext() as ctx:
        ctx.prec=50
        xs=[Decimal(k)/UNITS for k in points]
        n=len(xs);avg=sum(xs)/n
        sd=(sum((x-avg)**2 for x in xs)/(n-1)).sqrt()
        ticks=list(map(Decimal,panel['labels']))
        origins=list(map(Decimal,panel['text_y']))
        S=(origins[-1]-origins[0])/(ticks[-1]-ticks[0])
        start=Decimal(panel['axis_y'][0])
        err=max(abs(start+S*(v-ticks[0])-Decimal(panel['cells'][key][field]))
                for v,field in [(avg,'top'),(avg+sd,'upper'),(avg-sd,'lower')])
        need(err<=Decimal('0.0000005'),'direct coordinate replay exceeds rounding bin')
        return float(err)

def report():
    old,new=json.loads((HERE/'coordinates.json').read_text())
    a,b=map(recover,(old,new));out={}
    for key in NAMES:
        t5,=candidates(a[key][0],5)
        t4,=candidates(b[key][0],4)
        dropped=t5-t4
        old_q=squares(old,key,5,t5)
        new_q=squares(new,key,4,t4)
        choices=sorted(set(q-dropped**2 for q in old_q)&set(new_q))
        found=set();errors=[]
        for q in choices:
            for xs in sorted(examples(t4,q)):
                errors.append(independent_check(new,key,xs))
                errors.append(independent_check(old,key,xs+(dropped,)))
                found.add(xs)
            if len(found)>=2:break
        out[key]=dict(intersecting_moment_bins=len(choices),
                      at_least_this_many_distinct_synthetic_controls=len(found),
                      worst_control_pdf_error=max(errors) if errors else None)
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--emit',action='store_true')
    args=ap.parse_args()
    body=json.dumps(report(),sort_keys=True,indent=2)+'\n'
    if args.emit:print(body,end='')
    else:
        need((HERE/'grid.json').read_text()==body,'grid report changed')
        print('Conditional five-decimal checks',body)
