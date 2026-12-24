"""Finite checks for the binary wake decision. Does not write or query any user data."""
from __future__ import annotations
from collections import Counter
from itertools import product,permutations,combinations
from math import factorial
from pathlib import Path
from latest import encode,merge,symbol
from grade import need,require_equal,load,fetch,sha,ROOT

def orders(n):
    for order in permutations(range(1,n+1)):
        yield order
        # Insert a repeated item after its first occurrence. Each distinct sequence appears once.
        for i in range(n):
            for j in range(i+1,n+1):
                yield order[:j]+(order[i],)+order[j:]
def binary(limit=5):
    summary=[]
    total=Counter()
    for n in range(limit+1):
        c=Counter()
        seq=list(orders(n))
        need(len(set(seq))==len(seq)==factorial(n)+n*factorial(n+1)//2,'duplicate delivery enumeration')
        for states in product((0,1),repeat=n):
            for order in seq:
                c['histories']+=1
                stored=sticky=toggle=arrival=0;full=(0,0);seen={}
                for revision in order:
                    val=states[revision-1];seen[revision]=val
                    arrival=val;sticky|=val;toggle^=1
                    full=max(full,(revision,val))
                    stored=merge(limit,2,stored,encode(limit,2,revision,val))
                    expected=seen[max(seen)]
                    need(full[1]==expected==symbol(limit,2,stored),'delivered prefix oracle')
                    c['prefixes']+=1
                truth=states[-1] if states else 0
                c['approved']+=truth
                for name,out in {'overwrite':arrival,'sticky':sticky,'toggle':toggle,'full':full[1],'max':stored%2}.items():
                    c[name+'_unnecessary']+=int(out and not truth)
                    c[name+'_miss']+=int(truth and not out)
        total.update(c)
        summary.append({'n':n,**c})
    return {'by_length':summary,'total':dict(total)}

def latest(xs):
    return max(xs,default=(0,0))[1]
def witness(n,kind):
    rows=[]
    for i,j in combinations(range(n+1),2):
        if kind=='alternating':
            x=tuple((k,k%2) for k in range(1,i+1))
            y=tuple((k,k%2) for k in range(1,j+1))
        else:
            x=((i,i%2),) if i else ()
            y=((j,j%2),)
        suffix=() if i%2!=j%2 else ((i+1,(i+1)%2),)
        for path in (x+suffix,y+suffix):
            need(len(dict(path))==len(set(path)),'immutable')
            if kind=='singles':need(len(path)==len(set(path)),'no duplicates')
        need(latest(x+suffix)!=latest(y+suffix),'separation')
        rows.append([i,j,suffix,latest(x+suffix),latest(y+suffix)])
    return rows
def transition_tables(n):
    """Partition *all* deterministic machines by the state path on 1..n alternating messages.

    Each fixed path pins n distinct transition cells, even if a state recurs. Every way to fill
    the other cells and output labels in this cylinder fails the same distinguishability test.
    State 0 is initial. Counts include unreachable states and nonminimal machines.
    """
    paths={(r[0],r[1]):r for r in witness(n,'alternating')}
    counts=[]
    for m in range(1,n+1):
        collisions=Counter()
        for route in product(range(m),repeat=n):
            way=(0,)+route
            transitions={(way[i],i+1,(i+1)%2):way[i+1] for i in range(n)}
            need(len(transitions)==n,'path feasibility')
            first=next((i,j) for i,j in combinations(range(n+1),2) if way[i]==way[j])
            collision=paths[first]
            suffix=collision[2]
            if suffix:
                # One extra message takes identical states to the same known next state.
                need(transitions[(way[first[1]],*suffix[0])]==way[first[0]+1],'same transition')
            need(collision[-1]!=collision[-2],'impossible output constraint')
            collisions['same_output' if not suffix else 'same_transition']+=1
        free=(2**m)*m**(2*n*m-n)
        count=(2**m)*m**(2*n*m)
        need(sum(collisions.values())*free==count,'missing machine')
        counts.append(dict(available=m,paths=dict(collisions),tables_per_path=free,tables=count,feasible=0))
    return counts
def challenge():
    b=load(fetch(ROOT/'order.lock'))
    need(b['protocol']==sha(fetch(ROOT/'ORDER-PLAN.md')),'order plan')
    out=binary()
    out['small_automata']={str(n):transition_tables(n) for n in (1,2,3)}
    out['witnesses']={k:witness(12,k) for k in ('alternating','singles')}
    ceiling=2**63-1
    for j in [1,2,3,7,100,2**30,2**52+3,ceiling-2,ceiling-1,ceiling]:
        for value in (0,1):
            x=encode(ceiling,2,j,value)
            need(0<=x<=ceiling and x in (j,j-1) and x%2==value,'integer edge')
            if j>1:
                for prev in (0,1):
                    earlier=encode(ceiling,2,j-1,prev)
                    need(earlier<=x and (earlier<x or prev==value),'interval separation')
    out['boundary']=ceiling
    return out
if __name__=='__main__':
    r=challenge()
    print(r['total'])
    print(sum(group['tables'] for rows in r['small_automata'].values() for group in rows),'smaller machine tables excluded')
