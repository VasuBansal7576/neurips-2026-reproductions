"""One deterministic fit at a time. No network, multiprocess workers, AMP, TF32 or tuning."""
from __future__ import annotations

import os
import platform
import time
import numpy as np
import torch

from .models import Detector, detector_loss, optimizer, score_logits
from .persist import fingerprint
from .spec import schedule


def configure(device):
    if device not in ("cpu","cuda"):
        raise ValueError("device must be cpu or cuda")
    torch.set_num_threads(1)
    if torch.get_num_interop_threads()!=1: torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    torch.set_float32_matmul_precision("highest")
    torch.backends.cuda.matmul.allow_tf32=False
    torch.backends.cudnn.allow_tf32=False
    torch.backends.cudnn.deterministic=True
    torch.backends.cudnn.benchmark=False
    if device=="cuda":
        if os.environ.get("CUBLAS_WORKSPACE_CONFIG") not in (":4096:8",":16:8"):
            raise ValueError("set CUBLAS_WORKSPACE_CONFIG before CUDA initialization")
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA requested but unavailable, no fallback")
    gpu=device=="cuda"
    return dict(python=platform.python_version(),system=platform.system(),arch=platform.machine(),
                torch=str(torch.__version__),numpy=np.__version__,device=device,
                cuda=torch.version.cuda if gpu else None,cudnn=torch.backends.cudnn.version() if gpu else None,
                accelerator=torch.cuda.get_device_name() if gpu else None,
                capability=list(torch.cuda.get_device_capability()) if gpu else None,
                memory_bytes=torch.cuda.get_device_properties(0).total_memory if gpu else None,
                workspace=os.getenv("CUBLAS_WORKSPACE_CONFIG") if gpu else None,
                threads=torch.get_num_threads(),interop=torch.get_num_interop_threads(),
                deterministic=torch.are_deterministic_algorithms_enabled(),
                tf32=bool(torch.backends.cuda.matmul.allow_tf32 or torch.backends.cudnn.allow_tf32))


def sync(device):
    if device=="cuda": torch.cuda.synchronize()


class Engine:
    """The shuffle is an explicit function of epoch. No stochastic layers or augmentation."""
    def __init__(self,cfg,dim,seed,device):
        self.cfg=cfg
        self.seed=seed
        self.device=device
        torch.manual_seed(seed)
        self.model=Detector(dim,cfg).to(device)
        self.opt=optimizer(self.model,cfg)
        self.done=0

    def state(self,epochs):
        if self.done!=len(epochs): raise ValueError("uncommitted epoch")
        return {"model":self.model.state_dict(),"optimizer":self.opt.state_dict(),"epochs":epochs}

    def restore(self,state):
        self.model.load_state_dict(state["model"],strict=True)
        self.opt.load_state_dict(state["optimizer"])
        self.done=len(state["epochs"])
        if not 0<=self.done<=self.cfg.epochs: raise ValueError("unexpected checkpoint length")

    def epoch(self,data,epoch,*,micro=64,check=None):
        if epoch!=self.done+1:
            raise ValueError("epochs must be consecutive")
        if not 1<=micro<=64:
            raise ValueError("microbatch must be in [1,64]")
        cfg=self.cfg
        if cfg.balanced and micro<cfg.batch:
            raise ValueError("never break within-batch contrastive pairs")
        if not data.rows or any(r.seed!=self.seed for r in data.rows):
            raise ValueError("mixed training partitions")
        self.model.train()
        start=time.perf_counter()
        batches=schedule(data.rows,data.failure,cfg,epoch)
        flat=[i for b in batches for i in b]
        draw_sha=fingerprint([[data.rows[i].key for i in b] for b in batches])
        # A single tiny index upload. No per-time-step or per-minibatch host readback.
        indices=torch.tensor(flat,device=self.device,dtype=torch.long)
        offset=0
        stats=[]
        steps=[]
        gpu=self.device=="cuda"
        timings=[]
        for batch in batches:
            if check: check()
            if gpu:
                first,last=(torch.cuda.Event(enable_timing=True) for _ in range(2))
                first.record()
            else:
                tick=time.perf_counter()
            self.opt.zero_grad(set_to_none=True)
            summary=None
            for lo in range(0,len(batch),micro):
                end=min(lo+micro,len(batch))
                sub=indices[offset+lo:offset+end]
                x=data.data.index_select(0,sub).float()
                lens=data.lengths.index_select(0,sub)
                fail=data.labels.index_select(0,sub)
                loss,telemetry=detector_loss(self.model,self.model(x),lens,fail,cfg,epoch,data.counts)
                factor=(end-lo)/len(batch)
                (loss*factor).backward()
                summary=telemetry*factor if summary is None else summary+telemetry*factor
            self.opt.step()
            if gpu:
                last.record()
                timings.append((first,last))
            else:
                timings.append(time.perf_counter()-tick)
            stats.append(summary)
            steps.append(dict(batch=len(batch),microbatches=(len(batch)+micro-1)//micro))
            offset+=len(batch)
        # Exactly one detached telemetry copy per epoch, including the CUDA sync.
        values=torch.stack(stats).cpu().numpy()
        if not np.isfinite(values).all(): raise FloatingPointError("nonfinite training statistics")
        for row,v,dt in zip(steps,values,timings):
            row.update(zip(("loss","data","intra","l2","mean_proxy_onset"),map(float,v)))
            row["seconds"]=dt[0].elapsed_time(dt[1])/1000 if gpu else dt
        self.done=epoch
        return dict(epoch=epoch,draw_sha256=draw_sha,steps=steps,seconds=time.perf_counter()-start,
                    draws=len(flat),valid_positions=sum(data.ns[i] for i in flat),
                    padded_positions=len(flat)*int(data.data.shape[1]),
                    intra_active=cfg.objective=="contrastive" and epoch>cfg.warmup)


@torch.inference_mode()
def infer(model,data,cfg,*,batch=64,check=None):
    """Only one host score copy per staged set. Throw away every pad position."""
    if model.cfg!=cfg: raise ValueError("wrong scoring configuration")
    model.eval()
    out=[]
    for part in data.data.split(batch):
        if check: check()
        out.append(score_logits(model(part.float()),cfg))
    values=torch.cat(out).cpu().numpy()
    if not np.isfinite(values).all(): raise FloatingPointError("nonfinite scores")
    return [row[:n].tolist() for row,n in zip(values,data.ns)]
