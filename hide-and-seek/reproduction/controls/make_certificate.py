"""Build aggregate sufficient counts. Requires the verified private clock and result inputs."""
import argparse,csv,io,json
from pathlib import Path
from timers import HERE,STUDY,LEADS,parts,splitmap,read_source,need,csv_text,write,SEEDS
def counts(split):
    cohorts={seed:read_source(seed) for seed in SEEDS}
    need(all(x.T==520 for g in cohorts.values() for x in g if x.failure),'fixed deadline required')
    cells=[]
    for p in range(3):
        block=parts(cohorts[7],split,p)
        for role in ('seen','unseen'):
            for task in sorted({q.task for q in block[role]}):
                g=[q for q in block[role] if q.task==task]
                f=sum(x.failure for x in g);s=len(g)-f
                need(f and s,'both classes')
                cells.append(dict(partition=p,role=role,task=task,failures=f,successes=s)|
                    {'successes_at_'+str(520-L):sum(1-x.failure for x in g if x.T>=520-L) for L in LEADS})
    return {'deadline_counts.csv':csv_text(cells)}
def integer(x):
    need(abs(x-round(x))<1e-7,'noninteger evidence')
    return round(x)
def read(source,name):
    return list(csv.DictReader(io.StringIO(source[name])))
def collapse(source):
    rates=[];ranks=[]
    for r in read(source,'alarm_tasks.csv'):
        need(r['eligible']=='True','missing case class')
        f=int(r['failures'])
        rates.append({k:r[k] for k in ('method','partition','role','alpha','task','failures','successes','fp')}|
                {'lead_sum':integer(520*f*float(r['credit']))}|
                {'caught_'+str(L):integer(f*float(r['recall'+str(L)])) for L in LEADS})
    for r in read(source,'landmark_tasks.csv'):
        prefix={k:r[k] for k in ('role','action','statistic','partition','task','failures','successes','eligible')}
        n=2*int(r['failures'])*int(r['successes'])
        ranks.append(prefix|{k:(integer(float(v)*n) if v else '') for k,v in r.items() if k not in prefix})
    # The smallest training-task slices have just one failure. Keep timing
    # credits over the entire 105- or 150-episode panel in the shareable file.
    grouped={}
    for r in rates:
        columns=('method','partition','role','alpha')
        key=tuple(r[n] for n in columns)
        total=grouped.setdefault(key,{n:r[n] for n in columns})
        for name,value in r.items():
            if name not in (*columns,'task'):total[name]=total.get(name,0)+int(value)
    return {'alarm_counts.csv':csv_text(list(grouped.values())),'pair_votes.csv':csv_text(ranks)}
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--split',type=Path,default=STUDY/'protocol/splits.csv')
    p.add_argument('--folder',type=Path,default=HERE/'results')
    p.add_argument('--write',action='store_true')
    p.add_argument('--counts-only',action='store_true')
    a=p.parse_args();result=counts(splitmap(a.split))
    if not a.counts_only:
        result.update(collapse({k:(a.folder/k).read_text() for k in ('alarm_tasks.csv','landmark_tasks.csv')}))
    write(a.folder,result,a.write)
