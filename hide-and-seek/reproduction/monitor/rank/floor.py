"""Validate the effect of a shared score before any observations, by two routes."""
from pathlib import Path
from fractions import Fraction as F
from itertools import product
from statistics import mean
import argparse,sys,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from compare import check,sha,table,from_table,earlier,load,SAMPLERS
TIE='2aed2e8d976d285dde94b022ea991651b96117067ce9cb624cbba0b802220ca7'

def transitions(n,w,t,v,q):
    good=w-v
    bad=(n-w-t)-(n-v-q)
    check(min(n-w-t,n-v-q,good,bad,w,t,v,q)>=0 and q-t==good+bad and n>0,'impossible floor transformation')
    before=F(2*w+t,2*n)
    after=F(2*v+q,2*n)
    check(after-before==F(bad-good,2*n),'tie credit')
    return (good,bad,before,after)

def raw_check(xs,ys,floor):
    sign=lambda x,y:(x>y)-(x<y)
    pairs=[(sign(x,y),sign(max(floor,x),max(floor,y))) for x in xs for y in ys]
    n=len(pairs)
    check(all(a==b or b==0 for a,b in pairs),'order reversal or broken tie')
    left,right=zip(*pairs)
    summary=n,left.count(1),left.count(0),right.count(1),right.count(0)
    g,b,*_=transitions(*summary)
    check((g,b)==(pairs.count((1,0)),pairs.count((-1,0))),'different vote transitions')
    check(g+b==sum(x<=floor for x in xs)*sum(y<=floor for y in ys)-
          sum(x==y<=floor for x in xs for y in ys),'independent floor counts')
    if right.count(0)==n and left.count(0)<n:
        check(max(xs+ys)<=floor,'all ties do not come from the empty window')
    return summary

def fixtures():
    count=0
    for row in product(range(4),repeat=6):
        raw_check(row[:2],row[2:5],row[5])
        count+=1
    for a in [(0,0,0,0,0),(3,2,0,3,0),(3,2,0,1,0),(3,2,1,2,0),(3,3,1,0,3)]:
        try:transitions(*a)
        except ValueError:pass
        else:raise ValueError('impossible votes accepted')
    return count

def check_floor(root,folder=None):
    ref=earlier(root)
    if folder:scores,meta=load(root,folder)
    evidence=from_table((HERE/'pairs.csv').read_bytes())
    rows=[]
    for r in evidence:
        if r['statistic']!='peak':continue
        s,p,t=r['draws'],int(r['partition']),int(r['task'])
        prev=ref[p,t,'peak']
        n=int(prev['successes'])*int(prev['failures'])
        w,h,v,q=[int(r[k]) for k in ('C_wins','C_ties','D_wins','D_ties')]
        g,b,before,after=transitions(n,w,h,v,q)
        if folder:
            x,y=[],[];floors=set()
            for e in range(50):
                values=scores[s,'past',p,t,e]
                floors.add(values[0])
                (y if meta[t,e][1] else x).append(max(values[1:]))
            check(len(floors)==1,'different empty scores')
            check(raw_check(x,y,next(iter(floors)))==(n,w,h,v,q),'raw evidence')
        rows.append(dict(draws=s,partition=p,task=t,pairs=n,wins_before=w,wins_after=v,old_ties=h,new_ties=q,
            correct_to_tie=g,wrong_to_tie=b,without=before,with_empty=after,change=after-before))
    check(len(rows)==18 and len({(r['draws'],r['partition'],r['task']) for r in rows})==18,'coverage')
    return rows

def aggregate(rows):
    combined=[]
    for sampler,p in product(SAMPLERS,[-1,0,1,2]):
        take=[r for r in rows if r['draws']==sampler and (p==-1 or r['partition']==p)]
        check(len(take)==(9 if p==-1 else 3),'partitions')
        total={k:sum(v[k] for v in take) for k in ('pairs','wins_before','wins_after','old_ties','new_ties','correct_to_tie','wrong_to_tie')}
        ranks={k:float(mean(v[k] for v in take)) for k in ('without','with_empty','change')}
        combined.append(dict(draws=sampler,partition=p,**total,**ranks))
    return combined

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=HERE.parents[1])
    ap.add_argument('--private',type=Path)
    ap.add_argument('--write',action='store_true')
    a=ap.parse_args()
    check(sha(HERE/'TIE-PLAN.md')==TIE and (HERE/'TIE-PLAN.sha256').read_text()==TIE+'  rank/TIE-PLAN.md\n','tie protocol')
    k=fixtures()
    rows=check_floor(a.root,a.private)
    archive=table(rows)
    full=aggregate(rows)
    page=(HERE/'floor.in').read_text()
    check(page.count('@@POINTS@@')==1,'view data')
    view=page.replace('@@POINTS@@',json.dumps(full,allow_nan=False,separators=(',',':'),sort_keys=True)).encode()
    for name,content in [('transitions.csv',archive),('index.html',view)]:
        f=HERE/name
        if a.write and not f.exists():
            check(a.private,'write requires raw replay')
            with f.open('xb') as sink:sink.write(content)
        check(f.read_bytes()==content,'stale '+name)
    print('Checked all',len(rows),'task appearances across samplers and',k,'artificial tie cases. Raw replay',bool(a.private))

if __name__=='__main__':main()

