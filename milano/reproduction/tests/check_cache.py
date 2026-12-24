"""Training parity and rejection tests for the optional CPU/GPU split."""
from pathlib import Path
import io
import numpy as np
import torch

from coupling_cache import CheckedPairs,compute
from milano import read_grid,make_target,annulus,sample_target
from learn import Fit


def reject(function):
    try:
        function()
    except ValueError:
        return
    raise AssertionError('Expected a rejection')


def main():
    torch.set_num_threads(1)
    data=read_grid(Path(__file__).resolve().parents[1]/'data/milano_grid_corrected.npy')
    target=make_target(data)
    options=dict(width=12,depth=2,batch=24)
    model=Fit(target,9,"cpu",**options)
    direct=[model.update() for _ in range(3)]
    restored=Fit(target,9,"cpu",**options)
    start=restored.update()
    checkpoint=restored.checkpoint(training=True)
    parts=[compute(target,9,i,i+1,batch=24) for i in (1,2)]
    cached=CheckedPairs(target,9,1,3,parts,batch=24,recheck=True)
    restored=Fit(target,9,"cpu",**options)
    restored.restore(checkpoint,resume=True)
    split=[start,restored.update(cached),restored.update(cached)]
    assert cached.finish()['verified_batches']==2
    for x,y in zip(direct,split,strict=True):
        for k in ('loss','cfm','penalty','grad_norm','lr','sinkhorn_iters','jitter_hits'):
            assert x[k]==y[k],(k,x[k],y[k])
    for a,b in zip(model.net.parameters(),restored.net.parameters(),strict=True):
        assert torch.equal(a,b)
    print("PASS direct vs cached identical optimizer outcomes after resuming")
    reject(lambda:CheckedPairs(target,9,1,3,parts[::-1],batch=24))
    reject(lambda:CheckedPairs(target,9,1,3,parts[:1],batch=24))
    reject(lambda:CheckedPairs(target.T,9,1,3,parts,batch=24))
    reject(lambda:CheckedPairs(target,10,1,3,parts,batch=24))
    corrupt=CheckedPairs(target,9,1,3,parts,batch=24)
    reject(corrupt.finish)
    z=annulus(24,1009)
    x=sample_target(target,24,1010)
    reject(lambda:corrupt(z+.01,x))
    corrupt.values[0]=corrupt.values[0,::-1]
    reject(lambda:corrupt(z,x))
    print("PASS rejects reordering, lost blocks, stale PMF, wrong seed, partial use, bad draws and altered assignments")


if __name__=='__main__':
    main()
