"""Exact extremal counts for integer durations with a rounded mean and spread.

The bounds use inclusive decimal endpoints. Witnesses are synthetic, never
individual observations. No optimization package, model or network is used.
"""
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F

def need(condition, why):
    if not condition:
        raise ValueError(why)

def tenths(s):
    need(isinstance(s,str) and len(s.split('.'))==2 and len(s.split('.')[1])==1
         and s.replace('.','').isascii() and s.replace('.','').isdigit(), 'expected tenths')
    return int(s.replace('.',''))

@dataclass(frozen=True)
class Summary:
    n: int
    mu10: int
    sd10: int
    ddof: int
    cap: int = 520

    def __post_init__(self):
        need(all(type(x) is int for x in [self.n,self.mu10,self.sd10,self.ddof,self.cap]),'integer summary')
        need(self.n>=2 and self.cap>=2 and 10<=self.mu10<=10*self.cap and self.sd10>=0
             and self.ddof in (0,1), 'summary range')
        need(self.smin<=self.smax,'empty mean range')

    @property
    def smin(self):
        return max(self.n, (self.n*(2*self.mu10-1)+19)//20)

    @property
    def smax(self):
        return min(self.cap*self.n, self.n*(2*self.mu10+1)//20)

    def q_range(self,s):
        # n*Q-S² = n*(n-ddof)*variance. Q is integer.
        n=self.n
        normal=n*(n-self.ddof)
        lo=normal*max(0,2*self.sd10-1)**2+400*s*s
        hi=normal*(2*self.sd10+1)**2+400*s*s
        d=400*n
        return (lo+d-1)//d,hi//d

    def reflect(self):
        return Summary(self.n,10*(self.cap+1)-self.mu10,self.sd10,self.ddof,self.cap)

    def cantelli(self,t):
        # Scale mean and SD to twentieths. Use the conservative real right endpoints.
        delta=t*20-(2*self.mu10+1)
        if t>self.cap:
            return 0
        if delta<=0:
            return self.n
        a=(self.n-self.ddof)*(2*self.sd10+1)**2
        return self.n*a//(a+self.n*delta**2)

    def max_mean_only(self,t):
        if t>self.cap:
            return 0
        return self.n if t<=1 else min(self.n,(self.smax-self.n)//(t-1))

    def satisfies(self,v):
        # Independent check from the definitions, avoiding square roots.
        if len(v)!=self.n or min(v)<1 or max(v)>self.cap or any(type(x) is not int for x in v):
            return False
        s=sum(v)
        var=F(sum(x*x for x in v),1)-F(s*s,self.n)
        var/=self.n-self.ddof
        return (abs(F(s,self.n)-F(self.mu10,10))<=F(1,20)
                and F(max(2*self.sd10-1,0),20)**2<=var<=F(2*self.sd10+1,20)**2)

def equal_q(n,s):
    if not n:
        need(not s,'positive sum on empty group')
        return 0
    x,r=divmod(s,n)
    return n*x*x+(2*x+1)*r

def fill_q(k,lo,hi,extra):
    used=min(extra,(hi-lo)*k)
    if lo==hi:
        return k*hi*hi,extra
    full,part=divmod(used,hi-lo)
    q=k*lo*lo + full*(hi*hi-lo*lo)+part*(2*lo+part)
    return q,extra-used

def envelope(n,cap,s,t,k):
    """Exact minimum and maximum Q at fixed total, at least k values >= t.
    Order the first k entries before the rest, then impose high/low floors.
    """
    if (k>0 and t>cap) or s<n+k*(t-1) or s>n*cap:
        return None
    q,r=divmod(s,n)
    if t<=q or (t==q+1 and k<=r):
        minimum=equal_q(n,s)
    else:
        minimum=k*t*t+equal_q(n-k,s-k*t)
    extra=s-n-k*(t-1)
    a,left=fill_q(k,min(t,cap),cap,extra)
    b,left=fill_q(n-k,1,cap,left)
    need(left==0 and minimum<=a+b,'inconsistent envelope')
    return minimum,a+b

def balanced(n,s):
    if not n:
        need(not s,'empty group')
        return []
    a,b=divmod(s,n)
    return [a+1]*b+[a]*(n-b)

def certificate(summary,s,t,k):
    """A low-dispersion vector followed by transfers toward the high-dispersion extreme.
    Use the first step meeting the lower variance bound. If a discrete step
    overshoots, the caller must seek a different certificate or fail closed.
    """
    n,h=summary.n,summary.cap
    lo,hi=summary.q_range(s)
    lb,ub=envelope(n,h,s,t,k)
    v=balanced(n,s)
    if sum(x>=t for x in v)<k:
        v=[t]*k+balanced(n-k,s-k*t)
    receiver,donor=0,n-1
    q=sum(x*x for x in v)
    need(q==lb,'minimum witness')
    while q<lo:
        while receiver<n and v[receiver]==h:
            receiver+=1
        while donor>=0 and v[donor]==(t if donor<k else 1):
            donor-=1
        if receiver>=donor:
            return None
        gap=v[receiver]-v[donor]
        room=min(h-v[receiver],v[donor]-(t if donor<k else 1))
        need(room>0 and gap>=0,'unavailable transfer')
        l,r=1,room
        while l<r:
            j=(l+r)//2
            if q+2*j*(j+gap)>=lo:
                r=j
            else:
                l=j+1
        q+=2*l*(gap+l)
        v[receiver]+=l
        v[donor]-=l
    if q>hi:
        return None
    need(q<=ub and sum(v)==s and summary.satisfies(v),'invalid witness')
    need(sum(x>=t for x in v)>=k,'tail count')
    return v

def max_ge(summary,t):
    """For every returned result, an exclusion bound *and* an example are mandatory."""
    need(type(t) is int and 1<=t<=summary.cap+1,'threshold')
    n=summary.n
    totals=[(s,*summary.q_range(s)) for s in range(summary.smax,summary.smin-1,-1)]
    def possible(k):
        for s,lo,hi in totals:
            e=envelope(n,summary.cap,s,t,k)
            if e and max(e[0],lo)<=min(e[1],hi):
                yield s
    l,r=0,n
    while l<r:
        k=(l+r+1)//2
        if next(possible(k),None) is None:
            r=k-1
        else:
            l=k
    for s in possible(l):
        v=certificate(summary,s,t,l)
        if v is not None:
            need(sum(x>=t for x in v)==l and l<=summary.cantelli(t)
                 and l<=summary.max_mean_only(t),'certificate versus bound')
            return l,v
    raise ValueError('bound lacks an integer witness')

def min_ge(summary,t):
    k,w=max_ge(summary.reflect(),summary.cap+2-t)
    v=[summary.cap+1-a for a in w]
    need(summary.satisfies(v) and sum(x>=t for x in v)==summary.n-k,'minimum count witness')
    return summary.n-k,v

def histogram(v):
    return [[a,b] for a,b in sorted(Counter(v).items())]
