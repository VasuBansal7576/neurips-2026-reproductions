"""Separate timing stress test. Exact aggregate verification offline, original alarms only for rebuild."""
import argparse
import csv
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from statistics import mean
from pathlib import Path
from timers import ALPHAS, HERE, STUDY, read_source, splitmap, parts, grade, csv_text, digest, need, write
from scored import readalarms, VARIANTS, alias

D=520
TRIGGERS=(520,516,500,420)
LEAD=(0,1,20,50,100,200)
ROLES=('seen','unseen')
MODELS=tuple(alias(a,m) for a in VARIANTS for m in VARIANTS[a])
KEY=('method','partition','role','alpha')
COUNT=[*('caught_'+str(k) for k in LEAD),'lead_sum','fp']
def key(r):return r['method'],int(r['partition']),r['role'],r['alpha']
def read(path):
    with path.open(newline='') as f:return list(csv.DictReader(f))
def commitment():
    t,*rows=(HERE/'deadline.lock').read_text().splitlines()
    need(t=='2026-12-12T05:25:14Z' and [r.split('  ')[1] for r in rows]==
         ['DEADLINE.md','results/alarm_counts.csv','results/by_panel.csv'],'plan paths')
    for row in rows:
        h,name=row.split('  ')
        need(h==digest((HERE/name).read_bytes()),'lock '+name)


def mode(old,t,limit):
    # Streaming implementation. It exits at first crossing or scheduled time.
    for now in range(1,limit+1):
        if now==old or now==t:return now
    return None


def measure(cases,old,trigger):
    need(len(cases)==len(old) and trigger in TRIGGERS,'coverage')
    need(all(1<=x.T<=D and (not x.failure or x.T==D) for x in cases),'observed failure clock')
    need(all(t is None or 1<=t<=x.T for x,t in zip(cases,old)),'alarm scope')
    new=[mode(t,trigger,x.T) for t,x in zip(old,cases)]
    # A second calculation never asks for a prediction that was not recorded.
    need(all(u==(t if x.T<trigger else min(t or trigger,trigger)) for x,t,u in zip(cases,old,new)), 'first alarm')
    def total(pred):
        hits=[D-t for t,x in zip(pred,cases) if x.failure and t is not None]
        return {'caught_'+str(l):sum(v>=l for v in hits) for l in LEAD}|dict(lead_sum=sum(hits),
                fp=sum(t is not None and not x.failure for t,x in zip(pred,cases)))
    before=total(old)
    after=total(new)
    earlier=[(x,t-u) for x,t,u in zip(cases,old,new) if t is not None and t!=u]
    need(all(w>0 for _,w in earlier),'delayed an alarm')
    return dict(failures=sum(x.failure for x in cases),successes=sum(1-x.failure for x in cases),
                trigger=trigger,**{'old_'+k:v for k,v in before.items()},**after,
                newly_flagged_failures=after['caught_0']-before['caught_0'],
                newly_flagged_successes=after['fp']-before['fp'],
                failures_advanced=sum(x.failure for x,_ in earlier),
                successes_advanced=sum(1-x.failure for x,_ in earlier),
                failure_actions_gained=sum(w for x,w in earlier if x.failure),**{
                k:v for k,v in grade(cases,new).items() if k in ('bACC','wACC','TWA','recall100')})


def recover(root,split):
    assign=splitmap(split);cohort=read_source(7)
    blocks=[parts(cohort,assign,p) for p in range(3)]
    out=[]
    for arm in VARIANTS:
        data,_=readalarms(root,arm)
        for tag,records in sorted(data.items()):
            p,m,r,a=tag
            group=blocks[p][r]
            need(set(records)=={x.key for x in group},'episode identity')
            need(all(records[x.key][:2]==(x.failure,x.T) for x in group),'metadata')
            times=[records[x.key][2] for x in group]
            for t in TRIGGERS:
                info=dict(method=alias(arm,m),partition=p,role=r,alpha=a)
                out.append(info|measure(group,times,t))
    return out


