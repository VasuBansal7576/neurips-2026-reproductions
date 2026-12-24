"""Decide which kind of check to run, given immutable, versioned facts in arbitrary order.

These values are intentionally insufficient for authorizing an effect, enforcing delivery,
detecting missing updates or reconstructing an exact revision. See PROOF.md.
"""
from __future__ import annotations

def valid(condition):
    if not condition:raise ValueError('expected a bounded nonnegative integer or a valid alphabet symbol')
def parameters(n,k):
    valid(type(n) is int and n>=0 and type(k) is int and k>=2)
def message(n,k,j,s):
    parameters(n,k)
    valid(type(j) is int and 1<=j<=n and type(s) is int and 0<=s<k)

def encode(n:int,k:int,j:int,s:int)->int:
    """Summary of a single (revision, symbol) event. Use zero for an empty set."""
    message(n,k,j,s)
    end=j*(k-1)
    return end - ((end-s)%k)
def merge(n:int,k:int,left:int,right:int)->int:
    """Compatible partial views may overlap. The same revision must have the same symbol."""
    parameters(n,k)
    valid(all(type(x) is int and 0<=x<=n*(k-1) for x in (left,right)))
    return max(left,right)
def symbol(n:int,k:int,code:int)->int:
    return merge(n,k,code,0)%k
def stream_size(n:int,k:int)->int:
    parameters(n,k)
    return k*((n+1)//2)+int(n%2==0)
def step(n:int,k:int,state:int,j:int,s:int)->int:
    """Smaller nonmergeable alternative. Needs the full original message on every update."""
    message(n,k,j,s)
    valid(type(state) is int and 0<=state<stream_size(n,k))
    extra=int(n%2==0)
    incoming=(j-extra)//2
    current=(state-extra)//k
    if incoming>current or (incoming==current and j%2==n%2):
        return extra+k*incoming+s
    return state
def answer(n:int,k:int,state:int)->int:
    valid(type(state) is int and 0<=state<stream_size(n,k))
    return (state-int(n%2==0))%k if state else 0
