"""Offline Figure 4 moment compatibility audit. Standard library only. Use Python 3.11+."""
from dataclasses import dataclass
from fractions import Fraction as F
from pathlib import Path
from math import floor,ceil
import argparse,json

HERE=Path(__file__).resolve().parent
TOL=F(1,10**6)
NAMES=('Random','Uncertainty','Progress','Ours','Oracle')
UNITS=100_000
MODES=('sample SD','population SD','standard error')
def need(ok,why):
    if not ok:raise ValueError(why)

@dataclass(frozen=True)
class Box:
    lo:F
    hi:F
    def __post_init__(self):
        need(self.lo<=self.hi,'inverted bounds')
    def __add__(self,x):
        b=box(x);return Box(self.lo+b.lo,self.hi+b.hi)
    __radd__=__add__
    def __neg__(self):return Box(-self.hi,-self.lo)
    def __sub__(self,x):return self+(-box(x))
    def __rsub__(self,x):return box(x)+(-self)
    def __mul__(self,x):
        b=box(x);p=(self.lo*b.lo,self.lo*b.hi,self.hi*b.lo,self.hi*b.hi)
        return Box(min(p),max(p))
    __rmul__=__mul__
    def __truediv__(self,x):
        b=box(x);need(not b.has(0),'division through zero')
        return self*Box(1/b.hi,1/b.lo)
    def sq(self):
        return Box(F(0) if self.has(0) else min(self.lo**2,self.hi**2),max(self.lo**2,self.hi**2))
    def has(self,x):return self.lo<=x<=self.hi
    def mid(self):return (self.lo+self.hi)/2
    def show(self):return [float(self.lo),float(self.hi)]

def box(v,e=0):
    if isinstance(v,Box):return v
    return Box(F(v)-e,F(v)+e)

def scale(panel):
    z=[F(k) for k in panel['labels']]
    y=[F(k) for k in panel['axis_y']]
    yt=[F(k) for k in panel['text_y']]
    need(len(z)==len(y)==len(yt)==3 and z[0]<z[1]<z[2] and y[0]<y[1]<y[2],'axis order')
    s=(box(y[-1],TOL)-box(y[0],TOL))/(z[-1]-z[0])
    need((box(y[0],TOL)+s*(z[1]-z[0])-box(y[1],TOL)).has(0),'middle tick')
    # Denser tick-label coordinates supply an independently checked nominal scale.
    exact=(yt[-1]-yt[0])/(z[-1]-z[0])
    need(s.has(exact),'text scale outside tick enclosure')
    intercept=y[0]-exact*z[0]
    need(all(abs(intercept+exact*a-b)<=TOL for a,b in zip(z,y)),'axis fit')
    return z[0],box(y[0],TOL),s,intercept,exact

def recover(panel):
    z,y,s,intercept,exact=scale(panel)
    out={}
    for name in NAMES:
        c=panel['cells'][name]
        t,l,u=(F(c[x]) for x in ('top','lower','upper'))
        need(l<t<u and abs(t-(l+u)/2)<=TOL,'whisker midpoint')
        need(abs(F(c['base'])-intercept)<=TOL,'bar base')
        m=(box(t,TOL)-y)/s+z
        h=(box(u,TOL)-box(l,TOL))/(s*2)
        a,b=(t-intercept)/exact,(u-l)/(2*exact)
        need(h.lo>0 and m.has(a) and h.has(b),'estimated moment outside plot precision')
        out[name]=(m,h,a,b)
    return out

def factor(n,mode):
    # Sum of squared deviations for a unit whisker.
    return {'sample SD':n-1,'population SD':n,'standard error':n*(n-1)}[mode]

def diff_rec(x,y,n,mode):
    m,h,_,_=x; r,g,_,_=y
    return h.sq()*factor(n,mode)-g.sq()*factor(n-1,mode)-(m-r).sq()*(n*(n-1))

def residual(x,y,n,mode):
    m,h=x[2:];r,g=y[2:]
    return factor(n,mode)*h*h-factor(n-1,mode)*g*g-(n*(n-1))*(m-r)**2

def candidates(m,n,digits=5):
    t=m*(n*10**digits)
    return list(range(ceil(t.lo),floor(t.hi)+1))

