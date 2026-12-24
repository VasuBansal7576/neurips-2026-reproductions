"""Immutable training, calibration and scoring choices. No data-dependent options."""
from __future__ import annotations

import json
from dataclasses import dataclass, replace
from functools import lru_cache
from hashlib import sha256

from . import splits

LOCK="a584655910d632fac1b08ce7da6c46d6506e52c6c91ae6ee0e8494b8293bb20a"
PROTOCOL=splits.ROOT/"protocol"/"primary.json"
METHODS=("hide_seek","safe_mlp","safe_lstm")
ARMS=("primary","safe-last","shared4","swap","full-context","safe512","uniform")


def lock():
    content=PROTOCOL.read_bytes()
    if sha256(content).hexdigest()!=LOCK:
        raise ValueError("protocol digest mismatch")
    cfg=json.loads(content)
    if sha256(splits.SPLIT_PATH.read_bytes()).hexdigest()!=cfg["split_sha256"]:
        raise ValueError("split digest mismatch")
    return cfg


def methods(arm="primary"):
    if arm not in ARMS:
        raise ValueError("unknown arm")
    if arm in ("shared4","safe-last","safe512"):
        return METHODS[1:]
    if arm in ("uniform","full-context"):
        return METHODS[:1]
    return METHODS


@dataclass(frozen=True)
class Fit:
    method: str
    arm: str
    stream: str
    width: int
    context: int|None
    objective: str
    hidden: int
    batch: int
    epochs: int
    warmup: int
    optimizer: str
    lr: float
    weight_decay: float
    l2: float
    betas: tuple[float,float]
    eps: float
    margin_inter: float
    margin_intra: float
    lambda_intra: float

    @property
    def balanced(self):
        return self.method=="hide_seek"


@lru_cache(maxsize=None)
def spec(method,arm="primary"):
    if method not in methods(arm):
        raise ValueError(f"{method} is inherited, not a refit in {arm}")
    train=lock()["training"]
    d=train[method]
    cfg=Fit(method,arm,d["stream"],d["width"],d["context"],d["objective"],
            train["hidden"],train["batch"],d["epochs"],d.get("warmup",0),
            d["optimizer"],d["lr"],d["weight_decay"],d["l2"],
            tuple(train["betas"]),train["eps"],d.get("margin_inter",0),
            d.get("margin_intra",0),d.get("lambda_intra",0))
    if arm=="safe-last": return replace(cfg,stream="last")
    if arm=="shared4": return replace(cfg,stream="hns",width=4)
    if arm=="swap": return replace(cfg,stream="safe" if cfg.balanced else "hns")
    if arm=="full-context": return replace(cfg,context=None)
    if arm=="safe512": return replace(cfg,batch=512)
    if arm=="uniform": return replace(cfg,objective="bce_logits")
    return cfg


def partition(seed):
    if type(seed) is not int or seed not in (0,1,2):
        raise ValueError("partition must be 0, 1 or 2")
    return [r for r in splits.load() if r.seed==seed]


def pilot_roles(rows):
    """Separate short functional pilot. All four mock roles come only from TRAIN."""
    train=[r for r in rows if r.role=="train"]
    held=sorted({r.task for r in train})[:2]
    def role(r):
        if r.task in held: return "unseen"
        if r.rank<18: return "train"
        return "cal" if r.rank<23 else "seen"
    return [replace(r,role=role(r)) for r in train]


def schedule(rows,fail,cfg,epoch):
    """Return positional indices with explicit deterministic shuffled class cycles."""
    n=len(rows)
    if not n or len(fail)!=n or epoch<1 or epoch>cfg.epochs:
        raise ValueError("invalid epoch or labels")
    seed=rows[0].seed
    if any(r.role!="train" or r.seed!=seed for r in rows) or len({r.key for r in rows})!=n:
        raise ValueError("only distinct training identities from one partition")
    if not any(fail) or all(fail):
        raise ValueError("training requires both classes")

    def draw(pool,tag,count):
        seq=[]
        cycle=0
        while len(seq)<count:
            stamp=f"hns-independent-v1/epoch/{seed}/{epoch}/{tag}/{cycle}/"
            seq.extend(sorted(pool,key=lambda i:sha256(
                f"{stamp}{rows[i].task}/{rows[i].episode}".encode("ascii")).digest()))
            cycle+=1
        return seq[:count]

    if not cfg.balanced:
        order=draw(range(n),"all",n)
        return [order[i:i+cfg.batch] for i in range(0,n,cfg.batch)]
    if cfg.batch%2: raise ValueError("even batch required")
    half=cfg.batch//2
    need=((n+cfg.batch-1)//cfg.batch)*half
    f=draw([i for i in range(n) if fail[i]],"failure",need)
    s=draw([i for i in range(n) if not fail[i]],"success",need)
    return [f[i:i+half]+s[i:i+half] for i in range(0,need,half)]
