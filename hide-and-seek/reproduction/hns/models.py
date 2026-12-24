"""Paper-to-code reconstruction. Inputs are right-padded, ordered trajectory prefixes.

All trainable operations are in FP32 in the runner. The functions are also valid
in double precision for the independent, deliberately slow differential tests.
"""
from __future__ import annotations

import torch
from torch import nn
import torch.nn.functional as F

from .spec import Fit


def sliding_hidden(cell: nn.LSTM, x, context: int):
    """Exact reset-and-replay LSTM for every causal suffix of length at most context.

    At depth k (0-based), slot j represents x[j:j+k+1] from zero state. Save
    slot 0 at each short depth. Save all slots at the last depth. The large
    input projection runs once, never on a context-fold expanded input.
    """
    if context<1 or x.size(1)<1:
        raise ValueError("nonempty causal prefixes required")
    projected=F.linear(x,cell.weight_ih_l0,cell.bias_ih_l0)
    fragments=[]
    depths=min(context,x.size(1))
    for k in range(depths):
        if k:
            recur=F.linear(h[:,:-1],cell.weight_hh_l0,cell.bias_hh_l0)
            z=projected[:,k:]+recur
        else:
            z=projected+cell.bias_hh_l0
        i,f,g,o=z.chunk(4,dim=-1)
        write=i.sigmoid()*g.tanh()
        c=write+f.sigmoid()*c[:,:-1] if k else write
        h=o.sigmoid()*c.tanh()
        fragments.append(h if k==depths-1 else h[:,:1])
    return torch.cat(fragments,dim=1)


class Detector(nn.Module):
    def __init__(self,features:int,cfg:Fit):
        super().__init__()
        self.cfg=cfg
        if cfg.method=="safe_mlp":
            self.backbone=nn.Linear(features,cfg.hidden)
        else:
            self.backbone=nn.LSTM(features,cfg.hidden,batch_first=True)
        self.head=nn.Linear(cfg.hidden,1)

    def forward(self,x):
        if self.cfg.method=="safe_mlp":
            hidden=F.relu(self.backbone(x))
        elif self.cfg.context is None:
            hidden,_=self.backbone(x)
        else:
            hidden=sliding_hidden(self.backbone,x,self.cfg.context)
        return self.head(hidden).squeeze(-1)


def optimizer(model,cfg):
    cls={"AdamW":torch.optim.AdamW,"Adam":torch.optim.Adam}[cfg.optimizer]
    return cls(model.parameters(),lr=cfg.lr,betas=cfg.betas,eps=cfg.eps,
               weight_decay=cfg.weight_decay,foreach=False,fused=False)


def score_logits(logits,cfg):
    probabilities=logits.sigmoid()
    if cfg.objective!="cumulative_l1":
        return probabilities
    # Floating CUDA cumsum is unsupported by some deterministic torch builds.
    # Multiplication by U_ij=1[i<=j] gives exactly the same prefix operator,
    # without a host sync or an atomic add (also for the backward pass).
    t=logits.shape[1]
    return probabilities @ logits.new_ones(t,t).triu()


def contrastive(scores,lengths,cfg,*,include_intra=True):
    """Equations 2 and 3. Balanced sampler places failures in the first half.

    Length and class preconditions are checked before device staging. Endpoint
    index in the return value is one-based, as in the paper.
    """
    half=scores.shape[0]//2
    if not half or half*2!=scores.shape[0]:
        raise ValueError("balanced failure/success pairs required")
    t=torch.arange(scores.shape[1],device=scores.device)
    valid=t[None,:]<lengths[:,None]
    peaks=scores.masked_fill(~valid,-torch.inf).max(dim=1).values
    inter=F.relu(cfg.margin_inter-peaks[:half,None]+peaks[None,half:]).mean()
    if not include_intra:
        return inter,inter.new_zeros(()),lengths.new_zeros(half)

    failed=scores[:half]
    increases=failed.detach().diff(dim=1)
    # j is the number of valid pre-onset positions. argmax breaks ties early.
    j=increases.masked_fill(~valid[:half,1:],-torch.inf).argmax(1)+1
    before=t[None,:]<j[:,None]
    after=valid[:half]&~before
    pre=(failed*before).sum(dim=1)/j
    post=(failed*after).sum(dim=1)/(lengths[:half]-j)
    intra=F.relu(cfg.margin_intra-post+pre).mean()
    return inter,intra,j+1


def detector_loss(model,logits,lengths,fail,cfg,epoch,counts):
    """Return scalar objective and detached telemetry, with no device reads.

    counts = (#success, #failure) from this training set, never this minibatch
    or another role. Decoupled weight decay stays in AdamW, not this loss.
    """
    z=logits.new_zeros(())
    intra=reg=onset=z
    if cfg.objective=="contrastive":
        base,intra,j=contrastive(logits.sigmoid(),lengths,cfg,include_intra=epoch>cfg.warmup)
        onset=j.to(logits.dtype).mean()
    else:
        t=torch.arange(1,logits.shape[1]+1,device=logits.device)
        valid=t[None,:]<=lengths[:,None]
        if cfg.objective=="cumulative_l1":
            s=score_logits(logits,cfg)
            loss=torch.where(fail[:,None],t[None,:]-s,s)
        elif cfg.objective=="bce_logits":
            targets=fail[:,None].expand_as(logits).to(logits.dtype)
            loss=F.binary_cross_entropy_with_logits(logits,targets,reduction="none")
        else:
            raise ValueError("unimplemented objective")
        per_rollout=(loss*valid).sum(1)/lengths
        if not cfg.balanced:
            weight=torch.where(fail,sum(counts)/(counts[1]+1),sum(counts)/(counts[0]+1))
            # Do not round the weights to single precision during FP64 controls.
            if logits.dtype!=torch.float32:
                w0,w1=(sum(counts)/(c+1) for c in counts)
                weight=fail.to(logits.dtype)*(w1-w0)+w0
            per_rollout=per_rollout*weight
        base=per_rollout.mean()
        if cfg.l2:
            reg=cfg.l2*sum(p.square().sum() for name,p in model.named_parameters() if "bias" not in name)
    total=base+cfg.lambda_intra*intra+reg
    stats=torch.stack((total.detach(),base.detach(),intra.detach(),reg.detach(),onset.detach()))
    return total,stats