def one_replaced(x,y,n):
    # Equal-size samples sharing n-1 observations. Solve x_out ± x_in
    # from the two first and second moment differences. A deviation from a
    # mean has squared size <= (n-1)^2*s^2/n for a sample SD s.
    a,h=x[:2]; b,g=y[:2]; delta=a-b
    if delta.has(0):return None
    common=(n-1)*(h.sq()-g.sq())/(n*delta)
    old_dist=(common+(n-1)*delta)/2
    new_dist=(common-(n-1)*delta)/2
    bound1=(n-1)**2*h.sq()-n*old_dist.sq()
    bound2=(n-1)**2*g.sq()-n*new_dist.sq()
    return min(bound1.hi,bound2.hi)>=0

def center(panel,key):
    # A strict interior point consistent with bar and both ends, even if the
    # rounding of the top and the rounding of the whisker midpoint differ.
    _,_,_,intercept,s=scale(panel)
    c=panel['cells'][key]
    a,l,u=[F(c[k]) for k in ('top','lower','upper')]
    m=((a+(u+l)/2)/2-intercept)/s
    h=(u-l)/(2*s)
    need(all(abs(intercept+s*x-z)<TOL/2 for x,z in [(m,a),(m-h,l),(m+h,u)]),'reprojection')
    return m,h

def synthetic_five(x,y):
    # Construct two independent five-value real panels with three common
    # entries equal to the later mean. No alleged historical observations.
    # Remaining pair has mean b+(5/2)(a-b), and deviations ±sqrt(r).
    a,h=x;b,g=y
    r=(4*h*h-F(15,2)*(a-b)**2)/2
    q=2*g*g
    u=(5*a-3*b)/2
    if not (0<=r<u*u and 0<=q<b*b):return False
    # Check the exact first moments and centered sums of squares algebraically.
    need(3*b+2*u==5*a and 3*(b-a)**2+2*(u-a)**2+2*r==4*h*h,'v1 witness')
    need(3*b+2*b==5*b and 2*q==4*g*g,'v2 witness')
    return True

def report():
    coords=json.loads((HERE/'coordinates.json').read_text())
    a,b=map(recover,coords)
    compatible={}
    for direction,old,new in [('v1 to v2',a,b),('v2 to v1',b,a)]:
        compatible[direction]={}
        for mode in MODES:
            compatible[direction][mode]=[n for n in range(3,101)
                if all(diff_rec(old[k],new[k],n,mode).has(0) for k in NAMES)]
    rows={}
    for k in NAMES:
        x,y=a[k],b[k]
        v1=candidates(x[0],5);v2=candidates(y[0],4)
        need(len(v1)==len(v2)==1,'rounded mean reconstruction')
        rows[k]=dict(v1_mean=float(x[2]),v2_mean=float(y[2]),v1_half_span=float(x[3]),v2_half_span=float(y[3]),
                     v1_mean_interval=x[0].show(),v2_mean_interval=y[0].show(),
                     v1_half_span_interval=x[1].show(),v2_half_span_interval=y[1].show(),
                     five_to_four_conditional_x=(v1[0]-v2[0])/UNITS,
                     conditional_x_interval=(5*x[0]-4*y[0]).show(),
                     residuals={m:float(residual(x,y,5,m)) for m in MODES},
                     sample_sd_residual_interval=diff_rec(x,y,5,MODES[0]).show(),
                     one_replaced_five_to_five_necessary_condition=one_replaced(x,y,5),
                     two_full_five_element_samples_possible=synthetic_five(center(coords[0],k),center(coords[1],k)),
                     v1_sum_if_5=v1[0],v2_sum_if_4=v2[0],v2_possible_sums_if_5=candidates(y[0],5))
    grids={str(p):{v:[n for n in range(3,21) if all(candidates(f[k][0],n,p) for k in NAMES)]
                    for v,f in [('v1',a),('v2',b)]} for p in (4,5,6,7)}
    return dict(precision_pdf_points=float(TOL),compatible_old_sizes=compatible,rows=rows,
                mean_grids_by_digits=grids,
                max_abs_residual={m:max(abs(d['residuals'][m]) for d in rows.values()) for m in MODES})
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--emit',action='store_true')
    args=ap.parse_args()
    result=report()
    body=json.dumps(result,sort_keys=True,indent=2)+'\n'
    if args.emit:print(body,end='')
    else:
        need(body==(HERE/'moments.json').read_text(),'moment report changed')
        print(result['compatible_old_sizes'])
        print('Grid at five places',result['mean_grids_by_digits']['5'])
        print('Nominal maximum residuals',result['max_abs_residual'])
        print('Five-to-five single replacement excluded for',[k for k,r in result['rows'].items() if r['one_replaced_five_to_five_necessary_condition']==False])
        print('Five-to-five real-valued two-replacement controls',sum(r['two_full_five_element_samples_possible'] for r in result['rows'].values()))
