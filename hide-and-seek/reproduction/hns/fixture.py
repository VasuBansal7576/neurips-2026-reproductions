"""Small numerical fixtures. There are no robot data or observed study outcomes here."""
from __future__ import annotations
import numpy as np


def fixture():
    rng=np.random.default_rng(10117)
    # Deliberately shuffled storage order, ragged episodes, transient disturbances.
    ids=rng.permutation(500)
    key=np.column_stack((ids//50,ids%50)).astype("<i8")
    lengths=rng.integers(9,78,500)
    offsets=np.cumsum([0,*lengths],dtype="<i8")
    success=rng.random(500)<.56
    phase=rng.uniform(-1,1,(500,1))
    hidden=rng.normal(0,.1,(int(offsets[-1]),8))
    alternate=rng.normal(0,.22,hidden.shape)
    for i,(a,b) in enumerate(zip(offsets,offsets[1:])):
        t=np.linspace(0.,1.,b-a)
        hidden[a:b,0]+=np.sin(t*11+phase[i])
        hidden[a:b,1]+=np.cos(t*4+key[i,0])
        hidden[a:b,2]+=t**2
        drift=rng.uniform(.1,.8)
        hidden[a:b,3]+=np.maximum(0,t-drift)*(-.4 if success[i] else .8)
        hidden[a:b,4]+=np.exp(-((t-.3)/.09)**2)
    return dict(key=key,offsets=offsets,success=success,hns=hidden.astype("<f2"),
                safe=(alternate+hidden[:,::-1]*.7).astype("<f2"))
