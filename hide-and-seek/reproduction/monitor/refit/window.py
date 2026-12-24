"""Independent temporal alignment and balanced sampling controls. No archived code imported."""
from __future__ import annotations

from dataclasses import replace
import json
import math
import time
import statistics

import numpy as np
import torch
import torch.nn.functional as F

from hns import training,spec,models,persist


def need(ok,msg):
    if not ok:raise ValueError(msg)


class Detector(models.Detector):
    def __init__(self,dim,cfg,clock):
        need(clock in ('short','current','past'),'clock choice')
        super().__init__(dim,cfg)
        self.clock=clock

    def forward(self,x):
        if self.clock=='short':
            return super().forward(x)
        n=self.cfg.context
        # Both arms are the same shape with exactly n recurrent transitions
        # for each retained logit. The omitted positions contribute no loss.
        lag=int(self.clock=='past')
        series=x[:,:x.size(1)-lag]
        y=F.pad(series,(0,0,n-1+lag,0))
        return super().forward(y)[:,n-1:]


class Sampler:
    """Both replay arms draw the same examples. Pairwise hinge expects failures first."""
    def __init__(self,data,cfg,rule,seed):
        self.data=data
        self.cfg=cfg
        self.rule=rule
        self.f=np.flatnonzero(np.array(data.failure,dtype=bool))
        self.s=np.flatnonzero(np.logical_not(data.failure))
        self.seed=seed
        self.rng=np.random.RandomState(seed)
        self.n=0
        need(rule in ('cycle','replace') and len(self.f) and len(self.s)
             and cfg.method=='hide_seek' and cfg.batch==64 and cfg.balanced,'sampling configuration')

    def next(self,epoch):
        need(self.n+1==epoch and 0<epoch<=self.cfg.epochs,'epoch order')
        self.n=epoch
        data=self.data
        if self.rule=='cycle':
            groups=spec.schedule(data.rows,data.failure,self.cfg,epoch)
        else:
            groups=[]
            for _ in range((len(data.rows)+63)//64):
                batch=np.concatenate([self.rng.choice(pool,32,replace=True) for pool in (self.f,self.s)])
                self.rng.shuffle(batch)
                groups.append(sorted(batch.tolist(),key=lambda j:not data.failure[j]))
        need(all(len(b)==64 and all(data.failure[j]==(k<32) for k,j in enumerate(b)) for b in groups),
             'paired class order')
        return groups


class Fit:
    def __init__(self,data,cfg,clock,sampler,seed,device):
        self.model=None
        self.clock=clock
        self.rule=sampler
        self.seed=seed
        self.device=device
        self.cfg=cfg
        self.data=data
        need(all(r.seed==seed and r.role=='train' for r in data.rows),'training split')
        torch.manual_seed(seed)
        self.model=Detector(data.data.shape[-1],cfg,clock).to(device)
        self.initial=persist.model_digest(self.model)
        self.opt=models.optimizer(self.model,cfg)
        self.draws=Sampler(data,cfg,sampler,seed)
        self.history=[]

    def epoch(self,epoch,check):
        started=time.perf_counter()
        self.model.train()
        d=self.data
        cfg=self.cfg
        groups=self.draws.next(epoch)
        draw=persist.fingerprint([[d.rows[i].key for i in b] for b in groups])
        flat=sum(groups,[])
        sequence=torch.tensor(flat,device=self.device,dtype=torch.long)
        records=[]
        timings=[]
        for sub in sequence.split(64):
            check()
            if self.device=='cuda':
                a,z=(torch.cuda.Event(enable_timing=True) for _ in range(2))
                a.record()
            else:
                a=time.perf_counter()
            self.opt.zero_grad(set_to_none=True)
            x=d.data.index_select(0,sub).float()
            lens=d.lengths.index_select(0,sub)
            fails=d.labels.index_select(0,sub)
            loss,telemetry=models.detector_loss(self.model,self.model(x),lens,fails,cfg,epoch,d.counts)
            loss.backward()
            self.opt.step()
            records.append(telemetry)
            if self.device=='cuda':
                z.record();timings.append((a,z))
            else:
                timings.append(time.perf_counter()-a)
        audit=torch.stack(records).cpu().numpy()
        times=[a.elapsed_time(b)/1000 for a,b in timings] if self.device=='cuda' else timings
        need(np.isfinite(audit).all() and len(groups)==4,'fit telemetry')
        obj=dict(epoch=epoch,draw_sha256=draw,unique=len(set(flat)),draws=len(flat),
                 seconds=time.perf_counter()-started,steps=[[t,*map(float,v)] for t,v in zip(times,audit)],
                 intra_active=epoch>cfg.warmup)
        self.history.append(obj)
        return obj

    def predict(self,data,check):
        need(len(self.history)==self.cfg.epochs and all(r.role!='train' and r.seed==self.seed for r in data.rows),
             'final epoch and nontraining assignments')
        return training.infer(self.model,data,self.cfg,check=check)
