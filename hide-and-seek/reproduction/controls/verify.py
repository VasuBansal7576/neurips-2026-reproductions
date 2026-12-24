"""Offline arithmetic certificate. Uses aggregate counts only, not timers.py or scientific packages."""
import argparse,csv,json,math,itertools
from collections import defaultdict
from fractions import Fraction as Q
from functools import lru_cache
from pathlib import Path
from statistics import mean
HERE=Path(__file__).resolve().parent
LEADS=(0,20,50,100,200)
ALL=(7,101,202,303,404,505,606,707,808,909)
ROLES=('seen','unseen')
ALPHAS=('0.15','0.20','0.25')
METHODS=('hide_seek','safe_mlp','safe_lstm','uniform','shared4/safe_mlp','shared4/safe_lstm','safe-last/safe_mlp','safe-last/safe_lstm')
CLOCKS=('cal_timer','cal_timer4','always','never','deadline','minus20','minus50','minus100','minus200')
HELD=({0,3,5},{5,7,8},{6,8,9})
TIMES=(40,100,200,300,400)
STAT=('peak','current')
def require(ok,msg):
    if not ok:raise ValueError(msg)
def near(observed,want,where):
    if want is None:require(observed=='','unexpected value in '+str(where));return
    if not math.isclose(float(observed),float(want),abs_tol=2e-12,rel_tol=0):
        raise ValueError('numeric disagreement '+str(where)+' '+str(observed)+' vs '+str(want))
def rows(folder,name):
    with (folder/name).open(newline='') as file:
        rs=list(csv.DictReader(file))
    require(rs and None not in rs[0],'incomplete '+name)
    return rs
def unique(items,fields):
    out={}
    for row in items:
        tag=tuple(row[k] for k in fields)
        require(tag not in out,'duplicate row '+str(tag))
        out[tag]=row
    return out
def clocks(folder):
    groups=defaultdict(dict)
    for r in rows(folder,'deadline_counts.csv'):
        p,t,role=int(r['partition']),int(r['task']),r['role']
        require(0<=p<=2 and 0<=t<10 and role in ROLES,'identity')
        require((t in HELD[p])==(role=='unseen') and t not in groups[p,role],'split')
        f,s=int(r['failures']),int(r['successes'])
        require(f>0 and s>0 and f+s==(50 if role=='unseen' else 15),'task total')
        limits=tuple(int(r['successes_at_'+str(520-k)]) for k in LEADS)
        require(tuple(sorted(limits))==limits and 0<=limits[0]<=limits[-1]<=s,'invalid nested survivors')
        groups[p,role][t]=(f,s,limits)
    require(len(groups)==6 and sum(map(len,groups.values()))==30,'missing tasks')
    for p,role in groups:
        require(set(groups[p,role])==(HELD[p] if role=='unseen' else set(range(10))-HELD[p]),'task labels')
    for p,q in itertools.combinations(range(3),2):
        for t in HELD[p]&HELD[q]:
            require(groups[p,'unseen'][t]==groups[q,'unseen'][t],'overlap mismatch')
    return groups
@lru_cache(maxsize=5000)
def ceilings(points,budget):
    """Fixed time limit, one item per task. Enumerate all task subsets. Sort for the fractional bound."""
    # points = (cost in false positives of warning by D-L, failures caught).
    f=sum(y for x,y in points)
    price=sum(x for x,y in points)
    whole=int(budget>=price)
    mixed=Q(budget,price) if price and budget<price else Q(1)
    discrete=0
    for n in range(1,len(points)+1):
        for group in itertools.combinations(points,n):
            if sum(x for x,y in group)<=budget:
                discrete=max(discrete,sum(y for x,y in group))
    rest=budget;free=Q(0)
    for x,y in sorted(points,key=lambda z:Q(z[0],z[1])):
        if x<=rest:free+=y;rest-=x
        else:free+=Q(rest*y,x);break
    return dict(clock=whole,mixture=mixed,by_task=Q(discrete,f),by_task_mix=free/f)
def frontiers(groups):
    return {(p,role,k,b):ceilings(tuple(sorted((counts[j],f) for f,s,counts in block.values())),b)
             for (p,role),block in groups.items() for j,k in enumerate(LEADS)
             for b in range(1+sum(s for f,s,counts in block.values()))}
