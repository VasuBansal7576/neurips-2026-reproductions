"""Score model alarms against live timers with the same successful-rollout false alarm budget."""
from pathlib import Path
import argparse,csv,io,json
from collections import defaultdict
from statistics import mean
from timers import (SEEDS,HERE,STUDY,ALPHAS,LEADS,splitmap,read_source,parts,compare,grade,scheduled,
                    envelope,calibrate,clocks,need,csv_text,write,digest)
VARIANTS={'primary':('hide_seek','safe_mlp','safe_lstm'),
          'uniform':('uniform',),'shared4':('safe_mlp','safe_lstm'),'safe-last':('safe_mlp','safe_lstm')}
def alias(arm,method):
    if arm in ('primary','uniform'):return method
    return arm+'/'+method
def readalarms(root,arm):
    folder=root/'reports'/arm/'main'
    d=json.loads((folder/'digests.json').read_bytes())
    for name in ('alarms.csv','panels.csv','inputs.json'):
        need(d[name]==digest((folder/name).read_bytes()),'changed model evidence '+name)
    ins=json.loads((folder/'inputs.json').read_bytes())
    need(ins['cohort_sha256']=='2af7c762de10adcaed8684836e521f3ab4801a68e8afc77494c88e0545b0b6c1','wrong cohort')
    chunk=defaultdict(dict)
    for a in csv.DictReader(io.StringIO((folder/'alarms.csv').read_text())):
        if a['source_arm']!=arm:continue
        method=a['method']
        need(a['success'] in ('False','True') and method in VARIANTS[arm] and a['role'] in ('seen','unseen') and a['alpha'] in ALPHAS,'invalid alarm')
        key=int(a['task']),int(a['episode'])
        tag=(int(a['partition']),method,a['role'],a['alpha'])
        need(key not in chunk[tag],'duplicate')
        t=int(a['first_alarm']) if a['first_alarm'] else None
        width=int(a['width'])
        need(width==(4 if arm in ('uniform','shared4') or method=='hide_seek' else 1),'clock width')
        native=int(a['native_window']) if a['native_window'] else None
        T=int(a['T'])
        need(t==(None if not native else min(native*width,T)) and (native is None or 0<native<=(T+width-1)//width),'step alignment')
        chunk[tag][key]=(int(a['success']=='False'),T,t)
    expect={(p,m,r,a) for p in range(3) for m in VARIANTS[arm] for r in ('seen','unseen') for a in ALPHAS}
    need(set(chunk)==expect,'missing comparison')
    totals={}
    for r in csv.DictReader(io.StringIO((folder/'panels.csv').read_text())):
        k=(int(r['partition']),r['method'],r['role'],r['alpha'])
        if k in chunk:
            need(k not in totals,'duplicate panel')
            totals[k]=r
    need(set(totals)==expect,'missing reference panel')
    return chunk,totals
def scores(root,arms,assign):
    x=read_source(7);panels=[];tasks=[];full=[]
    blocks={p:parts(x,assign,p) for p in range(3)}
    def add(label,p,role,alpha,g,t,expected=None):
        record=dict(method=label,partition=p,role=role,alpha=alpha)
        values=compare(g,t)
        if expected is not None:
            checks={k:k for k in ('bACC','wACC','TWA','failures','successes')}
            checks.update(TNR='specificity',mean_failure_credit='credit',TP='tp',FP='fp',FN='fn',TN='tn')
            need(all(abs(float(expected[k])-values[v])<1e-12 for k,v in checks.items()),'metric disagreement')
        panels.append(record|values)
        for task in sorted({q.task for q in g}):
            sub=[(q,v) for q,v in zip(g,t,strict=True) if q.task==task]
            f=sum(q.failure for q,_ in sub)
            if not f or f==len(sub):
                tasks.append(record|dict(task=task,failures=f,successes=len(sub)-f,eligible=False));continue
            tasks.append(record|dict(task=task,eligible=True)|grade([q for q,_ in sub],[v for _,v in sub]))
    for arm in arms:
        sets,totals=readalarms(root,arm)
        for tag in sorted(sets):
            p,m,r,a=tag;group=blocks[p][r];rows=sets[tag]
            need(set(rows)=={q.key for q in group},'test key discrepancy')
            times=[]
            for q in group:
                fail,T,t=rows[q.key]
                need((q.failure,q.T)==(fail,T),'outcome or T discrepancy')
                times.append(t)
            add(alias(arm,m),p,r,a,group,times,totals[tag])
    for p,block in blocks.items():
        for a in ALPHAS:
            for role in ('unseen','seen'):
                plan=clocks(block,a)
                if role=='unseen':
                    # Additional control for the paper's unseen-task calibration role.
                    plan['matched_role_timer']=calibrate(block['seen'],a)
                for name,t in plan.items():add(name,p,role,a,block[role],scheduled(block[role],t))
        for role in ('unseen','seen'):
            g=block[role]
            for lead in (*LEADS,None):
                for fp,r in enumerate(envelope(g,lead)):
                    full.append(dict(partition=p,role=role,benefit='credit' if lead is None else 'recall'+str(lead),
                                     fp_budget=fp,successes=sum(1-q.failure for q in g),**r))
    panels.sort(key=lambda row:(row['method'],row['role'],row['alpha'],row['partition']))
    summary=[]
    for m,r,a in sorted({(p['method'],p['role'],p['alpha']) for p in panels}):
        sub=[v for v in panels if (v['method'],v['role'],v['alpha'])==(m,r,a)]
        need([v['partition'] for v in sub]==[0,1,2],'split count')
        summary.append(dict(method=m,role=r,alpha=a)|{k:mean(v[k] for v in sub) for k in sub[0] if k not in ('method','partition','role','alpha')})
    fields=list(dict.fromkeys(k for r in tasks for k in r))
    rows=[{k:r.get(k,'') for k in fields} for r in tasks]
    return {'alarm_comparison.csv':csv_text(panels),'alarm_means.csv':csv_text(summary),
            'alarm_tasks.csv':csv_text(rows),'time_envelopes.csv':csv_text(full)}
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--write',action='store_true')
    ap.add_argument('--inputs',type=Path,default=STUDY/'outputs');ap.add_argument('--output',type=Path,default=HERE/'results')
    ap.add_argument('--split',type=Path,default=STUDY/'protocol/splits.csv')
    ap.add_argument('--arms',nargs='+',choices=VARIANTS,default=list(VARIANTS))
    a=ap.parse_args()
    write(a.output,scores(a.inputs,a.arms,splitmap(a.split)),a.write)
