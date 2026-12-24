"""Independent consistency checks of time credit, secondary panels and incomplete endings.

The offline path consumes aggregates only. --with-index also proves the complete time
credit curve independently from local, private timing records. Both paths are read-only.
"""
import argparse, csv, itertools, json, math, re
from collections import defaultdict
from fractions import Fraction as Q
from statistics import mean
from pathlib import Path
from verify import HERE, ALL, METHODS, CLOCKS, ALPHAS, ROLES, LEADS, near, require, rows, unique

def read(path):
    return json.loads(path.read_bytes())

def envelope(values):
    """Optimal mixture at each integer budget via a dual supporting-line test."""
    require(len(values)>1 and min(values)>=0,'bad curve')
    # At b, an affine majorant of slope s must have height at least
    # max_j(values[j]+(b-j)*s). A minimizing line touches one or two points.
    # Equivalently take the largest chord value across each budget b.
    best=list(values)
    for left,right in itertools.combinations(range(len(values)),2):
        if right-left==1:continue
        slope=(values[right]-values[left])/(right-left)
        for j in range(left+1,right):
            best[j]=max(best[j],values[left]+slope*(j-left))
    return best

def credit(limit,failures,success_lengths):
    """Total earned failure steps under at most b false alarms, for every b."""
    desc=sorted(success_lengths,reverse=True)
    # Alarm strictly after the next excluded success. If b permits all,
    # time 1 is optimal. Zero is also available by staying quiet.
    return [max(0,limit-1-t)*failures for t in desc+[0]]

def reference(index,protocol):
    """Independent, integer order-statistic solution with an exact cost budget."""
    raw=read(index/'s7.json')['rows']
    cohort={(t,e):(fail,n) for t,e,fail,n,_ in raw}
    require(len(cohort)==len(raw)==500 and all(1<=t<=520 and (not f or t==520)
        for f,t in cohort.values()),'source')
    groups=defaultdict(lambda:defaultdict(list))
    with protocol.open(newline='') as inp:
        for r in csv.DictReader(inp):
            if r['role'] in ROLES:
                t=int(r['task'])
                groups[r['seed'],r['role']][t].append(cohort[t,int(r['episode'])])
    out={}
    for k,per_task in groups.items():
        all_cases=sum(per_task.values(),[])
        count=sum(y for y,n in all_cases)
        def series(cases):
            return credit(520,sum(y for y,n in cases),[n for y,n in cases if not y])
        # Exhaust all ways to allocate exactly b allowances. A task need not
        # use its full allowance and ties need no special correction.
        table=[0]
        for ar in per_task.values():
            local=series(ar)
            table=[max(table[b-i]+local[i] for i in range(max(0,b-len(table)+1),min(len(local),b+1)))
                     for b in range(len(table)+len(local)-1)]
        out[k]=([u/(520*count) for u in series(all_cases)],[u/(520*count) for u in table])
    return out

def check_envelopes(path,reference_curves=None):
    rs=unique(rows(path,'time_envelopes.csv'),('partition','role','benefit','fp_budget'))
    grouped=defaultdict(list)
    for (p,r,benefit,b),row in rs.items():
        if benefit=='credit':grouped[p,r].append(row)
    require(set(grouped)==set(itertools.product(('0','1','2'),ROLES)),'credit groups')
    for key,block in grouped.items():
        block.sort(key=lambda r:int(r['fp_budget']))
        require(all(int(r['successes'])==len(block)-1 and int(r['fp_budget'])==i
                    for i,r in enumerate(block)),'all credit budgets')
        for i,(plain,randomized) in enumerate([('clock','mixture'),('by_task','by_task_mix')]):
            values=[float(r[plain]) for r in block]
            require(sorted(values)==values,'nonmonotone credit')
            near(values[-1],519/520,'full allowance')
            if reference_curves is not None:
                for a,x in zip(values,reference_curves[key][i],strict=True):near(a,x,(key,plain))
            for r,x in zip(block,envelope(values),strict=True):
                near(r[randomized],x,(key,randomized))
        for r in block:
            require(float(r['clock'])<=float(r['by_task']) and float(r['mixture'])<=float(r['by_task_mix']),'clock class')
    sums=defaultdict(list)
    for r in rows(path,'alarm_comparison.csv'):
        p,role=r['partition'],r['role']
        record=rs[p,role,'credit',r['fp']]
        require(record['successes']==r['successes'],'budget link')
        for key in ('clock','mixture','by_task','by_task_mix'):
            for name,x in [('credit_'+key,record[key]),('credit_minus_'+key,float(r['credit'])-float(record[key]))]:
                near(r[name],x,'credit comparison')
                sums[r['method'],role,r['alpha'],name].append(float(x))
    for r in rows(path,'alarm_means.csv'):
        for name in r:
            if name.startswith('credit_'):
                arr=sums.pop((r['method'],r['role'],r['alpha'],name))
                require(len(arr)==3,'mean coverage')
                near(r[name],mean(arr),'credit means')
    require(not sums,'mean fields')
    return sum(len(block) for block in grouped.values())

