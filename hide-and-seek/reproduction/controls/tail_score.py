"""Prewritten partial-window checks with fixed detector scores. No model fit."""
import gzip,csv,io,sys,json,math,argparse
from pathlib import Path
from statistics import mean
from collections import defaultdict
from timers import HERE,STUDY,splitmap,parts,read_source,digest,grade,csv_text,write,need,ALPHAS
from scored import VARIANTS,alias,readalarms
sys.path.insert(0,str(HERE/'locked' if (HERE/'locked/hns').exists() else STUDY))
from hns.calibration import fit_band
from hns.report import calibration_groups
from hns.spec import partition
def prefix(r,drop):
    s=r['scores']
    return s[:-1] if drop and r['T']%r['width'] else s
def first(row,threshold,drop):
    score=prefix(row,drop)
    return next((min(row['T'],(i+1)*row['width']) for i,x in enumerate(score)
               if x>=threshold[min(i,len(threshold)-1)]),None)
def cutoff(xs,roles,role,alpha,drop):
    a,b=calibration_groups(xs,role,roles)
    A=[prefix(v,drop) for v in a];B=[prefix(v,drop) for v in b]
    return fit_band(A,B,max(map(len,A+B)),alpha,quantile='safe',epsilon=1e-8)['thresholds']
def run(root,arms,split):
    out=[];meta=read_source(7)
    for arm in arms:
        alarms,totals=readalarms(root,arm)
        inputs=json.loads((root/'reports'/arm/'main/inputs.json').read_text())
        for p in range(3):
            cases=parts(meta,split,p)
            for method in VARIANTS[arm]:
                slot='hide_seek' if arm=='uniform' else method
                rel=f'{arm}/p{p}/{slot}/scores.jsonl.gz'
                need(digest((root/rel).read_bytes())==inputs['inventory'][rel],'record substitution')
                with gzip.open(root/rel,'rt') as fp:xs=[json.loads(x) for x in fp]
                index={(q['task'],q['episode']):q for q in xs}
                need(len(index)==len(xs)==290 and all(q['role']==split[p][k] for k,q in index.items()),'coverage')
                for role in ('seen','unseen'):
                    g=cases[role]
                    for alpha in ALPHAS:
                        expected=alarms[p,method,role,alpha]
                        t1=cutoff(xs,partition(p),role,alpha,False)
                        t2=cutoff(xs,partition(p),role,alpha,True)
                        original=[expected[q.key][2] for q in g]
                        reference=grade(g,original)
                        for tag,band in [('fixed',t1),('recalibrated',t2)]:
                            for q,t in zip(g,original,strict=True):
                                v=index[q.key]
                                need(first(v,t1,False)==t,'frozen grade was not reproduced')
                            adjusted=[first(index[q.key],band,True) for q in g]
                            metrics=grade(g,adjusted)
                            if tag=='fixed':
                                need(metrics['tp']==reference['tp'] and metrics['credit']==reference['credit'] and
                                     metrics['fp']<=reference['fp'],'partial failure')
                            if xs[0]['width']==1:need(metrics==reference and original==adjusted,'single-action comparator changed')
                            out.append(dict(method=alias(arm,method),partition=p,role=role,alpha=alpha,thresholds=tag,
                                changed_times=sum(t!=u for t,u in zip(original,adjusted,strict=True)),
                                **{k:metrics[k] for k in ('failures','successes','tp','fp','tn','fn','bACC','TWA','recall100')},
                                **{'change_'+k:metrics[k]-reference[k] for k in ('fp','tp','bACC','TWA','recall100')}))
    aggregate=defaultdict(list)
    for r in out:aggregate[r['method'],r['role'],r['thresholds']].append(r)
    rows=[]
    for key,values in sorted(aggregate.items()):
        need(len(values)==9,'alpha by split')
        rows.append(dict(method=key[0],role=key[1],thresholds=key[2])|
            {k:mean(v[k] for v in values) for k in ('bACC','TWA','recall100','change_bACC','change_TWA','change_recall100','changed_times')})
    return {'ending_panels.csv':csv_text(out),'ending_means.csv':csv_text(rows)}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--inputs',type=Path,default=STUDY/'outputs');p.add_argument('--output',type=Path,default=HERE/'results')
    p.add_argument('--split',type=Path,default=STUDY/'protocol/splits.csv');p.add_argument('--write',action='store_true')
    p.add_argument('--arms',nargs='+',choices=VARIANTS,default=list(VARIANTS))
    a=p.parse_args()
    write(a.output,run(a.inputs,a.arms,splitmap(a.split)),a.write)
