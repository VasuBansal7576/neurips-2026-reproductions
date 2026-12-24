"""Implications of paper Table 1 means, without using its trajectory durations.

All probabilities use the original averaging weights over evaluation cells.
The failure draw is uniform inside a cell. No raw historical predictions enter.
"""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
from clock import sources,decimal,as_csv,write_or_check
from lengths import need
import argparse

TOL=F(1,2000)

def cell(B,A):
    """Constraints for B balanced accuracy and A time-weighted accuracy.
    Restrict to B > A > 1/2, as in all six published OpenVLA model/role rows.
    Units are fractions of a trajectory's scoreable duration, not wall time.
    """
    need(F(1,2)<A<B<1,'outside the stated score regime')
    lo=2*B-1
    d=2*(B-A)
    need(0<d<lo,'nonpositive detected timing mass')
    return lo,d

def exact(B,A,h):
    """A lower bound for the fraction of actual failures with >= h lead."""
    r,d=cell(B,A)
    need(0<=h<=1,'remaining fraction')
    if not h:
        return r
    if h==1:
        return F()
    return max(F(),r-d/(1-h))

def bounds(b,a,tol=TOL):
    need(F()<=tol<=TOL,'rounding convention')
    corners=list(product((b-tol,b+tol),(a-tol,a+tol)))
    vals=[cell(B,A) for B,A in corners]
    dlo,dhi=2*(b-a-2*tol),2*(b-a+2*tol)
    out=dict(recall_min=2*(b-tol)-1,recall_max=F(1),lead_per_failure_min=2*(a-tol)-1,
             lead_per_failure_max=1-dlo,alarm_time_mass_min=dlo,alarm_time_mass_max=dhi,
             lead_per_hit_min=(2*(a-tol)-1)/(2*(b+tol)-1), lead_per_hit_max=1-dlo)
    # Independently check all extrema using the endpoints of the feasible recall interval.
    flat=[]
    for rmin,d in vals:
        for r in (rmin,F(1)):
            flat.append((r,r-d,d,1-d/r))
    for k,ss in zip(('recall','lead_per_failure','alarm_time_mass','lead_per_hit'),zip(*flat),strict=True):
        need(out[k+'_min']==min(ss) and out[k+'_max']==max(ss),'mean range '+k)
    return out

def lower(b,a,h,tol=TOL):
    need(0<=h<=1,'lead target')
    if h==0:
        return 2*(b-tol)-1
    if h==1:
        return F(0)
    return max(F(0),(2*(a-tol)-1-h*(2*(b+tol)-1))/(1-h))

def calculate():
    _,_,table=sources()
    estimates=[]
    points=[]
    for role in ('seen','unseen'):
        for name in ('hide_seek','safe_mlp','safe_lstm'):
            score=table[role][name]
            b,a=score['bACC']['mean'],score['TWA']['mean']
            record=bounds(b,a)
            estimates.append(dict(role=role,detector=name,bACC=decimal(b,3),TWA=decimal(a,3))|
                             {k:decimal(v) for k,v in record.items()})
            last=F(1)
            for j in range(101):
                h=F(j,100)
                q=lower(b,a,h)
                direct=min(exact(B,A,h) for B,A in product((b-TOL,b+TOL),(a-TOL,a+TOL)))
                need(last>=q==direct>=0,'lead curve')
                last=q
                points.append(dict(role=role,detector=name,percent_remaining=j,
                                   minimum_fraction=decimal(q),exact=str(q)))
    return {'summary.csv':as_csv(estimates),'warning.csv':as_csv(points)}

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true',help='Regenerate derived files')
    write_or_check(calculate(),ap.parse_args().write)
    print('PASS six rows, 606 bounds on early detections, all mean-rounding corners.')
