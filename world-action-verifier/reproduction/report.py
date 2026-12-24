"""Recompute both scopes from saved row losses, enforce pairing, write static exhibit."""
from pathlib import Path
from collections import Counter
import numpy as np
import statistics as st,math,sys,json,csv
HERE=Path(__file__).resolve().parent
SEEDS=range(52,57)
METHODS=['Random','Uncertainty','Progress','Inferred','Hard-Oracle','WAV','Fixed','RLIR']
REPORTED=dict(zip(METHODS,[1.86,1.55,1.50,1.32,1.30]))
def check(t,why):
    if not t:raise ValueError(why)
def describe(v):
    a=list(map(float,v))
    check(len(a)==5 and all(map(math.isfinite,a)),'five finite paired seeds required')
    mu=st.mean(a)
    sd=st.stdev(a)
    h=2.776445105*sd/math.sqrt(5)
    return dict(mean=mu,sd=sd,ci=[mu-h,mu+h],values=a)
def paired(a,b):
    v=[x-y for x,y in zip(a,b)]
    return dict(**describe(v),positive=sum(x>0 for x in v))
def validate_traces(root,rows,fail):
    manifest={}
    for s in SEEDS:
        for m in METHODS:
            d=json.loads((root/'traces'/f'{m}-{s}.json').read_text())
            check((d['arm'],d['seed'])==(m,s) and len(d['rounds'])==5 and len(d['streams'])==6,'trace identity')
            if fail and (m,s)==('Random',52):d['rounds'][0][0]=d['rounds'][0][1]
            used=set()
            for items in d['rounds']:
                idx={i['index'] for i in items}
                check(len(items)==len(idx)==100 and not used&idx and min(idx)>=0 and max(idx)<28035,'broken label budget')
                used|=idx
                for l in items:
                    check(all(type(l[k]) is int and 0<=l[k]<7 for k in ('recorded','executed')),'invalid action')
                    check(l['executed']==l['proposal' if m in ('Fixed','Inferred') else 'recorded'],'wrong action branch')
                    if m in ('WAV','Fixed','Inferred'):
                        check(l['proposal'] in range(7) and math.isfinite(l['score']),'proposal or score')
                        check(l['alt_changed'] in (False,True),'missing physics')
                        if l['recorded']==l['proposal']:check(not l['alt_changed'],'identity changed')
                if m in ('WAV','Fixed','Inferred'):
                    check(items==sorted(items,key=lambda i:(-i['score'],i['index'])),'wrong ordering')
            manifest[m,s]=d
        wav,fixed,free=[manifest[k,s] for k in ('WAV','Fixed','Inferred')]
        check(wav['streams']==fixed['streams']==free['streams'],'RNG mismatch')
        check(fixed['rounds'][0]==free['rounds'][0],'first-round intervention mismatch')
        check(abs(rows['Fixed',s,1]['archive']['loss']-rows['Inferred',s,1]['archive']['loss'])<1e-8,'same treatment differs')
        for a,b in zip(wav['rounds'],fixed['rounds']):
            for i,j in zip(a,b):
                check(all(i[k]==j[k] for k in ['index','recorded','score','proposal','alt_changed']),'fixed picks drift')
                check((i['outcome']!=j['outcome'])==i['alt_changed'],'counterfactual outcome mismatch')
    return manifest
def table(values,path):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(values[0]))
        w.writeheader()
        w.writerows(values)