def check_times(path,results):
    table=unique(rows(results,'calibrated.csv'),('dataset_seed','partition','role','alpha','name'))
    panels=unique(rows(path,'alarm_comparison.csv'),('partition','role','alpha','method'))
    fixed=dict(always=1,never=None,deadline=520,minus20=500,minus50=470,minus100=420,minus200=320)
    require(set(table)=={(str(i),str(j),r,a,k) for i in ALL for j in range(3) for r in ROLES
                for a in ALPHAS for k in (CLOCKS if i==7 else CLOCKS[:2])},'calibration coverage')
    for (d,p,role,a,m),r in table.items():
        t=int(r['trigger']) if r['trigger'] else None
        f,s,tp,fp,fn,tn=map(int,(r[k] for k in ('failures','successes','tp','fp','fn','tn')))
        h=int(t is not None and t<=520)
        require(f+s==(105 if role=='seen' else 150) and f>0 and s>0 and (tp,fn,tn)==(f*h,f*(1-h),s-fp)
           and 0<=fp<=s and (h or fp==0),'timer matrix')
        require(t is None or t>0,'one-based')
        if m in fixed:require(t==fixed[m],'fixed trigger')
        if m.startswith('cal_timer'):
            if m=='cal_timer4':
                sec=table[d,p,role,a,'cal_timer']['trigger']
                require(t==(((int(sec)+3)//4*4) if sec else None),'rounded timer')
            alt=table[d,p,'seen' if role=='unseen' else 'unseen',a,m]
            require(alt['trigger']==r['trigger'] and alt['n_cal_success']==r['n_cal_success'],'timer refit on scored role')
        sp=Q(tn,s);remaining=Q(520-t,520) if h else 0
        scores=dict(bACC=(h+sp)/2,wACC=Q(tp+tn,f+s),TWA=(remaining+sp)/2,specificity=sp,credit=remaining,
                    **{'recall'+str(k):int(h and t<=520-k) for k in LEADS})
        for col,v in scores.items():near(r[col],v,'timer '+col)
        if d=='7':
            for col in (*scores,'failures','successes','tp','fp','tn','fn'):
                near(panels[p,role,a,m][col],r[col],'timer mismatch')
    return len(table)

def check_tails(folder,methods):
    primary=unique(rows(folder,'alarm_comparison.csv'),('method','partition','role','alpha'))
    xs=unique(rows(folder,'ending_panels.csv'),('method','partition','role','alpha','thresholds'))
    require(set(xs)==set(itertools.product(methods,('0','1','2'),ROLES,ALPHAS,('fixed','recalibrated'))),'ending coverage')
    group=defaultdict(list)
    for key,row in xs.items():
        m,p,r,a,threshold=key
        ref=primary[key[:4]]
        f,s,tp,fp,fn,tn,n=map(int,(row[k] for k in ('failures','successes','tp','fp','fn','tn','changed_times')))
        require((f,s)==(int(ref['failures']),int(ref['successes'])) and tp+fn==f and fp+tn==s and
                min(tp,tn,fp,fn)>=0 and abs(tp-int(ref['tp']))+abs(fp-int(ref['fp']))<=n<=f+s,'tail counts')
        near(row['bACC'],(Q(tp,f)+Q(tn,s))/2,'tail bACC')
        lead=(2*float(row['TWA'])-tn/s)*520*f
        early=float(row['recall100'])*f
        near(early,round(early),'tail lead count')
        require(abs(round(lead)-lead)<1e-7 and 0<=round(early)<=tp and
                100*round(early)<=round(lead)<=519*round(early)+99*(tp-round(early)),'tail credit')
        for k in ('fp','tp','bACC','TWA','recall100'):
            near(row['change_'+k],float(row[k])-float(ref[k]),'tail delta '+k)
        if threshold=='fixed':
            require(n==int(ref['fp'])-fp and tp==int(ref['tp']),'fixed cutoff changes')
            near(row['recall100'],ref['recall100'],'fixed hits')
            near(row['change_TWA'],Q(n,2*s),'fixed credit delta')
        if m in ('safe_mlp','safe_lstm') or m.startswith('safe-last/'):
            require(n==0,'changed unpooled detector')
        if n==0:
            for k in ('fp','tp','bACC','TWA','recall100'):near(row[k],ref[k],'unchanged predictions')
        group[m,r,threshold].append(row)
    sums=unique(rows(folder,'ending_means.csv'),('method','role','thresholds'))
    require(set(sums)==set(group),'tail means')
    for key,r in sums.items():
        for col in ('bACC','TWA','recall100','change_bACC','change_TWA','change_recall100','changed_times'):
            near(r[col],mean(float(u[col]) for u in group[key]),('tail mean',key,col))
    return len(xs)

def check_identity(results):
    related=read(results/'related.json')
    x=read(results/'overlap.json')
    matrix={(u['first'],u['second']):(u['matched_length_and_flag'],u['same_success']) for u in related['matched_ids']}
    require(set(matrix)==set(itertools.combinations(ALL,2)) and len(x['metadata']['pairs'])==45,'pair grid')
    for u in x['metadata']['pairs']:
        a,b=u['left'],u['right']
        require(matrix.pop((a,b))==(u['records_matching'],u['successes_matching']),'pair counts')
        require((u['group']=='within')==((a<505)==(b<505)),'block')
    require(not matrix,'pair coverage')
    groups=set(itertools.combinations((7,101,505,606),2))
    for u in x['feature_comparison']:
        groups.remove((u['first'],u['second']))
        require(len(u['matched_tasks'])==len(set(u['matched_tasks']))==u['matched_count'] and
             set(u['matched_tasks'])<=set(range(10)),'between-panel hits')
    require(not groups and x['stream_count']==40 and x['negative_pairs']==720 and 0<=x['negative_matches']<=720,'negative pairs')
    w=read(results/'within.json')
    src=read(HERE/'compute/inputs.json')['files']['hns']
    require(w['archive_sha256']==src['sha256'] and w['size']==src['size'] and w['episode_count']==500,'within source')
    require(set(w['prefixes'])=={'w1','w10','w25','complete'} and
            w['windows']==dict(distinct=49953,repeated_across_episodes=0,total=49953),'pooled windows')
    for name,d in w['prefixes'].items():
        require(d['unique']==500 and d['exact_pairs']==d['across_tasks']==0,'pooled prefixes')
        require([r['partition'] for r in d['roles']]==[0,1,2] and all(len(r)==11 and sum(abs(v) for k,v in r.items()
                if k!='partition')==0 for r in d['roles']),'roles')
    tail=read(results/'ending_checks.json')
    totals=tail['totals']
    require([totals[k]['count'] for k in ('1','2','3','all')]==[77,57,58,192],'ending groups')
    for rule in ('valid_mean','last_pad','zero_pad','last_four','tile','last_only'):
        parts=[totals[k]['rules'][rule] for k in ('1','2','3')]
        total=totals['all']['rules'][rule]
        for k in ('matches','numeric_matches'):
            require(total[k]==sum(p[k] for p in parts),'partial count')
        require(total['max_abs']==max(x['max_abs'] for x in parts),'partial maximum')
    for d in (tail,x,w):
        require(re.fullmatch('[0-9a-f]{64}',d['commitment']),'bad commitment')

def check(path,results,methods,with_index):
    if with_index:
        study=HERE/'locked' if (HERE/'locked').exists() else HERE.parent
        base=reference(HERE/'index',study/'protocol/splits.csv')
    else:base=None
    n=check_envelopes(path,base)
    t=check_times(path,results)
    m=check_tails(path,methods)
    check_identity(results)
    print('Checked',n,'credit budgets,',t,'timer settings,',m,'ending comparisons and source summaries.')
    print('Checked the credit curves against exact local lengths.' if base else
          'Offline checks use only aggregates. Restore the source index for the order-statistic proof.')
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--with-index',action='store_true')
    a.add_argument('--folder',type=Path,default=HERE/'results')
    args=a.parse_args()
    check(args.folder,args.folder,METHODS,args.with_index)
