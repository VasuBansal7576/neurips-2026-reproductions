"""Independent proof reader, standard library only.

Consumes just the frozen summaries and the calendar outputs. It uses a quadratic
inequality on integer durations and an upper bound on every ranked prefix,
never the forward optimizer. Run even if the original training host is gone.
"""
import csv
from fractions import Fraction as Q
import hashlib
import itertools
import json
from math import ceil,floor
from pathlib import Path
import sys

BASE=Path(__file__).resolve().parent
D=520

def verify(value,reason):
    if not value:
        raise ValueError(reason)

def rows(root,name):
    with (root/name).open(newline='') as f:
        return list(csv.DictReader(f))

def source(root):
    pins={'scope.lock':'197d34dec3afcff6ebf585694ce59f82fca0a5049e02a3a8f62b427e67274575',
          'timing.lock':'5a1d99a2aed62ed559739ba344a792a90d4a4da924c356de9218cc64cf2cfad4'}
    digest=lambda name:hashlib.sha256((root/name).read_bytes()).hexdigest()
    for f,h in pins.items():
        verify(digest(f)==h,'wrong reference file '+f)
        for row in (root/f).read_text().splitlines()[1:]:
            hh,n=row.split('  ',1)
            verify(digest(n)==hh,'source changed '+n)

def parameter(name):
    # Integer counts and paper summaries in tenths. Both failure rows show 520.0 ± 0.0.
    return {'OpenVLA':(255,2853,779,245,828),'pi0':(421,2608,584,79,921)}[name]

def check_hist(hist,n,mu,sd,df,t):
    verify(hist and all(len(r)==2 and type(i) is type(k) is int and
          1<=i<=D and 1<=k<=n for r in hist for i,k in [r]),'witness format')
    verify([i for i,k in hist]==sorted(set(i for i,k in hist)),'histogram order')
    verify(sum(k for i,k in hist)==n,'success count')
    total=sum(i*k for i,k in hist)
    ss=sum(i*i*k for i,k in hist)
    verify(abs(20*total-2*mu*n)<=n,'mean outside rounding envelope')
    scaled=400*(n*ss-total*total)
    verify(n*(n-df)*(2*sd-1)**2<=scaled<=n*(n-df)*(2*sd+1)**2,'SD outside rounding envelope')
    return sum(k for i,k in hist if i>=t)

