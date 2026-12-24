"""Action-100 within-task rankings using only full observations and matched prefixes."""
import argparse,csv,gzip,hashlib,io,json,math,statistics
from fractions import Fraction as F
from itertools import groupby,product
from pathlib import Path
from collections import Counter

HERE=Path(__file__).resolve().parent
RUN=HERE.parent/'refit/results/run.json'
SPLIT='69c58c463233a6fe3a78f6db9dedfa384b32cc8c28295b4715f2643e2e5dfd41'
EARLIER='1fbfe4e02c0698d6f6ddf27f4dd96b274f320f82645691bbae769042e100e9c5'
PLAN='75f36b2c4c0c528e38d6f02eb672fb9a110ef78bec8250cfc0b2fca190dd303e'
SAMPLERS=('cycle','replace')
STATS=('peak','current')
def check(ok,msg):
    if not ok:raise ValueError(msg)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def table(rows):
    stream=io.StringIO(newline='')
    w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return stream.getvalue().encode()
def from_table(content):
    return list(csv.DictReader(io.StringIO(content.decode(),newline='')))
def synthetic():
    # Reconstruct the pad followed by slicing. Python integers are identity labels.
    x=list(range(1,26))
    cur=[0]*15+x
    old=[0]*16+x[:-1]
    for j in range(25):
        check(cur[j:j+16]==[max(0,h) for h in range(j-14,j+2)],'current sequence')
        check(old[j:j+16]==[max(0,h) for h in range(j-15,j+1)],'past sequence')
        if j:check(cur[j-1:j+15]==old[j:j+16],'pair alignment')
    # Include strong ties and unbalanced labels. The second implementation ignores order.
    cases=0
    for z in product((0,1,2),repeat=5):
        for n in (1,2,4):
            w,t=compare(z[:n],z[n:])
            i,j=compare(z[n:],z[:n])
            check(t==j and i+t+w==n*(5-n),'pair complement')
            cases+=1
    return cases

def compare(fail,success):
    check(len(fail)>0 and len(success)>0,'missing class')
    votes=Counter((u>v)-(u<v) for u in fail for v in success)
    # Recover twice the Wilcoxon U statistic via the failure midrank sum.
    seq=sorted([(v,1) for v in fail]+[(v,0) for v in success])
    pos=mid=ties=0
    for _,g in groupby(seq,key=lambda pair:pair[0]):
        block=list(g)
        high=sum(v for _,v in block)
        mid+=high*(2*pos+1+len(block))
        ties+=high*(len(block)-high)
        pos+=len(block)
    n=len(fail)
    check(mid-n*(n+1)==2*votes[1]+votes[0] and ties==votes[0],'midrank mismatch')
    return votes[1],votes[0]

def earlier(root):
    q=root/'controls/results/landmark_tasks.csv'
    check(sha(q)==EARLIER,'changed reference')
    reference={}
    for row in from_table(q.read_bytes()):
        if row['action']=='100' and row['role']=='unseen':
            key=(int(row['partition']),int(row['task']),row['statistic'])
            check(key not in reference and row['eligible']=='True','earlier tasks')
            reference[key]=row
    check(len(reference)==18,'reference coverage')
    return reference

def load(root,raw):
    f=root/'protocol/splits.csv'
    check(sha(f)==SPLIT,'split identity')
    split={(int(r['seed']),int(r['task']),int(r['episode'])):r['role']
        for r in from_table(f.read_bytes()) if r['role']!='train'}
    check(len(split)==870,'assignment counts')
    info=json.loads(RUN.read_bytes())['fits']
    evidence=json.loads((HERE.parent/'receipt.json').read_bytes())['returned']
    expected={f'{s}-{c}-p{p}' for s,c,p in product(SAMPLERS,('current','past'),range(3))}
    check(set(info)==expected,'model set')
    identity={}; scores={}
    for name,meta in sorted(info.items()):
        s,c,p=meta['sampler'],meta['clock'],meta['partition']
        check(f'{s}-{c}-p{p}'==name,'fit identity')
        path=name+'/scores.jsonl.gz'
        f=raw/path
        check(sha(f)==meta['predictions']==evidence[path],'prediction substitution')
        rows=set();first=set()
        with gzip.open(f,'rt') as g:
            for text in g:
                r=json.loads(text)
                key=(r['partition'],r['task'],r['episode'])
                T=r['T'];seq=r['scores']
                check(r['width']==4 and r['arm']=='primary' and r['method']=='hide_seek','feature path')
                check(r['partition']==p and key not in rows and split.get(key)==r['role'],'role or duplicate')
                check(type(T) is int and T>100 and len(seq)==(T+3)//4 and
                      type(r['success']) is bool and all(0<=x<=1 for x in seq[:25]),'prefix')
                mark=(T,r['success'])
                check(identity.setdefault(key[1:],mark)==mark,'outcome or duration')
                rows.add(key);first.add(seq[0])
                if r['role']=='unseen':
                    scores[s,c,*key]=seq[:25]
        check(rows=={k for k in split if k[0]==p},'missing episode')
        check(c!='past' or len(first)==1,'constant prefix')
    check(len(scores)==1800,'score coverage')
    return scores,identity

