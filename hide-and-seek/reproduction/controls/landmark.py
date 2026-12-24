"""Can a learned score rank two ongoing episodes of the same task at the same action?"""
import argparse,gzip,json,itertools
from collections import defaultdict
from pathlib import Path
from statistics import mean
import numpy as np
from timers import HERE,STUDY,splitmap,read_source,need,digest,csv_text,write
from scored import VARIANTS,alias
TIMES=(40,100,200,300,400)
def active_labels(arms):
    return [(a,m,alias(a,m)) for a in arms for m in VARIANTS[a]]
def read_prefixes(s,T,w):
    """Check the full record, but never use a score whose endpoint follows the query."""
    need(type(T)==int and T>0 and type(w)==int and w in (1,4),'invalid clock')
    need(len(s)==(T+w-1)//w and np.isfinite(s).all(),'missing or invalid scores')
    for t in TIMES:
        if T<=t:continue
        prefix=s[:t//w]
        yield t,'peak',max(prefix)
        yield t,'current',prefix[-1]
def at_risk(root,arms,assign):
    metadata={row.key:row for row in read_source(7)}
    values=defaultdict(dict)
    for a,m,name in active_labels(arms):
        source='hide_seek' if a=='uniform' else m
        pinfile=root/'reports'/a/'main'/'inputs.json'
        need(digest(pinfile.read_bytes())==json.loads((pinfile.parent/'digests.json').read_bytes())['inputs.json'],'input manifest changed')
        d=json.loads(pinfile.read_text())
        need(d['cohort_sha256']=='2af7c762de10adcaed8684836e521f3ab4801a68e8afc77494c88e0545b0b6c1','wrong base data')
        for p in range(3):
            rel=f'{a}/p{p}/{source}/scores.jsonl.gz'
            need(digest((root/rel).read_bytes())==d['inventory'][rel],'score substitution')
            seen=set()
            with gzip.open(root/rel,'rt') as src:
                for line in src:
                    row=json.loads(line);key=row['task'],row['episode'];q=metadata[key]
                    need(row['method']==source and row['arm']==a and key not in seen,'source mismatch')
                    seen.add(key)
                    role=row['role']
                    need(row['partition']==p and role==assign[p][key] and role!='train','partition leak')
                    need(row['success'] is (q.failure==0) and row['T']==q.T,'label or duration changed')
                    if role=='cal':continue
                    w=row['width']
                    need(w==(4 if a in ('shared4','uniform') or source=='hide_seek' else 1),'unexpected clock')
                    for t,kind,x in read_prefixes(row['scores'],q.T,w):
                        values[p,role,t,kind,q.task][q.episode,name]=(q.failure,x)
            need(seen=={k for k,v in assign[p].items() if v!='train'},'coverage')
    return values
def midrank(x):
    _,ids,count=np.unique(x,return_inverse=True,return_counts=True)
    rank=np.cumsum(count)-(count-1)/2
    return rank[ids]
def calc_auc(x,y):
    """Rows are predictions, columns are episodes, with y=1 the eventual failures."""
    f=x[:,y==1];s=x[:,y==0]
    matrix=(f[:,:,None]>s[:,None,:]).astype('f8')+.5*(f[:,:,None]==s[:,None,:])
    return matrix.mean((1,2)),matrix
def tables(values,names):
    summary=[];ranks=[];units=defaultdict(list)
    for (p,role,t,kind,task),mapping in sorted(values.items()):
        eps=sorted(set(e for e,_ in mapping))
        y=np.array([mapping[e,names[0]][0] for e in eps])
        need(all(mapping[e,name][0]==mapping[e,names[0]][0] for e in eps for name in names),'unmatched outcomes')
        x=np.asarray([[mapping[e,name][1] for e in eps] for name in names],dtype='f8')
        cnt=int(sum(y))
        use=0<cnt<len(eps)
        auc,mats=calc_auc(x,y) if use else ([None]*len(names),None)
        key=dict(role=role,action=t,statistic=kind,partition=p,task=task)
        if role=='unseen' and t==100 and kind=='peak':
            need(eps==list(range(50)) and use,'primary risk set')
            rr=np.stack([midrank(a) for a in x])
            need(np.allclose((rr[:,y==1].sum(1)-cnt*(cnt+1)/2)/(cnt*(len(eps)-cnt)),auc,atol=1e-14,rtol=0),'rank check')
            for j,e in enumerate(eps):
                ranks.append(dict(partition=p,task=task,episode=e,eventual_failure=int(y[j]))|dict(zip(names,rr[:,j].tolist(),strict=True)))
            units[task].append((y,rr,mats))
        summary.append(key|dict(failures=cnt,successes=len(eps)-cnt,eligible=use)|dict(zip(names,auc,strict=True)))
    blocks=[]
    for role,t,kind,p in itertools.product(('unseen','seen'),TIMES,('peak','current'),range(3)):
        relevant=[k for k in summary if (k['role'],k['action'],k['statistic'],k['partition'])==(role,t,kind,p)]
        eligible=[k for k in relevant if k['eligible']]
        entry=dict(role=role,action=t,statistic=kind,partition=p,active=sum(k['failures']+k['successes'] for k in relevant),
            eligible_tasks=len(eligible),total_tasks=3 if role=='unseen' else 7)
        for name in names:entry[name]=mean(float(k[name]) for k in eligible) if eligible else None
        blocks.append(entry)
    combined=[]
    for role,t,kind in itertools.product(('unseen','seen'),TIMES,('peak','current')):
        rs=[k for k in blocks if (k['role'],k['action'],k['statistic'])==(role,t,kind)]
        entry=dict(role=role,action=t,statistic=kind,partitions=sum(bool(r['eligible_tasks']) for r in rs),
            eligible_task_partition_pairs=sum(r['eligible_tasks'] for r in rs))
        for name in names:
            scores=[x[name] for x in rs if x[name] is not None]
            entry[name]=mean(scores) if len(scores)==3 else None
        combined.append(entry)
    return summary,blocks,combined,ranks,units
def two_level(units,names,draws=4095):
    """Uniform clusters are tasks. Repeat predictions on the same task share both resamples."""
    boot=np.random.Generator(np.random.PCG64(701));null=np.random.Generator(np.random.PCG64(702))
    keys=sorted(units);k=len(keys)
    n_tasks=np.stack([np.bincount(sample,minlength=k) for sample in boot.integers(k,size=(draws,k))])
    rep=np.array([len(units[t]) for t in keys])
    total=rep.sum()
    bs=np.zeros((draws,len(names)));perm=bs.copy();vals=[]
    for ti,task in enumerate(keys):
        group=units[task]
        y=group[0][0]
        need(all(np.array_equal(y,row[0]) for row in group),'same keys, different outcome')
        f=int(y.sum());s=len(y)-f
        # Each task may recur under more than one partition. Average predictions'
        # rank contributions only after each was ranked against its own competitors.
        avg_mat=np.mean(np.stack([v[2] for v in group]),axis=0)
        avg_ranks=np.mean(np.stack([v[1] for v in group]),axis=0)
        vals.append(avg_mat.mean((1,2)))
        a=boot.multinomial(f,np.full(f,1/f),size=draws)
        b=boot.multinomial(s,np.full(s,1/s),size=draws)
        boot_vals=np.einsum('di,mij,dj->dm',a,avg_mat,b,optimize=False)/(f*s)
        bs+=boot_vals*(n_tasks[:,ti]*rep[ti])[:,None]
        # A single permutation per task / draw is shared by all methods and folds.
        labels=null.permuted(np.tile(y,(draws,1)),axis=1)
        perm+=(np.einsum("di,mi->dm",labels,avg_ranks,optimize=False)-f*(f+1)/2)/(f*s)*rep[ti]
    bs/=(n_tasks@rep)[:,None];perm/=total
    vals=np.stack(vals);avg=np.average(vals,weights=rep,axis=0);eq=vals.mean(axis=0)
    def ci(x):return np.quantile(x,[.025,.975],method='linear').tolist()
    result=dict(primary='unseen peak through action 100',draws=draws,tasks=keys,multiplicities=rep.tolist(),estimates={},gaps={})
    for j,name in enumerate(names):
        result['estimates'][name]=dict(auc=float(avg[j]),bootstrap95=ci(bs[:,j]),equal_task=float(eq[j]),
            shuffle_ge=int((perm[:,j]>=avg[j]-1e-12).sum()),shuffle_p=float((1+(perm[:,j]>=avg[j]-1e-12).sum())/(draws+1)))
        if j:
            gap=avg[0]-avg[j]
            result['gaps'][name]=dict(hns_minus=float(gap),bootstrap95=ci(bs[:,0]-bs[:,j]),
                equal_task=float(eq[0]-eq[j]),distinct_tasks_higher=int((vals[:,0]>vals[:,j]).sum()),
                distinct_tasks_tie=int((vals[:,0]==vals[:,j]).sum()))
    return result
def summarize(root,arms,assign):
    names=[s[2] for s in active_labels(arms)]
    need(names[0]=='hide_seek','use primary first')
    raw=at_risk(root,arms,assign);bytask,blocks,means,ranks,units=tables(raw,names)
    need(len(ranks)==450 and len(units)==7 and sum(map(len,units.values()))==9,'7 unique unseen tasks, 9 appearances')
    check=two_level(units,names)
    expected=next(r for r in means if (r['role'],r['action'],r['statistic'])==('unseen',100,'peak'))
    need(all(abs(check['estimates'][n]['auc']-expected[n])<1e-13 for n in names),'mean does not match')
    return {'landmark_tasks.csv':csv_text(bytask),'landmark_partitions.csv':csv_text(blocks),'landmark_means.csv':csv_text(means),
            'landmark_ranks.csv':csv_text(ranks),'landmark.json':json.dumps(check,sort_keys=True,indent=2)+'\n'}
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--write',action='store_true')
    ap.add_argument('--inputs',type=Path,default=STUDY/'outputs');ap.add_argument('--output',type=Path,default=HERE/'results')
    ap.add_argument('--split',type=Path,default=STUDY/'protocol/splits.csv')
    ap.add_argument('--arms',nargs='+',choices=VARIANTS,default=list(VARIANTS))
    a=ap.parse_args()
    write(a.output,summarize(a.inputs,a.arms,splitmap(a.split)),a.write)
