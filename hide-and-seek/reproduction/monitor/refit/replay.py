"""Read private fit outputs locally, compare two implementations and emit panel aggregates."""
from __future__ import annotations
import argparse
import csv
from fractions import Fraction as F
from io import StringIO
import gzip, hashlib,itertools,json,math,struct,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from transport import need,sha,CONTROL
ALPHAS=('0.15','0.20','0.25')
ROLES=('seen','unseen')
MODES=('main','strict','band32','drop_first')
METRICS=('bACC','wACC','TWA','TPR','TNR')


def single(v):
    return struct.unpack('>f',struct.pack('>f',v))[0]


def encode(row):
    return json.dumps(row,sort_keys=True,separators=(',',':'),allow_nan=False).encode()


def band(a,b,alpha,start):
    """Direct coordinate construction from the same binary32 scores.
    Rational means and interpolation. Round at the operations specified by the study.
    """
    k=max(len(x) for x in a+b)
    def read(xs,j):
        return [row[min(j,len(row)-1)] for row in xs]
    def transpose(xs):
        return [read(xs,j) for j in range(start,k)]
    at,bt=map(transpose,[a,b])
    # 24-bit input scores and <100 observations give exact sums in ordinary cases.
    # Keep a sum rounded to binary64 before division, as in the frozen study.
    mu=[float(sum(map(F,col)))/len(a) for col in at]
    av=[[abs(r-m) for r in col] for col,m in zip(at,mu)]
    v=[max(xs) for xs in zip(*av)]
    q=1-F(alpha)
    hi=sorted(v)[min(len(a),math.ceil((len(a)+1)*q))-1]
    scales=[1.e-8+max(d for d,m in zip(col,v) if m<=hi) for col in av]
    ratios=[max((r-m)/s for r,m,s in zip(series,mu,scales)) for series in zip(*bt)]
    p=(len(ratios)-1)*q
    r=p-int(p)
    u=sorted(ratios)
    h=float(F(u[int(p)])+r*(F(u[math.ceil(p)])-F(u[int(p)])))
    return [m+h*s for m,s in zip(mu,scales)]


def pair(a,b):
    """Count binary decision changes and time changes on identical episodes."""
    return dict(lost=sum(x is not None and y is None for x,y in zip(a,b,strict=True)),
                added=sum(x is None and y is not None for x,y in zip(a,b,strict=True)),
                earlier=sum(y<x for x,y in zip(a,b,strict=True) if x and y),
                later=sum(y>x for x,y in zip(a,b,strict=True) if x and y))


def aggregate(labels,action):
    # Native alarms run on the original one-based clock, including partial tails.
    p=sum(not k for k,T in labels)
    n=len(labels)-p
    need(p*n>0,'both classes required')
    tp=sum(not k and t is not None for (k,T),t in zip(labels,action,strict=True))
    tn=sum(k and t is None for (k,T),t in zip(labels,action,strict=True))
    lead=sum((F(T-t,T) for (k,T),t in zip(labels,action,strict=True) if t and not k),F())
    return dict(TP=tp,FN=p-tp,TN=tn,FP=n-tn,failure_credit_num=lead.numerator,
                failure_credit_den=lead.denominator,bACC=float((F(tp,p)+F(tn,n))/2),
                wACC=float(F(tp+tn,p+n)),TWA=float((lead/p+F(tn,n))/2),TPR=tp/p,TNR=tn/n)


def oracle(rows,assign,skip,alpha,role):
    source={'seen':'cal','unseen':'seen'}[role]
    lookup={(r['task'],r['episode']):r for r in rows}
    pool=sorted((e.cal_order,e.task,e.episode) for e in assign
                if e.role==source and lookup[e.key]['success'])
    array=[lookup[x,y]['scores'] for _,x,y in pool]
    j=3*len(pool)//10
    return band(array[:j],array[j:],alpha,skip)


def crossing(values,thresholds,skip,mode,T):
    strict=mode=='strict'
    n=len(thresholds)
    for t in range(skip,len(values)):
        z=thresholds[min(n-1,t-skip)]
        x=values[t]
        if x>z or (x==z and not strict):
            return min(4*(t+1),T),x==z
    return None,False


def replay(rows,assign,name,seed):
    from hns import report
    from hns.calibration import fit_band
    from hns.metrics import first_crossing
    grades=[]
    stats={}
    for mode,re in [('main','main'),('strict','strict_crossing')]:
        test=report.panels({'hide_seek':rows},assign,replay=re)
        for x in test['panels']:
            stats[x['role'],x['alpha'],mode]=x
    distinct=len({single(x['scores'][0]) for x in rows})
    need(all(v==single(v) for r in rows for v in r['scores']),'score precision')
    for role in ROLES:
        a,b=report.calibration_groups(rows,role,assign)
        panel=sorted((r for r in rows if r['role']==role),key=report.key)
        truth=[(r['success'],r['T']) for r in panel]
        horizon=max(len(r['scores']) for r in a+b)
        for alpha in ALPHAS:
            limits={}
            for start in (0,1):
                limits[start]=oracle(rows,assign,start,alpha,role)
                ref=fit_band(*[[x['scores'][start:] for x in group] for group in (a,b)],
                             horizon-start,alpha,quantile='safe',epsilon=1e-8)
                need(ref['thresholds']==limits[start],'independent calibration')
            original=None
            for mode in MODES:
                skip=int(mode=='drop_first')
                z=limits[skip]
                if mode=='band32':z=list(map(single,z))
                actions=[]
                tie=first_tie=first=0
                for r in panel:
                    values=r['scores']
                    T=r['T']
                    t,eq=crossing(values,z,skip,mode,T)
                    zz=z+[z[-1]]*max(0,len(values)-skip-len(z))
                    j=first_crossing(values[skip:],zz,'>' if mode=='strict' else '>=')
                    need(t==(None if j is None else min(4*(skip+j),T)),'independent alarm clock')
                    tie+=eq
                    first+=t==4
                    first_tie+=eq and t==4
                    actions.append(t)
                g=aggregate(truth,actions)
                if mode=='main':original=actions
                if mode in ('main','strict'):
                    check=stats[role,alpha,mode]
                    need(all(float(check[k])==g[k] for k in METRICS+('TP','FN','TN','FP')),'reference score')
                grades.append(dict(fit=name,partition=seed,role=role,alpha=alpha,setting=mode,
                            distinct_first=distinct,first_alarm=first,threshold_ties=tie,first_ties=first_tie,
                            **pair(original,actions),**g))
    return grades