def exclusion(n,mu,sd,df,t,k):
    """Prove there is no admissible vector with at least k durations >= t."""
    if k>n or t>D:
        return
    # Simple independent population moment bound for thresholds above the mean.
    if 20*t>2*mu+1:
        x=(20*t-2*mu-1)**2
        if k*n*x>(n-k)*(n-df)*(2*sd+1)**2:
            return
    high=n*(n-df)*(2*sd+1)**2
    low=n*(n-df)*(2*sd-1)**2
    start=max(n+k*(t-1),ceil(Q((2*mu-1)*n,20)))
    end=min(n*D,floor(Q((2*mu+1)*n,20)))
    for s in range(start,end+1):
        # (x-q)(x-q-1) is nonnegative for any integer x. For k terms >=t
        # its contribution is at least (t-q)(t-q-1) if q<t-1.
        q=min(s//n,(s-k*t)//(n-k)) if k<n else s//n
        increment=(t-q)*(t-q-1) if q<t else 0
        floorq=(2*q+1)*s-n*q*(q+1)+k*increment
        if 400*(n*floorq-s*s)>high:
            continue
        # Each of the k high durations obeys x² <= (D+t)x - Dt. Others
        # obey x² <= (D+1)x - D. The high group cannot sum to more than
        # min(kD, s-n+k). This fast upper bound need not be sharp.
        capq=(D+1)*s-D*n+(t-1)*(min(k*D,s-n+k)-D*k)
        if 400*(n*capq-s*s)<low:
            continue
        # Integer sharpening. Sorted top-j sums cannot exceed P_j since
        # remaining entries must include at least max(k-j,0) high entries.
        # The increments form a decreasing vector dominating every admissible
        # vector in cumulative sums. Its squared norm is therefore maximal.
        P=[min(j*D,s-(n-j)-max(k-j,0)*(t-1)) for j in range(n+1)]
        delta=[b-a for a,b in itertools.pairwise(P)]
        verify(P[0]==0 and P[-1]==s and all(b<=a for a,b in itertools.pairwise(delta)),
               'majorization')
        capq=sum(j*j for j in delta)
        verify(400*(n*capq-s*s)<low,'missing exclusion proof')

def same(s,x,reason='reported metric'):
    verify(abs(Q(s)-x)<=Q(1,2000000000),reason)

def integer(x):
    verify(type(x) is str and x.isascii() and x.isdigit() and x==str(int(x)),'integer field')
    return int(x)

def check_frontier(root):
    proofs=json.loads((root/'synthetic.json').read_bytes())
    verify(proofs['kind']=='synthetic certificates only','witness label')
    limits=json.loads((root/'limits.json').read_bytes())
    expected={p+'/'+d for p in ('OpenVLA','pi0') for d in ('sample','population')}
    verify(set(proofs['solutions'])==set(limits)==expected,'certificate keys')
    data=rows(root,'frontier.csv')
    keys=list(itertools.product(('OpenVLA','pi0'),('n','n-1'),range(1,D+1)))
    verify(len(data)==len(keys),'calendar length')
    starts={}
    for row,(p,basis,t) in zip(data,keys,strict=True):
        verify((row['policy'],row['sd_divisor'],integer(row['action']))==(p,basis,t),'calendar index')
        n,mu,sd,f,w=parameter(p)
        df=int(basis=='n-1')
        key=p+'/'+('sample' if df else 'population')
        if key not in starts:
            starts[key]=None
        sides=proofs['solutions'][key]
        if t==1:
            verify(len(sides['success_extremes'])==D,'count of extrema')
            verify(sides['failures']==dict(n=f,all_equal_to=520,
               nonconstant_population_variance_minimum=str(Q(f-1,f*f)),variance_maximum_from_rounding='1/400'),
               'failure certificate')
            verify(f*f<400*(f-1),'rounded zero spread permits unequal failures')
        small,big=sides['success_extremes'][str(t)]
        low=check_hist(small,n,mu,sd,df,t)
        high=check_hist(big,n,mu,sd,df,t)
        verify(0<=low<=high<=n and (low,high)==(integer(row['fp_low']),integer(row['fp_high'])),'FP range')
        exclusion(n,mu,sd,df,t,high+1)
        exclusion(n,10*(D+1)-mu,sd,df,D+2-t,n-low+1)
        var=Q((2*sd+1)**2*(n-df),400*n)
        gap=max(Q(),Q(t)-Q(2*mu+1,20))
        verify(high<=integer(row['cantelli_high'])==int(n*var/(var+gap*gap)),'real relaxation')
        verify(integer(row['lead'])==D-t,'lead time')
        for m in (n+f,105,150):
            same(row['wacc_min_'+('all' if m==n+f else str(m))],Q(m-min(high,m),m))
        same(row['bacc_min_all'],(1+Q(n-high,n))/2)
        for who,err in [('max_all',low),('min_all',high),('max_any',0)]:
            same(row['twa_'+who],(Q(D-t,D)+Q(n-err,n))/2)
        worst_success=min(n,int((n*Q(2*mu+1,20)-n)/(t-1))) if t>1 else n
        worst_failure=int(Q(f,20*(D-t+1)))
        verify((integer(row['no_sd_fp_high']),integer(row['no_sd_fn_high']))==(worst_success,worst_failure),
               'mean-only scenario')
        same(row['no_sd_wacc_min_150'],Q(max(0,150-worst_failure-worst_success),150))
        if (150-high)*2000>150*(2*w+1) and starts[key] is None:
            starts[key]=t
    for key,value in limits.items():
        *_,n,w=parameter(key.split('/')[0])
        verify(value==dict(earliest_strict_wacc_margin=starts[key],active_failure_count=n,
               unseen_printed_upper=str(Q(2*w+1,2000)),maximum_mean_only_missed_at_520=n//20),'crossing summary')
    verify(rows(root,'focus.csv')==[x for x in data if integer(x['action']) in (420,500,516,517,520)],
           'selected thresholds')
    return starts

def check_timing(root):
    # Independent solution of the feasible mixture of misses, detected time,
    # credit remaining and specificity. The reported B and A means constrain
    # 2B=R+S, 2A=J+S and 0<=J<=R<=1. S is in [0,1].
    table=json.loads((root/'table1.json').read_bytes(),parse_float=Q)
    curves=rows(root,'warning.csv')
    summary=rows(root,'summary.csv')
    verify(len(curves)==606 and len(summary)==6,'timing panel counts')
    seen=set()
    for index,row in enumerate(summary):
        k=(row['role'],row['detector'])
        rec=table[k[0]][k[1]]
        verify(k not in seen and rec['bACC']['mean']==Q(row['bACC']) and rec['TWA']['mean']==Q(row['TWA']),
               'timing row identity')
        seen.add(k)
        feasible=[]
        for b,a in itertools.product((-1,1),repeat=2):
            tr=2*rec['bACC']['mean']+Q(b,1000)
            tj=2*rec['TWA']['mean']+Q(a,1000)
            for s in (max(0,tr-1),min(1,tj)):
                r,j=tr-s,tj-s
                verify(0<j<=r<=1,'score range')
                feasible.append((r,j,r-j,j/r))
        for t,name in enumerate(('recall','lead_per_failure','alarm_time_mass','lead_per_hit')):
            values=[c[t] for c in feasible]
            same(row[name+'_min'],min(values),name)
            same(row[name+'_max'],max(values),name)
        for h in range(101):
            x=curves[101*index+h]
            verify((x['role'],x['detector'])==k and integer(x['percent_remaining'])==h,'lead key')
            # Early failures give <=1 credit, later detections give <=h/100.
            # Thus J <= early + (R - early)*h/100.
            if h==0:
                need=min(p[0] for p in feasible)
            elif h==100:
                need=Q(0)
            else:
                need=max(Q(0),min((100*j-h*r)/(100-h) for r,j,_,_ in feasible))
            verify(str(need)==x['exact'],'exact early mass')
            same(x['minimum_fraction'],need)
    return len(curves)

def verify_all(root=BASE):
    source(root)
    return check_frontier(root),check_timing(root)

if __name__=='__main__':
    starts,n=verify_all()
    print('PASS 4,160 feasible extreme counts with separate impossibility proofs,',n,'lead bounds.')
    print('Earliest provable strict comparison to printed unseen wACC',starts)
