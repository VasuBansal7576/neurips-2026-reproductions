"""Score a fixed one-window lag with regenerated bands and check the paired aggregates."""
from pathlib import Path
from fractions import Fraction as F
from itertools import product
import argparse
import csv
import gzip
import io
import json
import hashlib
import math
import statistics
import sys

HERE=Path(__file__).resolve().parent
PROTOCOL="b36849c79eb494786cd59299d3e98ba9b3b9d5fc609e9c62c230afef904240a4"
SPLITS=('seen','unseen')
ALPHAS=('0.15','0.20','0.25')
METRICS=('bACC','wACC','TWA')
SETTINGS={'all':(0,0,0),'delayed':(0,1,1),'filled':(15,0,0),'common':(15,1,0),'past':(15,1,1)}


def need(cond,reason):
    if not cond:raise ValueError(reason)


def sha(v):
    return hashlib.sha256(v).hexdigest()


def table(f):
    return list(csv.DictReader(io.StringIO(f.decode())))


def data_csv(rows):
    f=io.StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def classic(root):
    records=table((root/'results/panels.csv').read_bytes())
    out={}
    for r in records:
        if r['arm']=='primary' and r['replay']=='main':
            key=(int(r['partition']),r['role'],r['alpha'],r['method'])
            need(key not in out,'repeated primary result')
            out[key]=r
    need(len(out)==54,'reference inventory')
    return out


def summarize(labels,actions):
    p=sum(not k for k in labels)
    n=sum(labels)
    need(n>0 and p>0,'class coverage')
    tn=fp=tp=fn=leads=0
    for success,hit in zip(labels,actions,strict=True):
        need(hit is None or (1<=hit<=520 and type(hit) is int),'invalid alarm')
        if success:
            tn+=hit is None
            fp+=hit is not None
        else:
            tp+=hit is not None
            fn+=hit is None
            if hit is not None:leads+=520-hit
    return dict(TP=tp,FN=fn,TN=tn,FP=fp,total_failure_lead=leads,
                bACC=float((F(tp,p)+F(tn,n))/2),wACC=float(F(tp+tn,n+p)),
                TWA=float((F(leads,520*p)+F(tn,n))/2))


def deploy(root,outputs):
    """Private regeneration only. Original scores remain local."""
    sys.path.insert(0,str(root))
    from hns import report as ref
    from hns import spec
    from hns.metrics import first_crossing
    from hns.calibration import fit_band
    need(Path(ref.__file__).resolve().parent==root/'hns','grading module')
    commitments=json.loads((root/'results.json').read_bytes())['fits']
    result=[]
    for s in range(3):
        cfg=spec.spec('hide_seek')
        roles=spec.partition(s)
        f,=[q for q in commitments if q['arm']=='primary' and q['method']=='hide_seek' and q['partition']==s]
        path=outputs/'primary'/f'p{s}'/'hide_seek'/'scores.jsonl.gz'
        raw=path.read_bytes()
        need(sha(raw)==f['private_file_commitments'][path.name],'frozen score commitment')
        rows=list(map(json.loads,gzip.decompress(raw).splitlines()))
        ref.validate_rows(rows,roles,cfg)
        need(len(rows)==290 and all(len(r['scores'])>=17 and (r['success'] or r['T']==520)
                                    and r['width']==4 for r in rows),'common horizon and score coverage')
        for role in SPLITS:
            a,b=ref.calibration_groups(rows,role,roles)
            target=sorted((r for r in rows if r['role']==role),key=ref.key)
            for alpha in ALPHAS:
                by={}
                limits={}
                for mode,(offset,trim,lag) in SETTINGS.items():
                    def view(r):
                        values=r['scores']
                        return values[offset:len(values)-trim]
                    first=list(map(view,a))
                    second=list(map(view,b))
                    width=max(map(len,first+second))
                    band=fit_band(first,second,width,alpha,quantile='safe',epsilon=1e-8)
                    limits[mode]=band['thresholds']
                    alarms=[]
                    for r in target:
                        seq=view(r)
                        z=limits[mode]
                        threshold=z+[z[-1]]*max(0,len(seq)-len(z))
                        t=first_crossing(seq,threshold,">=")
                        action=None if t is None else min(4*(t+offset+lag),r['T'])
                        alarms.append(action)
                    by[mode]=alarms
                    k=dict(partition=s,role=role,alpha=alpha,condition=mode)
                    k.update(summarize([r['success'] for r in target],alarms))
                    pairs=list(zip(by['all'],alarms,strict=True))
                    k.update(lost=sum(x is not None and y is None for x,y in pairs),
                             added=sum(x is None and y is not None for x,y in pairs),
                             earlier=sum(y<x for x,y in pairs if x and y),
                             later=sum(y>x for x,y in pairs if x and y))
                    result.append(k)
                need(limits['common']==limits['past'],'matched bands')
                for r,h,t in zip(target,by['common'],by['past'],strict=True):
                    need(t==(None if h is None else min(h+4,r['T'])),'lag and partial last window')
    return data_csv(result)