def analyze(folder,fail=False):
    root=folder/'results'
    data=json.loads((root/'scores.json').read_text())
    rows={(d['arm'],d['seed'],d['round']):d for d in data}
    check(len(rows)==len(data)==240,'expect 40 runs × 6 snapshots')
    trace=validate_traces(root,rows,fail)
    for k,row in rows.items():
        m,s,r=k
        with np.load(root/'loss'/f'{m}-{s}-{r}.npz',allow_pickle=False) as losses:
            for split,size in [('archive',10368),('release',434)]:
                terms=losses[split].astype(float)
                check(terms.shape==(size,2) and np.isfinite(terms).all(),'bad loss array')
                check(np.allclose(terms.mean(0),[row[split][c] for c in ('grid','carry')],rtol=1e-6,atol=1e-8),'component mismatch')
                check(abs(terms.sum(1).mean()-row[split]['loss'])<1e-5,'mean mismatch')
        check(abs(row['release_worker']-row['release']['loss'])<1e-5,'worker mismatch')
    for split in ('archive','release'):
        check(len({d[split]['loss'] for d in data if not d['round']})==1,'unequal baseline')
    labels=[]
    selection=[]
    conf={}
    for m in ('WAV','Inferred'):
        confusion=[[0]*7 for _ in range(7)]
        for s in SEEDS:
            for r,items in enumerate(trace[m,s]['rounds'],1):
                for l in items:confusion[l['recorded']][l['proposal']]+=1
                overlap=len({l['index'] for l in items}&{l['index'] for l in trace['WAV',s]['rounds'][r-1]})
                selection.append(dict(arm=m,seed=s,round=r,different=sum(i['recorded']!=i['proposal'] for i in items),
                                      different_outcome=sum(i['alt_changed'] for i in items),shared_with_recorded=overlap,
                                      proposal_noop=sum(i['proposal_noop'] for i in items),executed_noop=sum(i['noop'] for i in items),
                                      hand_changes=sum(i['hand_changed'] for i in items)))
        conf[m]=confusion
    for d in data:
        labels.append({k:d[k] for k in ['arm','seed','round','distinct_acquired']}|dict(
          acquisitions=100*d['round'],archive_exposed=d['archive']['seen_acquired'],release_exposed=d['release']['seen_acquired'],
          release=d['release']['loss'],archive=d['archive']['loss']))
    slices=[]
    for d in data:
        if d['round']==0:continue
        t=trace[d['arm'],d['seed']]['rounds'][d['round']-1]
        for j,action in enumerate(['left','right','forward','pickup','drop','toggle','swap']):
            items=[x for x in t if x['executed']==j]
            entry=dict(arm=d['arm'],seed=d['seed'],round=d['round'],action=action,
                       executed=len(items),noop=sum(x['noop'] for x in items),
                       hand_changes=sum(x['hand_changed'] for x in items))
            for split in ('archive','release'):
                for channel in ('grid','carry','means'):
                    entry[split+'_'+channel]=d[split]['action_'+channel][j]
            slices.append(entry)
    table(slices,root/'actions.csv')
    table(selection,root/'disagreement.csv')
    table(labels,root/'rounds.csv')
    summaries={}
    diffs=[]
    for split in ('archive','release'):
        summaries[split]={}
        for metric in ('loss','no_base','no_shared','no_video','macro','grid','carry'):
            if data[0][split][metric] is None:continue
            groups=summaries[split][metric]={}
            for r in [0,1,2,3,4,5,'avg']:
                group=groups[str(r)]={}
                rounds=[r] if r!='avg' else range(1,6)
                for m in METHODS:
                    group[m]=describe(st.mean(rows[m,s,j][split][metric] for j in rounds) for s in SEEDS)
                for ref in ('Inferred','WAV','Fixed'):
                    for m in METHODS:
                        if m==ref:continue
                        d=paired(group[m]['values'],group[ref]['values'])
                        diffs.append(dict(split=split,metric=metric,round=r,method=m,reference=ref,
                          mean=d['mean'],sd=d['sd'],lo=d['ci'][0],hi=d['ci'][1],positive=d['positive'],
                          **{f'seed_{s}':x for s,x in zip(SEEDS,d['values'])}))
    table(diffs,root/'paired.csv')
    result=dict(claim_id='2604.01985v2/figure-4-middle',reported=REPORTED,reported_precision='Approximate plot heights, ±0.01 visual reading',
        measured=summaries,verdict='inconclusive',seeds=list(SEEDS),action_confusion=conf,selection=selection,
        entrypoint='python reproduce.py',hardware='Apple M4, CPU, one torch thread',
        training_minutes=sum(d['seconds_total'] for d in data if d['round']==5)/60,
        max_worker_difference=max(abs(d['release_worker']-d['release']['loss']) for d in data),
        tolerance='No equivalence margin. See PROTOCOL.md for historical eligibility and ranking rule.',
        sizes={k:{j:v for j,v in data[0][k].items() if j=='n' or j.startswith('n_')} for k in ('archive','release')})
    result['round_confusion']={'avg':conf['WAV']}
    for j in range(5):
        matrix=[[0]*7 for _ in range(7)]
        for seed in SEEDS:
            for item in trace['WAV',seed]['rounds'][j]:matrix[item['recorded']][item['proposal']]+=1
        result['round_confusion'][str(j+1)]=matrix
    (folder/'results.json').write_text(json.dumps(result,indent=1,allow_nan=False)+'\n')
    from visual import write
    write(result,folder)
    print('Validated 20,000 labels and 240 snapshots, maximum independent vs worker loss difference',result['max_worker_difference'])
    for m,d in summaries['archive']['loss']['2'].items():print(m,round(d['mean'],5),round(d['sd'],5))
if __name__=='__main__':analyze(Path(sys.argv[1]),'--fail' in sys.argv)