def check_frontiers(folder,ceil):
    record={}
    for r in rows(folder,'time_envelopes.csv'):
        if r['benefit']=='credit':continue
        p,role,k,b=int(r['partition']),r['role'],int(r['benefit'].removeprefix('recall')),int(r['fp_budget'])
        key=p,role,k,b
        require(key not in record and key in ceil,'envelope coverage')
        record[key]=1
        for n,v in ceil[key].items():near(r[n],v,(key,n))
    require(set(record)==set(ceil),'incomplete envelopes')
def check_secondary(folder):
    rs=unique(rows(folder,'by_panel.csv'),['panel','timer'])
    for trial in list(map(str,ALL))+['pooled','extension']:
        subs=list(map(str,ALL[trial=='extension':])) if trial in ('pooled','extension') else [trial]
        for step in ('1','320','420','470','500','520',''):
            r=rs[trial,step]
            f,s,tp,fp,tn,fn=[int(r[key]) for key in ('failures','successes','tp','fp','tn','fn')]
            require(f+s==500*len(subs) and min(f,s)>0 and 0<=fp<=s and tp==(f if step else 0) and tn==s-fp and fn==f-tp,'cohort totals')
            for k in ('fp','tn','fn','tp','failures','successes'):
                require(sum(int(rs[i,step][k]) for i in subs)==int(r[k]),'combined cohort')
            near(r['bACC'],(Q(tn,s)+Q(tp,f))/2,(trial,step,'bACC'))
            near(r['wACC'],Q(tn+tp,f+s),(trial,step,'wACC'))
            near(r['TWA'],(Q(tn,s)+Q(520-int(step or 520),520))/2,(trial,step,'TWA'))
            for lead in LEADS:near(r['recall'+str(lead)],int(bool(step) and int(step)<=520-lead),'timely')
    require(len(rs)==84,'ten panels, their union and the nine additional panels')
def check_alarms(folder,groups,bounds,methods):
    # Do not interpret within-task alarm times as independent draws.
    keys=['method','partition','role','alpha']
    panels=unique(rows(folder,'alarm_comparison.csv'),keys)
    expected={(m,str(p),r,a) for p,r in groups for a in ALPHAS for m in (*methods,*CLOCKS,*(('matched_role_timer',) if r=='unseen' else ()))}
    require(set(panels)==expected,'wrong methods or roles')
    acc={}
    for item in rows(folder,'alarm_counts.csv'):
        k=tuple(item[t] for t in keys)
        require(k in panels,'unknown method')
        m,p,role,a=k
        cohort=list(groups[int(p),role].values())
        f=sum(t[0] for t in cohort);s=sum(t[1] for t in cohort)
        survivors=[sum(t[2][i] for t in cohort) for i in range(len(LEADS))]
        hits=[int(item['caught_'+str(L)]) for L in LEADS]
        fp=int(item['fp']);total=int(item['lead_sum'])
        require(k not in acc and (f,s)==(int(item['failures']),int(item['successes'])),'task counts')
        require(0<=fp<=s and f>=hits[0]>=hits[-1]>=0 and sorted(hits,reverse=True)==hits,'alarm nesting')
        # Every hit contributes exactly its remaining action count at alarm.
        low=sum(n*(b-a) for n,(a,b) in zip(hits[1:],itertools.pairwise(LEADS)))
        high=sum((x-y)*(b-1) for x,y,b in zip(hits,hits[1:]+[0],LEADS[1:]+(520,),strict=True))
        require(low<=total<=high,'impossible warning sum')
        if m in ('deadline','minus20','minus50','minus100','minus200'):
            lead=0 if m=='deadline' else int(m[5:])
            require(fp==survivors[LEADS.index(lead)] and total==f*lead and hits==[f*int(L<=lead) for L in LEADS],'fixed timer differs')
        if m=='never':require(fp==hits[0]==0,'never clock')
        if m=='always':require(fp==s and total==519*f,'always clock')
        acc[k]=(f,s,fp,total,*hits)
    require(set(acc)==expected,'missing panel')
    averages=defaultdict(list)
    for key,r in panels.items():
        m,p,role,a=key;p=int(p)
        f,s,fp,total,*hits=acc[key]
        tp=hits[0];tn=s-fp;credit=Q(total,520*f)
        val=dict(failures=f,successes=s,tp=tp,fp=fp,fn=f-tp,tn=tn,credit=credit,specificity=Q(tn,s),
                 bACC=(Q(tp,f)+Q(tn,s))/2,wACC=Q(tp+tn,f+s),TWA=(credit+Q(tn,s))/2)
        for lead,caught in zip(LEADS,hits):
            t='recall'+str(lead);val[t]=Q(caught,f)
            for rule,limit in bounds[p,role,lead,fp].items():
                val[t+'_'+rule]=limit;val[t+'_minus_'+rule]=val[t]-limit
        for name,x in val.items():near(r[name],x,(key,name))
        averages[m,role,a].append(val)
    means=unique(rows(folder,'alarm_means.csv'),['method','role','alpha'])
    require(set(means)==set(averages),'coverage of means')
    for key,vals in averages.items():
        require(len(vals)==3,'folds')
        for name in vals[0]:
            near(means[key][name],mean(v[name] for v in vals),(key,name))
    return len(panels)