def score(row,prefix):
    failures,successes=row['failures'],row['successes']
    hits=row[prefix+'caught_0']
    fp=row[prefix+'fp']
    quiet=F(successes-fp,successes)
    credit=F(row[prefix+'lead_sum'],D*failures)
    return dict(bACC=(F(hits,failures)+quiet)/2,wACC=F(hits+successes-fp,failures+successes),
                TWA=(credit+quiet)/2,recall100=F(row[prefix+'caught_100'],failures))


def verify_one(row,original):
    f,s,t=(row[k] for k in ('failures','successes','trigger'))
    need(t in TRIGGERS and f>0 and s>0 and f==int(original['failures']) and s==int(original['successes']),'counts')
    need(all(row['old_'+k]==int(original[k]) for k in COUNT if k!='caught_1'),'source counts')
    for pre in ('old_',''):
        v=[row[pre+'caught_'+str(l)] for l in LEAD]
        need(0<=v[-1]<=v[0]<=f and v==sorted(v,reverse=True) and 0<=row[pre+'fp']<=s,'counts monotone')
        need(sum((LEAD[i]-LEAD[i-1])*v[i] for i in range(1,len(v)))<=row[pre+'lead_sum']<=(D-1)*v[1],'lead bounds')
    miss=f-row['old_caught_0'];extra=row['fp']-row['old_fp']
    need(miss==row['newly_flagged_failures'] and 0<=extra==row['newly_flagged_successes']<=s,'extra hits')
    need(0<=row['successes_advanced']<=row['old_fp'] and 0<=row['failures_advanced']<=row['old_caught_0'],'moved')
    for l in LEAD:
        new=f if l<=D-t else row['old_caught_'+str(l)]
        need(row['caught_'+str(l)]==new,'early recall')
    gain=row['failure_actions_gained']
    need(row['failures_advanced']<=gain<=(D-t)*row['failures_advanced'],'advance amount')
    need(row['lead_sum']==row['old_lead_sum']+(D-t)*miss+gain,'added failure time')
    a,b=score(row,'old_'),score(row,'')
    need(all(abs(b[k]-F(row[k]))<F(1,10**12) for k in b),'regrade')
    need(b['bACC']-a['bACC']==F(miss,2*f)-F(extra,2*s) and b['wACC']-a['wACC']==F(miss-extra,f+s),'accuracy delta')
    need(b['TWA']-a['TWA']==F((D-t)*miss+gain,2*f*D)-F(extra,2*s),'timed delta')
    if t==D:
        need(row['failures_advanced']==row['successes_advanced']==0,'terminal advance')
        need(b['TWA']-a['TWA']==-F(extra,2*s),'terminal time credit')
        need(b['bACC']==1-F(row['fp'],2*s),'terminal balanced accuracy')
    return a,b


def summaries(folder,out):
    labels={'bACC','wACC','TWA','recall100'}
    observed=[r for r in read(folder/'alarm_counts.csv') if r['method'] in MODELS]
    official={key(r):r for r in observed}
    need(len(official)==len(observed) and set(official)==set(product(MODELS,range(3),ROLES,ALPHAS)),'universe')
    deadlines={r['panel']:r for r in read(folder/'by_panel.csv') if r['timer']=='520'}
    need(deadlines['7']['fp']=='0' and deadlines['7']['tp']==deadlines['7']['failures']=='242','panel premise')
    need(deadlines['pooled']['fp']=='1' and deadlines['pooled']['successes']=='2604' and
         deadlines['pooled']['tp']==deadlines['pooled']['failures']=='2396','related panels')
    grouped=defaultdict(list)
    seen={};orig={}
    for rec in out:
        r={k:(v if k in KEY or k in labels else int(v)) for k,v in rec.items()}
        m,p,role,alpha=k=key(r)
        t=r['trigger']
        need((k,t) not in seen,'duplicate intervention')
        seen[k,t]=r
        a,b=verify_one(r,official[k])
        need(orig.setdefault(k,(a,r['old_caught_1']))==(a,r['old_caught_1']),'changing baseline')
        if t==D:need(r['newly_flagged_successes']==0 and a['TWA']==b['TWA'],'main panel terminal identity')
        grouped[m,role,t].append(a|{'new_'+field:v for field,v in b.items()})
    need(set(seen)==set(product(official,TRIGGERS)),'interventions')
    for k in official:
        for col in ('fp','lead_sum','caught_1'):
            v=[seen[k,t][col] for t in TRIGGERS]
            need(v==sorted(v),'earlier thresholds')
    means=[]
    for (m,role,t),cases in sorted(grouped.items()):
        need(len(cases)==9,'settings')
        val={c:float(mean(v[c] for v in cases)) for c in cases[0]}
        means.append(dict(method=m,role=role,trigger=t,**val))
    return means



