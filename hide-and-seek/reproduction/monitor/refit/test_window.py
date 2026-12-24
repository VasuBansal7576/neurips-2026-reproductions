"""Differential gates for the history treatment. Synthetic CPU only."""
from __future__ import annotations
from pathlib import Path
import sys
import os

BASE=Path(__file__).resolve().parent
sys.path.insert(0,str(BASE.parents[1]))
sys.path.insert(0,str(BASE))

import tempfile
from dataclasses import replace
import numpy as np
import torch

from hns import data,fixture,models,training,spec,persist
from window import Detector,Sampler,Fit,need


def explicit(model,x,clock):
    n=model.cfg.context
    out=[]
    for t in range(x.size(1)):
        end=t+(clock!='past')
        idx=range(end-n,end)
        block=torch.stack([x[:,j] if j>=0 else torch.zeros_like(x[:,0]) for j in idx],dim=1)
        h,_=model.backbone(block)
        out.append(model.head(h[:,-1]).squeeze(-1))
    return torch.stack(out,dim=1)


def gradients():
    torch.manual_seed(314)
    cfg=replace(spec.spec('hide_seek'),hidden=5)
    count=0
    for k in (1,2,5,16):
        cfg=replace(cfg,context=k)
        model=Detector(7,cfg,'past').double()
        for t in (1,8,16,17,22):
            source=torch.randn(4,t,7,dtype=torch.float64)
            for clock in ['past','current']:
                model.clock=clock
                x=source.clone().requires_grad_(True)
                y=model(x)
                target=explicit(model,x,clock)
                torch.testing.assert_close(y,target,rtol=1e-11,atol=1e-12)
                if clock=='past':
                    need(torch.unique(y[:,0]).numel()==1,'one initial value')
                if clock=='current' and t>1:
                    torch.testing.assert_close(y[:,:-1],explicit(model,x,'past')[:,1:],rtol=1e-11,atol=1e-12)
                for z in (y,target):
                    need(torch.all(torch.isfinite(z)),'finite')
                variables=[x,*model.parameters()]
                multiplier=torch.randn(y.shape,dtype=y.dtype)
                a=torch.autograd.grad((y*multiplier).sum(),variables,allow_unused=True)
                b=torch.autograd.grad((target*multiplier).sum(),variables,allow_unused=True)
                for g,h,w in zip(a,b,variables,strict=True):
                    if g is None:g=torch.zeros_like(w)
                    if h is None:h=torch.zeros_like(w)
                    torch.testing.assert_close(g,h,rtol=1e-10,atol=1e-11)
                if clock=='past':need(a[0][:,-1].count_nonzero()==0,'no final feature')
                count+=1
    print('Checked',count,'explicit vs optimized outputs, input and parameter gradients.')


def checks():
    cfg=replace(spec.spec('hide_seek'),epochs=2,warmup=1,hidden=6)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'array.npz'
        np.savez(p,**fixture.fixture())
        src=data.Source(p,synthetic=True)
        assignments=spec.partition(1)
        train=data.stage(src,[r for r in assignments if r.role=='train'],cfg,'cpu',phase='train')
        test=data.stage(src,[r for r in assignments if r.role!='train'],cfg,'cpu',phase='evaluate')
        original=training.Engine(cfg,8,1,'cpu')
        reference=Fit(train,cfg,'short','cycle',1,'cpu')
        need(reference.initial==persist.model_digest(original.model),'initialization parity')
        control={}
        for epoch in (1,2):
            info=original.epoch(train,epoch)
            item=reference.epoch(epoch,lambda:None)
            need(info['draw_sha256']==item['draw_sha256'],'cycle identity')
            need(persist.model_digest(original.model)==persist.model_digest(reference.model),'original update')
            control[epoch]=item['draw_sha256']
        for rule in ('cycle','replace'):
            histories=[]
            for clock in ('current','past'):
                fit=Fit(train,cfg,clock,rule,1,'cpu')
                need(fit.initial==reference.initial,'same parameters')
                for t in (1,2):
                    st=fit.epoch(t,lambda:None)
                    need(st['intra_active']==(t==2) and len(st['steps'])==4,'warmup')
                    need((st['draw_sha256']==control[t])==(rule=='cycle'),'draw history')
                scores=fit.predict(test,lambda:None)
                need([len(v) for v in scores]==test.ns,'valid scoring')
                if clock=='past':need(len({v[0] for v in scores})==1,'first score')
                histories.append([e['draw_sha256'] for e in fit.history])
            need(histories[0]==histories[1],'pairing')
        print('Checked both samplers, exact original updates, four arm fits, 290 held-out score lengths each.')
    # Control the boundary analytically. Every first output equals the band center.
    p=.5
    h=1.
    z=p+h*1e-8
    need(p<z and np.float32(z)==p and np.float32(p)>=np.float32(z) and
         not np.float32(p)>np.float32(z),'threshold tie example')
    print('At center .5, spread adjustment 1e-8, multiplier 1, FP32 rounding can create a first-step tie.')


if __name__=='__main__':
    training.configure('cpu')
    gradients()
    checks()