def rows_csv(rows):
    f=StringIO()
    w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader()
    w.writerows(rows)
    return f.getvalue().encode()


def readlogs(root,directory,fixture=False):
    root=root.resolve()
    sys.path.insert(0,str(root))
    from hns import persist,spec,report,evidence
    need(Path(report.__file__).resolve().parent==root/'hns','grading source')
    info=persist.read_json(directory/'run.json')
    need(info['synthetic'] is fixture and not (fixture and info['provider']),'fixture segregation')
    need(info['runner']==evidence.version() and info['protocol']==spec.LOCK,'source pins')
    if not fixture:need(info['cohort']==spec.lock()['cohort']['sha256'],'input digest')
    need(info['status'] in ('complete','complete_cycle'),'incomplete grid')
    allowed=('cycle','replace') if info['status']=='complete' else ('cycle',)
    expected=[f'{r}-{c}-p{s}' for r in allowed for s in range(3) for c in ('current','past')]
    need(set(expected)==set(info['fits']),'missing grid cells')
    ref=persist.read_json(HERE/'original.json')
    need(persist.digest(HERE/'original.json')==info['anchor']==CONTROL,'control commitments')
    cfg=evidence.effective('hide_seek','primary',fixture)
    grades=[]
    steps=[]
    meta={}
    pairs={}
    for name in expected:
        state=info['fits'][name]
        seed=state['partition']
        need(name==f"{state['sampler']}-{state['clock']}-p{seed}",'variant')
        log=directory/name/'epochs.jsonl.gz'
        out=directory/name/'scores.jsonl.gz'
        need(persist.digest(log)==state['epoch_log'] and persist.digest(out)==state['predictions'],'raw commitment')
        rows=list(persist.records(out))
        epochs=list(persist.records(log))
        need(state['score_content']==persist.fingerprint(rows),'score commitment')
        draws=[r['draw_sha256'] for r in epochs]
        need(len(epochs)==cfg.epochs==state['epochs'] and state['updates']==4*cfg.epochs,'history length')
        need(state['draws']==persist.fingerprint(draws),'draws')
        if not fixture:
            need(state['initial']==ref[str(seed)]['initial'],'original weights')
            if state['sampler']=='cycle':need(draws==ref[str(seed)]['draws'],'original draws')
        need(pairs.setdefault((seed,state['sampler']),draws)==draws,'sampler pairing')
        for i,r in enumerate(epochs,1):
            need(r['epoch']==i and r['intra_active']==(i>cfg.warmup) and len(r['steps'])==4 and
                 r['draws']==256 and 1<=r['unique']<=210,'epoch checks')
            for n,step in enumerate(r['steps'],1):
                elapsed,loss,base,intra,l2,onset=step
                need(abs(loss-base-.1*intra)<2e-6 and l2==0 and min(elapsed,loss,base,intra,onset)>=0
                     and (i>cfg.warmup or intra==0),'objective')
                steps.append(dict(fit=name,epoch=i,batch=n,draw_sha256=r['draw_sha256'],unique=r['unique'],
                                  epoch_s=r['seconds'],step_s=elapsed,loss=loss,inter=base,intra=intra,
                                  l2=l2,mean_proxy_onset=onset))
        assignment=spec.partition(seed)
        report.validate_rows(rows,assignment,cfg)
        identities={report.key(r):(r['success'],r['T'],r['role']) for r in rows}
        need(meta.setdefault(seed,identities)==identities,'matched panel identities')
        need(all(len(r['scores'])>1 and (r['T']==520 or r['success'] or fixture) for r in rows),'horizon')
        grades.extend(replay(rows,assignment,name,seed))
    return {'run.json':encode(info)+b'\n','panels.csv':rows_csv(grades),
            'updates.csv.gz':gzip.compress(rows_csv(steps),compresslevel=6,mtime=0)}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=HERE.parents[1])
    ap.add_argument('--private',type=Path,required=True)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--synthetic',action='store_true')
    a=ap.parse_args()
    files=readlogs(a.root,a.private,a.synthetic)
    a.out.mkdir(exist_ok=False,parents=True)
    for k,v in files.items():(a.out/k).write_bytes(v)
    print('Validated all input commitments and both score implementations.',len(files['panels.csv'].splitlines())-1,'aggregate rows.')
if __name__=='__main__':main()
