"""Duration-only control under explicitly conditional assumptions. Python 3.11+.

Use integer arithmetic for the full feasible-set check. Printed summaries are
constraints; no individual author trace is available or generated as evidence.
"""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from fractions import Fraction as F
from lengths import Summary, histogram, min_ge, max_ge, tenths, need

HERE = Path(__file__).resolve().parent
D = 520
LOCKS = {
    'scope.lock':'197d34dec3afcff6ebf585694ce59f82fca0a5049e02a3a8f62b427e67274575',
    'timing.lock':'5a1d99a2aed62ed559739ba344a792a90d4a4da924c356de9218cc64cf2cfad4',
}
def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def file(name):
    return json.loads((HERE/name).read_text(encoding='utf-8'),parse_float=F)

def sources():
    for name,h in LOCKS.items():
        path=HERE/name
        need(sha(path)==h,'changed scope record '+name)
        for line in path.read_text().splitlines()[1:]:
            val,f=line.split('  ',1)
            need(sha(HERE/f)==val,'changed input '+f)
    core=file('sources.json')
    aux=file('auxiliary.json')
    need(aux['evaluation_sizes']==[105,150] and aux['horizon']==D, 'split size and action cap')
    need(core['note']=='ZpBMcoJfFJ' and core['policy']=='OpenVLA / LIBERO-10','author note')
    ref=file('table1.json')
    for role in ['seen','unseen']:
        ours=ref[role]['hide_seek']
        need([[ours[k]['mean'],ours[k]['sd']] for k in ('bACC','wACC','TWA')]==
             [list(map(F,v)) for v in aux['table1']['OpenVLA'][role]],'report cells')
    return core,aux,ref

def summary(row,ddof):
    label,n,text=row
    return Summary(n,*map(tenths,text.split(' ± ')),ddof,D)

def decimal(f,k=9):
    """Fixed text for display. Main comparisons never use these rounded labels."""
    return format(float(f),f'.{k}f')

def as_csv(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()

def failure_check(obj):
    # For integers, if two values differ, at least n−1 unordered pairs
    # differ by >=1. Sum of squared pair distances = n times centered SS.
    # Thus even population SD is at least sqrt(n-1)/n for a nonconstant set.
    need(obj.mu10==10*D and obj.sd10==0 and 400*(obj.n-1)>obj.n**2, 'nonconstant durations possible')
    need(obj.satisfies([D]*obj.n), 'constant vector fails')
    lo,lv=min_ge(obj,D)
    hi,hv=max_ge(obj,D)
    need(lo==hi==obj.n and lv==hv==[D]*obj.n, 'exact check of constant vector failed')
    return dict(n=obj.n,all_equal_to=D,nonconstant_population_variance_minimum=str(F(obj.n-1,obj.n**2)),
                variance_maximum_from_rounding='1/400')

def derive(name,success,failure,t,upper,lower):
    n,p=success.n,failure.n
    # A subset of size m cannot contain more mistakes than the full cohort.
    # The ceiling at m allows a subset consisting entirely of false positives.
    def floor(m,err):
        return F(max(0,m-err),m)
    # No SD assumption: under the mean cap, failures with duration <t each
    # lose at least D-t+1 actions from D. Success count uses only its total.
    fn=min(p,(p*D-failure.smin)//(D-t+1))
    fp=success.max_mean_only(t)
    return {
        'policy':name, 'sd_divisor': 'n-1' if success.ddof else 'n', 'action':t,'lead':D-t,
        'fp_low':lower,'fp_high':upper, 'cantelli_high':success.cantelli(t),
        'wacc_min_all':decimal(floor(n+p,upper)),
        'bacc_min_all':decimal(1-F(upper,2*n)),
        'wacc_min_105':decimal(floor(105,upper)),
        'wacc_min_150':decimal(floor(150,upper)),
        'twa_max_any':decimal(1-F(t,2*D)),
        'twa_max_all':decimal(1-F(t,2*D)-F(lower,2*n)),
        'twa_min_all':decimal(1-F(t,2*D)-F(upper,2*n)),
        'no_sd_fp_high':fp, 'no_sd_fn_high':fn, 'no_sd_wacc_min_150':decimal(floor(150,fn+fp))
    }

def generate():
    core,aux,_=sources()
    out=[]
    cert={}
    limits={}
    for name,group in [('OpenVLA',core),('pi0',aux['pi0'])]:
        cut=F(aux['table1'][name]['unseen'][1][0])+F(1,2000)
        for df in [0,1]:
            s,f=[summary(v,df) for v in group['lengths']]
            need(s.n+f.n==500 and [v[0] for v in group['lengths']]==['Success','Failure'],'source units')
            trace={'failures':failure_check(f),'success_extremes':{}}
            namekey=name+('/sample' if df else '/population')
            cert[namekey]=trace
            first=None
            last=(s.n,s.n)
            for t in range(1,D+1):
                upper,v=max_ge(s,t)
                lower,w=min_ge(s,t)
                need(0<=lower<=upper<=s.n and lower<=last[0] and upper<=last[1], 'monotone tails')
                last=(lower,upper)
                out.append(derive(name,s,f,t,upper,lower))
                if F(150-upper,150)>cut and first is None:
                    first=t
                # These are independently feasible extreme examples for each cutoff.
                # They need not be nested and are not reconstructed source episodes.
                trace['success_extremes'][str(t)]=[histogram(w),histogram(v)]
            limits[namekey]={'earliest_strict_wacc_margin':first,
                             'unseen_printed_upper':str(cut),'active_failure_count':f.n,
                             'maximum_mean_only_missed_at_520':f.n*D-f.smin}
    selected=[r for r in out if r['action'] in aux['cutoffs']]
    return {
        'frontier.csv':as_csv(out),'focus.csv':as_csv(selected),
        'synthetic.json':json.dumps({'kind':'synthetic certificates only','solutions':cert},separators=(',',':'))+'\n',
        'limits.json':json.dumps(limits,sort_keys=True,indent=2)+'\n'
    }

def write_or_check(results,write=False):
    for name,txt in results.items():
        content=txt.encode('utf-8')
        if write:
            (HERE/name).write_bytes(content)
        else:
            need((HERE/name).read_bytes()==content,'mismatch '+name)

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true',help='Regenerate derived files')
    opts=ap.parse_args()
    result=generate()
    write_or_check(result,opts.write)
    print('PASS two policies, two SD conventions, all 520 cutoffs, 4,160 extreme counts witnessed.')
