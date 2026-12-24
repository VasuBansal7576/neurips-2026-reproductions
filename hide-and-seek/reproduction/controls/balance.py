"""Decompose alarm scores using aggregate counts. Verify against the archived TWA."""
import argparse
import csv
import io
import math
import json
from pathlib import Path
from statistics import mean
from itertools import product

ROOT=Path(__file__).resolve().parent
NAMES={'shared4/safe_mlp':'SAFE MLP · identical inputs','safe_mlp':'SAFE MLP · main comparison','safe-last/safe_mlp':'SAFE MLP · last-labelled',
       'shared4/safe_lstm':'SAFE LSTM · identical inputs','safe_lstm':'SAFE LSTM · main comparison','safe-last/safe_lstm':'SAFE LSTM · last-labelled',
       'uniform':'Uniform training · same model'}
ROLES=('unseen','seen')
ALPHAS=('0.15','0.20','0.25')
PARTS=('0','1','2')
FIELDS=('recall','specificity','credit','balanced','timed')

def need(x,msg):
    if not x:raise ValueError(msg)

def close(x,y):return math.isclose(x,y,abs_tol=4e-12,rel_tol=4e-12)

def source(rows):
    d={}; sizes={}
    for r in rows:
        name=r['method']
        if name not in NAMES and name!='hide_seek':continue
        key=name,r['role'],r['partition'],r['alpha']
        need(key not in d,'duplicate panel')
        tp,tn,fp,fn,n,m=[int(r[k]) for k in ('tp','tn','fp','fn','failures','successes')]
        need(min(tp,tn,fp,fn)>=0 and min(n,m)>0 and tp+fn==n and tn+fp==m and
             n+m==(150 if key[1]=='unseen' else 105),'invalid confusion matrix')
        need(sizes.setdefault(key[1:3],(n,m))==(n,m),'different panels')
        recall=tp/n
        specific=tn/m
        credit=float(r['credit'])
        need(0<=credit<=recall+1e-15,'credit cannot exceed detection')
        measures=[recall,specific,credit,(recall+specific)/2,(credit+specific)/2]
        for x,k in zip(measures,['recall0','specificity','credit','bACC','TWA'],strict=True):
            need(close(x,float(r[k])),'inconsistent '+k)
        d[key]=measures
    need(set(d)==set(product([*NAMES,'hide_seek'],ROLES,PARTS,ALPHAS)),'coverage')
    return d


def build(rows):
    d=source(rows)
    out=[]
    for name,role,part,alpha in product(NAMES,ROLES,('mean',*PARTS),('mean',*ALPHAS)):
        keys=list(product([part] if part!='mean' else PARTS,[alpha] if alpha!='mean' else ALPHAS))
        def avg(method):
            return [mean(d[method,role,p,a][j] for p,a in keys) for j in range(5)]
        h=avg('hide_seek')
        b=avg(name)
        x=[u-v for u,v in zip(h,b,strict=True)]
        need(close((x[0]+x[1])/2,x[3]) and close((x[2]+x[1])/2,x[4]),'average identity')
        out.append(dict(baseline=name,role=role,partition=part,alpha=alpha,settings=len(keys),
            **{pre+'_'+f:item[j] for pre,item in [('hns',h),('reference',b),('gap',x)] for j,f in enumerate(FIELDS)},
            success_term=x[1]/2,failure_term=x[2]/2))
    return out

def render(rows,inline=False):
    values={'|'.join(r[k] for k in ['baseline','role','partition','alpha']):
            [r[t+'_'+f] for t in ('hns','reference') for f in FIELDS] for r in rows}
    need(len(values)==224,'display cells')
    links='' if inline else '<footer><a href="README.md">Reading guide</a> · <a href="results/score_balance.csv">Aggregate table</a> · <a href="METHOD.md">Metrics</a></footer>'
    return (ROOT/'balance.template').read_text().replace('@@NAMES@@',json.dumps(NAMES,ensure_ascii=False)).replace('@@DATA@@',json.dumps(values,allow_nan=False,separators=(',',':'))).replace('@@LINKS@@',links)

def table(rows):
    f=io.StringIO(newline='')
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue()

def check(path,text,write):
    if write:
        with path.open('x') as f:f.write(text)
    need(path.read_text()==text,'stale output '+path.name)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=ROOT/'results')
    p.add_argument('--target',type=Path,default=ROOT/'balance.html')
    p.add_argument('--write',action='store_true')
    p.add_argument('--inline',action='store_true')
    a=p.parse_args()
    with (a.folder/'alarm_comparison.csv').open(newline='') as f:rows=build(csv.DictReader(f))
    check(a.folder/'score_balance.csv',table(rows),a.write and not a.inline)
    check(a.target,render(rows,a.inline),a.write)
    print('Verified',len(rows),'comparisons including all split and threshold selections.')