def check_votes(folder,groups,methods):
    tag=['role','action','statistic','partition','task']
    votes=unique(rows(folder,'pair_votes.csv'),tag)
    tasks=unique(rows(folder,'landmark_tasks.csv'),tag)
    parts=unique(rows(folder,'landmark_partitions.csv'),tag[:4])
    means=unique(rows(folder,'landmark_means.csv'),tag[:3])
    require(len(parts)==60 and len(means)==20 and set(votes)==set(tasks),'rank table completeness')
    values=defaultdict(list);clusters=defaultdict(list);risk={}
    for key,r in votes.items():
        role,t,stat,p,k=key
        require(key[:4] in parts and stat in STAT and int(t) in TIMES,'unexpected landmark')
        f,s=int(r['failures']),int(r['successes'])
        total,ok,_=groups[int(p),role][int(k)]
        require(f==total and 0<=s<=ok and (int(t)>100 or s==ok),'risk set')
        active=(role,t,p,k)
        require(risk.setdefault(active,s)==s,'inconsistent current vs peak')
        require((r['eligible']=='True')==bool(s),'eligibility')
        for name in ('failures','successes','eligible'):require(r[name]==tasks[key][name],'changed supports')
        for m in methods:
            v=r[m]
            if not s:
                require(v==tasks[key][m]=='','one-class task');continue
            require(0<=int(v)<=2*f*s,'outside possible pair count')
            x=Q(int(v),2*f*s)
            near(tasks[key][m],x,(key,m))
            values[key[:4],m].append(x)
            if role=='unseen' and t=='100' and stat=='peak':clusters[m,k].append(x)
    require(len(votes)==300,'tasks or roles missing')
    for (p,role),block in groups.items():
        for t in block:
            succ=[risk[role,str(time),str(p),str(t)] for time in TIMES]
            require(succ==sorted(succ,reverse=True),'increasing survivors')
    allvals=defaultdict(list)
    for key,r in parts.items():
        role,t,stat,p=key;active=groups[int(p),role]
        require(len(active)==int(r['total_tasks']) and sum(f+risk[role,t,p,str(j)] for j,(f,s,g) in active.items())==int(r['active']),'coverage')
        for m in methods:
            arr=values[key,m];v=mean(arr) if arr else None
            near(r[m],v,key)
            require(len(arr)==int(r['eligible_tasks']),'eligibility coverage')
            if arr:allvals[key[:3],m].append(v)
    saved=json.loads((folder/'landmark.json').read_text())
    require(saved['draws']==4095 and set(saved['estimates'])==set(methods),'resample record')
    for key,r in means.items():
        for m in methods:
            arr=allvals[key,m];want=mean(arr) if len(arr)==3 else None
            near(r[m],want,key)
            if key==('unseen','100','peak'):
                stat=saved['estimates'][m]
                near(stat['auc'],want,m)
                each=[mean(block) for (name,i),block in clusters.items() if name==m]
                require(len(each)==7,'independent task count')
                near(stat['equal_task'],mean(each),m)
                if m!='hide_seek':
                    near(saved['gaps'][m]['hns_minus'],Q(str(saved['estimates']['hide_seek']['auc']))-want,'paired rank gap')
    return len(votes)
def verify(folder,methods=METHODS):
    groups=clocks(folder);bounds=frontiers(groups)
    check_secondary(folder)
    check_frontiers(folder,bounds)
    n=check_alarms(folder,groups,bounds,methods)
    ranks=check_votes(folder,groups,methods)
    print('PASS 10 length panels,',len(bounds),'timer budgets,',n,'operating points,',ranks,'task-level ranking rows')
    print('Arithmetic only. Upstream identity, episode predictions and resampling require separate evidence.')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--folder',type=Path,default=HERE/'results');a=ap.parse_args();verify(a.folder)
