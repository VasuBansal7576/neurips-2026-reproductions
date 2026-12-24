"""A separately labeled arithmetic check against our own previously sealed study.

Optionally accepts the existing public-draft controls/results directory. The
default uses two aggregate-only files. Do not pass episodes or source arrays.
"""
import argparse,csv
from fractions import Fraction as F
from pathlib import Path
from statistics import mean
from itertools import product
import hashlib
import timing
from clock import as_csv,decimal,write_or_check,need,sha,HERE

METHODS=['hide_seek','safe_mlp','safe_lstm','uniform','shared4/safe_lstm',
         'shared4/safe_mlp','safe-last/safe_lstm','safe-last/safe_mlp']
ROLES=['seen','unseen']
ALPHAS=['0.15','0.20','0.25']
LEADS=[0,20,50,100,200]
COLUMNS=['bACC','wACC','TWA','specificity','credit']+['recall'+str(k) for k in LEADS]
SOURCE={'alarm_counts.csv':'3d75dc28ed7efee98d004fc6a2b8dd706e0022496831541d3ee2687ec7cfd34c',
        'alarm_means.csv':'156421a643d5fc4f30cafc6b0351707a289df092cc58b8a07a78c36b8727089d'}

def derive(folder):
    def selected(name):
        path=folder/name
        need(sha(path)==SOURCE[name],'expected original aggregate file '+name)
        with path.open(newline='') as f:
            return [r for r in csv.DictReader(f) if r['method'] in METHODS]
    series=selected('alarm_counts.csv')
    means=selected('alarm_means.csv')
    need(len(series)==144 and len(means)==48,'number of reference panels')
    out=[]
    for m,g in product(METHODS,ROLES):
        inputs=[r for r in series if r['method']==m and r['role']==g]
        need(len(inputs)==9 and sorted((r['partition'],r['alpha']) for r in inputs)==
             sorted(product(['0','1','2'],ALPHAS)), 'partitions or operating points')
        cells=[]
        for row in inputs:
            f,n,fp,l=[int(row[k]) for k in ('failures','successes','fp','lead_sum')]
            hits=[int(row['caught_'+str(k)]) for k in LEADS]
            need(f+n==(105 if g=='seen' else 150) and min(f,n)>0 and 0<=fp<=n and
                 0<=min(hits)<=max(hits)<=f and sorted(hits,reverse=True)==hits,'counts')
            x=[F(v,f) for v in hits]
            S=1-F(fp,n)
            J=F(l,f*520)
            cells.append(((x[0]+S)/2,F(n-fp+hits[0],n+f),(J+S)/2,S,J,*x))
        for alpha in ALPHAS:
            orig,=[r for r in means if (r['method'],r['role'],r['alpha'])==(m,g,alpha)]
            subset=[c for c,r in zip(cells,inputs,strict=True) if r['alpha']==alpha]
            for name,col in zip(COLUMNS,zip(*subset),strict=True):
                need(abs(mean(col)-F(orig[name]))<F(1,10**12),'external grade disagreement '+name)
        b,w,a,s,j,*q=map(mean,zip(*cells,strict=True))
        need(2*(b-a)==q[0]-j,'detection mass identity')
        B=F(round(1000*b),1000)
        A=F(round(1000*a),1000)
        box=timing.bounds(B,A)
        for key,value in [('recall',q[0]),('lead_per_hit',j/q[0]),('lead_per_failure',j),
                          ('alarm_time_mass',q[0]-j)]:
            need(box[key+'_min']<=value<=box[key+'_max'],'interval '+key)
        rec=dict(method=m,role=g,bACC=decimal(b),TWA=decimal(a),lead_per_hit=decimal(j/q[0]),
                 lower=decimal(box['lead_per_hit_min']),upper=decimal(box['lead_per_hit_max']))
        for k,actual in zip(LEADS,q,strict=True):
            implied=timing.lower(B,A,F(k,520))
            need(actual>=implied, 'lower bound violated')
            rec['at_least_'+str(k)]=decimal(actual)
            rec['bound_'+str(k)]=decimal(implied)
        out.append(rec)
    return {'independent.csv':as_csv(out)}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder',nargs='?',type=Path,default=HERE.parent/'controls/results')
    parser.add_argument('--write',action='store_true')
    opt=parser.parse_args()
    write_or_check(derive(opt.folder),opt.write)
    print('PASS 144 independent-cohort aggregate panels, all 16 mean intervals and 80 lead checks.')