def calibration(folder):
    """Check the earlier clock study by counts. Timing-only rows in the nine other panels."""
    data=[r for r in read(folder/'calibrated.csv') if r['name']=='cal_timer']
    plans={};scores=defaultdict(list)
    hns={key(r):score({k:int(v) for k,v in r.items() if k not in KEY},'')
         for r in read(folder/'alarm_counts.csv') if r['method']=='hide_seek'}
    aggregate=defaultdict(list)
    for r in data:
        seed=int(r['dataset_seed']);p=int(r['partition']);a=r['alpha'];role=r['role']
        conf=int(r['failures']),int(r['successes']),int(r['fp'])
        f,n,b=conf
        t=int(r['trigger'])
        tag=seed,p,a
        need(plans.setdefault(tag,t)==t and 1<=t<=D,'precommitted alarm time')
        need((f+n)==(150 if role=='unseen' else 105) and int(r['tp'])==f,'fixed horizon')
        quiet=1-F(b,n)
        ba=(quiet+1)/2
        tw=(quiet+F(D-t,D))/2
        need(abs(ba-F(r['bACC']))<F(1,10**12) and abs(tw-F(r['TWA']))<F(1,10**12),'timer arithmetic')
        scores[seed,role].append((p,a,ba,tw))
        if seed==7:
            m=hns['hide_seek',p,role,a]
            aggregate[role].append((ba,tw,m['bACC'],m['TWA']))
    need(len(data)==180 and len(plans)==90 and len(scores)==20,'calibrated panels')
    need(all({(p,a) for p,a,*_ in rows}==set(product(range(3),ALPHAS)) for rows in scores.values()),'calibration scope')
    out=[]
    for role in ROLES:
        vals=aggregate[role]
        counts=sum(a>m for a,_,m,_ in vals)
        other=[mean(x[2] for x in rows) for (k,r),rows in scores.items() if k!=7 and r==role]
        need(len(vals)==9 and len(other)==9,'calibration roles')
        out.append(dict(role=role,settings=len(vals),timer_wins_bACC=counts,
                 timer_wins_TWA=sum(t>u for _,t,_,u in vals),
                 **{k:float(mean(row[i] for row in vals)) for i,k in enumerate(('timer_bACC','timer_TWA','detector_bACC','detector_TWA'))},
                 other_timer_bACC_min=float(min(other)),other_timer_bACC_max=float(max(other))))
    return out

def run(folder,inputs,split,save):
    commitment()
    if inputs is None:
        need(not save,'supply a private rerun before writing')
        out=read(folder/'deadline_edits.csv')
    else:out=recover(inputs,split)
    means=summaries(folder,out)
    tables={'deadline_means.csv':csv_text(means),'clock_reference.csv':csv_text(calibration(folder))}
    if inputs is not None:tables['deadline_edits.csv']=csv_text(out)
    write(folder,tables,save)
    print('Checked',len(out),'timing edits and',len(means),'summaries. All 144 terminal rules preserve time credit and positive-lead counts.')
if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--inputs',type=Path,help='optional directory of private predictions for full regrading')
    cli.add_argument('--split',type=Path,default=STUDY/'protocol/splits.csv')
    cli.add_argument('--folder',type=Path,default=HERE/'results')
    cli.add_argument('--write',action='store_true')
    a=cli.parse_args()
    run(a.folder,a.inputs,a.split,a.write)
