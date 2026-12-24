"""Intentionally inefficient paper equations. No imports from the implementation."""
import torch


def slow_scores(model,seq,cfg):
    history=[]
    for end in range(1,seq.shape[0]+1):
        if cfg.method=="safe_mlp":
            hidden=torch.relu(model.backbone(seq[end-1]))
            step=model.head(hidden)[0].sigmoid()
            history.append(step)
        else:
            begin=0 if cfg.context is None else max(0,end-cfg.context)
            # Run the unmodified framework LSTM on precisely this prefix.
            y,_=model.backbone(seq[begin:end].unsqueeze(0))
            history.append(model.head(y[0,-1])[0].sigmoid())
    values=torch.stack(history)
    return values.cumsum(0) if cfg.method=="safe_mlp" else values


def slow_loss(model,x,lens,fail,cfg,epoch,counts):
    values=[slow_scores(model,row[:n],cfg) for row,n in zip(x,lens)]
    if cfg.objective=="contrastive":
        f=[s for s,y in zip(values,fail) if y]
        p=[s for s,y in zip(values,fail) if not y]
        outer=[torch.relu(1 - a.max(dim=0).values + b.max(dim=0).values) for a in f for b in p]
        loss=sum(outer)/len(outer)
        if epoch>50:
            inner=[]
            for v in f:
                j=max(range(1,len(v)),key=lambda k:float(v[k].detach()-v[k-1].detach()))
                inner.append(torch.relu(.2-v[j:].mean()+v[:j].mean()))
            loss=loss+.1*sum(inner)/len(inner)
        return loss
    terms=[]
    for v,y in zip(values,fail):
        if cfg.method=="safe_mlp":
            steps=[k-s if y else s for k,s in enumerate(v,1)]
        elif y:
            steps=[-p.log() for p in v]
        else:
            steps=[-(1-p).log() for p in v]
        weight=1 if cfg.method=="hide_seek" else sum(counts)/(counts[int(y)]+1)
        terms.append(weight*sum(steps)/len(steps))
    reg=sum(p.square().sum() for p in model.parameters() if p.ndim>1)
    return sum(terms)/len(terms)+cfg.l2*reg


def oracle_step(model,cfg):
    if cfg.method=="hide_seek":
        return torch.optim.AdamW(model.parameters(),lr=.0005,weight_decay=.1,foreach=False)
    return torch.optim.Adam(model.parameters(),lr=.0001,foreach=False)
