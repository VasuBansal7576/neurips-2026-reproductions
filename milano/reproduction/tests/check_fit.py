"""Tiny parity fixture using the pinned release, no benchmark estimates."""
from pathlib import Path
import io
import numpy as np
import torch
from ergodic_cfm.ot_cfm import ot_coupling,transport
from experiments.milano.run_otcfm_milano import train_cfm,make_grid_sampler

import learn
import milano as m


def run():
    torch.set_num_threads(1)
    src=Path(__file__).resolve().parents[1]/'data/milano_grid_corrected.npy'
    target=m.make_target(m.read_grid(src))
    ref_sampler=make_grid_sampler(src,1.5,1e-12,nfz_discs=[((.19,.03),.1)])
    for count,key in [(8,10),(23,72),(200,302)]:
        x1=ref_sampler(count,seed=key)
        z=m.annulus(count,key-1)
        np.testing.assert_array_equal(x1,m.sample_target(target,count,key))
        np.testing.assert_array_equal(learn.pair(z,x1)[0],ot_coupling(z,x1))
    print("PASS sampler+Sinkhorn assignment at sizes 8, 23, 200")
    torch.manual_seed(6601)
    model=learn.architecture()
    print("Table 1 actual parameter count",sum(v.numel() for v in model.parameters()))
    small=dict(width=24,depth=3,batch=32)
    fit=learn.Fit(target,6601,"cpu",**small)
    # The reference derives the schedule horizon from its fixture length.
    fit.sched=torch.optim.lr_scheduler.CosineAnnealingLR(fit.opt,T_max=2)
    first=fit.update()
    checkpoint=fit.checkpoint(training=True)
    test=fit.predict(z[:24])
    second=fit.update()
    ref,losses=train_cfm(ref_sampler,2,32,.002,24,3,.05,6601,
                     nfz_discs=[((.19,.03),.1)],nfz_lambda=5.,nfz_margin=.05,nfz_steps=8)
    np.testing.assert_allclose([first["loss"],second["loss"]],losses,rtol=0,atol=1e-7)
    for a,b in zip(fit.net.parameters(),ref.parameters(),strict=True):
        torch.testing.assert_close(a,b,rtol=0,atol=1e-7)
    predictions=fit.predict(z[:24])
    np.testing.assert_allclose(predictions,transport(ref,z[:24],30),rtol=0,atol=1e-6)
    print("PASS two Adam steps, CFM and differentiable RK4 penalty, parameters, RK4 inference")
    other=learn.Fit(target,6601,"cpu",**small)
    other.restore(checkpoint,resume=True)
    np.testing.assert_array_equal(test,other.predict(z[:24]))
    restored=other.update()
    for k in ('loss','penalty','cfm','lr','grad_norm','jitter_hits'):
        assert restored[k]==second[k], k
    np.testing.assert_array_equal(other.predict(z[:24]),predictions)
    exported=learn.Fit(target,6601,"cpu",**small)
    exported.restore(other.checkpoint(),resume=False)
    np.testing.assert_array_equal(exported.predict(z[:24]),predictions)
    print("PASS resume preserves weights, optimizer, scheduler, random states and outputs bitwise on tiny CPU fixture")

if __name__=='__main__':
    run()