def extract(root,raw):
    reference=earlier(root)
    scores,ident=load(root,raw)
    rows=[]
    for sampler in SAMPLERS:
        for (p,t,stat),old in sorted(reference.items()):
            voters={k:[[],[]] for k in 'ABCD'}
            for e in range(50):
                x=scores[sampler,'current',p,t,e]
                y=scores[sampler,'past',p,t,e]
                success=ident[t,e][1]
                for k,seq in zip('ABCD',(x,x[:-1],y[1:],y),strict=True):
                    voters[k][int(success)].append(max(seq) if stat=='peak' else seq[-1])
            record={'draws':sampler,'partition':p,'task':t,'statistic':stat}
            for k,(n,m) in voters.items():
                check(len(n)==int(old['failures']) and len(m)==int(old['successes']),'class totals')
                record[k+'_wins'],record[k+'_ties']=compare(n,m)
            rows.append(record)
    return table(rows)

def rates(record,prior):
    n=int(prior['failures'])*int(prior['successes'])
    a={}
    for k in 'ABCD':
        w,t=[int(record[k+v]) for v in ('_wins','_ties')]
        check(min(w,t)>=0 and w+t<=n,'possible pairs')
        a[k]=F(2*w+t,2*n)
    if record['statistic']=='current':
        check(all(record['C'+v]==record['D'+v] for v in ('_wins','_ties')),'latest input')
    a.update(delay=a['B']-a['A'],matched=a['C']-a['B'],empty=a['D']-a['C'],total=a['D']-a['A'])
    check(a['total']==a['delay']+a['matched']+a['empty'],'accounting')
    for old,col in [('original','hide_seek'),('mlp','safe_mlp')]:
        scalar=float(prior[col])
        exact=F(round(2*n*scalar),2*n)
        check(abs(scalar-float(exact))<1e-12,'original pair resolution')
        a[old]=exact
        for k in ('A','D'):a[k+'_minus_'+old]=a[k]-exact
    return a

def summarize(root,counts):
    ref=earlier(root);data={}
    records=from_table(counts)
    header=['draws','partition','task','statistic']+[k+v for k in 'ABCD' for v in ('_wins','_ties')]
    for r in records:
        check(list(r)==header,'task pair fields')
        key=int(r['partition']),int(r['task']),r['statistic']
        idx=(r['draws'],*key)
        check(key in ref and r['draws'] in SAMPLERS and idx not in data,'unexpected or duplicate task')
        data[idx]=rates(r,ref[key])
    check(len(data)==36,'missing votes')
    rows=[]
    for sampler,stat in product(SAMPLERS,STATS):
        observations={(p,t):a for (x,p,t,k),a in data.items() if x==sampler and k==stat}
        check(len(observations)==9,'partition coverage')
        tasks=sorted({t for p,t in observations})
        check(len(tasks)==7,'task coverage')
        for col in next(iter(observations.values())).keys():
            values={k:v[col] for k,v in observations.items()}
            mean=statistics.mean
            partitions=[mean(v for (p,t),v in values.items() if p==i) for i in range(3)]
            bytask=[mean(v for (p,t),v in values.items() if t==i) for i in tasks]
            check(mean(partitions)==mean(values.values()),'equal partition weight')
            row={'draws':sampler,'statistic':stat,'quantity':col}
            for k,v in zip(('p0','p1','p2','mean','distinct_task_mean'),[*partitions,mean(partitions),mean(bytask)],strict=True):
                row[k]=format(float(v),'.12f')
            row.update(positive=sum(v>0 for v in values.values()),zero=sum(v==0 for v in values.values()),
                       negative=sum(v<0 for v in values.values()))
            rows.append(row)
    return table(rows)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=HERE.parents[1])
    ap.add_argument('--private',type=Path,help='Separate matched score directory. Never write episode records here.')
    ap.add_argument('--write',action='store_true')
    arg=ap.parse_args()
    check(sha(HERE/'PLAN.md')==PLAN and (HERE/'PLAN.sha256').read_text()==PLAN+'  rank/PLAN.md\n','design')
    cases=synthetic()
    pair=HERE/'pairs.csv'
    total=HERE/'effects.csv'
    if arg.write:
        check(arg.private and not pair.exists() and not total.exists(),'outputs exist or source missing')
    raw=extract(arg.root,arg.private) if arg.private else pair.read_bytes()
    summary=summarize(arg.root,raw)
    if arg.write:
        with pair.open('xb') as f:f.write(raw)
        with total.open('xb') as f:f.write(summary)
    check((raw,summary)==(pair.read_bytes(),total.read_bytes()),'ranks disagree')
    print('Action-100 ranking checked on',len(from_table(raw)),'paired task rows,',
        len(from_table(summary)),'summaries and',cases,'synthetic rankings. Raw replay',bool(arg.private))

if __name__=='__main__':main()

