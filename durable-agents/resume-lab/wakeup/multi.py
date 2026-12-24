"""Finite model cross-checks for the multi-symbol extension. No external dependencies."""
from __future__ import annotations
from collections import deque
from itertools import product,combinations
from grade import need,load,fetch,sha,ROOT
from latest import stream_size,encode,merge,symbol,step,answer

def test(n,k):
    # An explicitly represented authority is independent of each implementation under test.
    # The queue key includes the complete oracle prefix and both implementations. A transition
    # to a visited key is safe to stop, so repeated identical notices can occur without bound.
    empty=tuple([-1]*n)
    q=deque([(empty,0,0)]);seen=set(q);streaming=set();pool=set()
    checked=0;repeats=0;merges=0
    while q:
        history,local,z=q.popleft()
        expected=next((s for s in reversed(history) if s!=-1),0)
        need(answer(n,k,local)==symbol(n,k,z)==expected,'prefix')
        streaming.add(local);pool.add(z)
        singles=[]
        for i,prior in enumerate(history):
            j=i+1
            if prior!=-1:singles.append(encode(n,k,j,prior))
            for s in range(k) if prior==-1 else (prior,):
                new=history[:i]+(s,)+history[i+1:]
                candidate=(new,step(n,k,local,j,s),merge(n,k,z,encode(n,k,j,s)))
                checked+=1
                if prior!=-1:repeats+=1
                if candidate not in seen:
                    q.append(candidate);seen.add(candidate)
        # Every split into two complementary pieces. Duplicate a chunk on both sides and
        # check reversing the arguments. Other overlaps reduce by idempotence of max.
        # Complementary subsets paired with their reverse need only one orientation here.
        for mask in range(1<<max(0,len(singles)-1)):
            a=b=0
            for idx,e in enumerate(singles):
                if mask&(1<<idx):a=max(a,e)
                else:b=max(b,e)
            need(max(a,b)==z and max(b,a,a)==z and max(z,b,b)==z,'merge')
            merges+=1
    need(len(seen)==(k+1)**n,'all partial histories')
    need(len(streaming)==stream_size(n,k) and len(pool)==1+n*(k-1),'state counts')
    return dict(n=n,k=k,histories=len(seen),transitions=checked,duplicates=repeats,partitions=merges,
                streaming=len(streaming),mergeable=len(pool),difference=len(pool)-len(streaming))
def lower(n,k):
    # Explicit fooling set for a sequential reader. Elements are empty or one notice.
    base=[((j,s),) for j in range(1 if n%2 else 2,n+1,2) for s in range(k)]
    if not n%2:base.append(())
    for a,b in combinations(base,2):
        (i,x),(j,y)=sorted((max(a,default=(0,0)),max(b,default=(0,0))))
        ext=[] if x!=y else [(i+1,(x+1)%k)]
        need(not ext or i<i+1<j,'legal suffix')
        need(max([(i,x)]+ext)[1]!=max([(j,y)]+ext)[1],'fooling set')
    need(len(base)==stream_size(n,k),'lower count')
    return len(base)

def overlap_windows(n,k):
    # Every single-symbol state collision is confined to adjacent revisions.
    # A collision set for that symbol is precisely a matching on its revision path.
    # Enumerate all such matches. Cross-symbol tests below independently reject pairs
    # whose identical merge inputs would need to give different outputs.
    def candidates(s):
        start=0 if s==0 else 1
        boundaries=range(start,n)
        for mask in range(1<<len(boundaries)):
            if mask&(mask>>1):continue
            yield tuple(i for j,i in enumerate(boundaries) if mask&(1<<j))
    total=legal=0;stream=n*k+1;both=n*k+1
    for groups in product(*(tuple(candidates(s)) for s in range(k))):
        total+=1
        joins=[j for g in groups for j in g]
        count=1+n*k-len(joins);stream=min(stream,count)
        if len(joins)!=len(set(joins)):continue
        legal+=1;both=min(both,count)
    need(stream==lower(n,k) and both==1+n*(k-1),'collision search')
    return dict(n=n,k=k,candidates=total,unruled=legal,stream=stream,merge=both)
def conflict(n,k):
    # Exhibit two pairs with the *same ordered compact inputs* and conflicting required answers.
    samples={}
    for j,s in product(range(1,n+1),range(k)):
        for i,b in product(range(1,n+1),range(k)):
            if j==i:continue
            key=(step(n,k,0,j,s),step(n,k,0,i,b))
            case={'notices':[[j,s],[i,b]],'want':max((j,s),(i,b))[1]}
            if key in samples and samples[key]['want']!=case['want']:
                return dict(inputs=list(key),left=samples[key],right=case)
            samples[key]=case
    return None
def prove():
    rule=load(fetch(ROOT/'multi.lock'))
    need(rule['plan']==sha(fetch(ROOT/'MULTI-PLAN.md')) and rule['previous']==sha(fetch(ROOT/'order.lock')),'multi plan')
    grid=[];alt=[]
    for n,k in product(range(6),range(2,6)):
        row=test(n,k);gap=row['difference']
        need(gap==(n//2)*(k-2),'difference')
        need(lower(n,k)==row['streaming'],'bound')
        # The actual pair-bucket code can have collisions even when a better merge-capable
        # code of equal size exists, e.g. the binary case.
        if gap:need(conflict(n,k),'must see a conflict')
        grid.append(row);alt.append(overlap_windows(n,k))
    return dict(checks=grid,collisions=alt,conflict=conflict(2,3))
if __name__=='__main__':
    p=prove()
    print({j:sum(r[j] for r in p['checks']) for j in ['histories','transitions','duplicates','partitions']})
    print('patterns',sum(r['candidates'] for r in p['collisions']),p['conflict'])