def match(a,b):
    return math.isclose(float(a),float(b),rel_tol=0,abs_tol=1e-12)


def inspect(raw,root):
    need(sha((HERE/'CLOCK.md').read_bytes())==PROTOCOL,'timing plan')
    ref=classic(root)
    rows=table(raw)
    index={(int(r['partition']),r['role'],r['alpha'],r['condition']):r for r in rows}
    need(len(rows)==len(index)==90 and set(index)==set(product(range(3),SPLITS,ALPHAS,SETTINGS)),
         'panel key inventory')
    for (s,r,a,k),row in index.items():
        old=ref[s,r,a,'hide_seek']
        tp,fn,tn,fp,lead,added,lost,early,late=(int(row[f]) for f in
            ('TP','FN','TN','FP','total_failure_lead','added','lost','earlier','later'))
        p,n=tp+fn,tn+fp
        need(min(tp,fn,tn,fp,lead,added,lost,early,late)>=0 and
             (p,n)==(int(old['failures']),int(old['successes'])),'counts')
        need(0<=lead<=tp*(520-4) and lead%4==0,'timing grid')
        for field,q in zip(METRICS,[(F(tp,p)+F(tn,n))/2,F(tp+tn,p+n),(F(lead,520*p)+F(tn,n))/2]):
            need(match(row[field],q),'metric '+field)
        if k=='all':
            need(all(match(row[key],old[key]) for key in ('TP','FN','TN','FP',*METRICS))
                 and not (added or lost or early or late),'recover the original')
        hits=int(old['TP'])+int(old['FP'])
        need(tp+fp==hits+added-lost and lost+early+late<=hits and added+hits<=n+p,
             'first-crossing transitions')
        if k=='past':
            common=index[s,r,a,'common']
            need(all(row[field]==common[field] for field in ('TP','FN','TN','FP','bACC','wACC')),
                 'decision invariance')
            need(lead==int(common['total_failure_lead'])-4*tp and
                 match(float(row['TWA'])-float(common['TWA']),-F(2*tp,520*p)),'known TWA change')
    records=[]
    for role,k,m in product(SPLITS,SETTINGS,METRICS):
        def values(name):
            def lookup(s,a):
                if name in SETTINGS:return index[s,role,a,name]
                return ref[s,role,a,name]
            return [statistics.mean(float(lookup(s,a)[m]) for a in ALPHAS) for s in range(3)]
        val=values(k)
        item=dict(role=role,condition=k,metric=m,p0=val[0],p1=val[1],p2=val[2],
                  mean=statistics.mean(val),sample_sd=statistics.stdev(val))
        for key in ('all','safe_mlp','safe_lstm'):
            g=[100*(x-y) for x,y in zip(val,values(key))]
            item['pp_vs_'+key]=statistics.mean(g)
            item['positive_vs_'+key]=sum(x>0 for x in g)
        records.append(item)
    return data_csv(records)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--private-output',type=Path,help='Original private prediction directory for optional regeneration')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    r=a.root.resolve()
    dest=HERE/'clock-cells.csv'
    path=HERE/'clock-means.csv'
    if a.write:need(a.private_output and not path.exists() and not dest.exists(),'new export only')
    raw=deploy(r,a.private_output) if a.private_output else dest.read_bytes()
    metrics=inspect(raw,r)
    if a.write:
        dest.write_bytes(raw);path.write_bytes(metrics)
    need(raw==dest.read_bytes() and metrics==path.read_bytes(),'result bytes')
    print('PASS. 90 timing panels, 18 reproductions, 18 matched clock identities, 30 aggregate rows.')
    for d in table(metrics):
        if d['condition'] in ('all','past','filled') and d['metric'] in ('bACC','TWA'):
            print(d['role'],d['metric'],d['condition'],*(round(float(d[k]),4) for k in ('mean','pp_vs_all','pp_vs_safe_mlp')))
