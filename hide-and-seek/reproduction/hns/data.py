"""Verified, read-only, bounded-memory access to numeric cached embeddings.

Opening this module never downloads or extracts a file. The opaque digest is
computed before interpreting any member. Header checks and key validation are
label-blind. Only stage() may access a label or action vector.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from math import prod
from pathlib import Path
import struct
import zipfile

import numpy as np
import torch

from .spec import lock, partition, pilot_roles

MAX_ACTIONS=1024
REQUIRED={"key","offsets","success","safe","hns"}


def sha_file(path,check=None):
    h=sha256()
    with Path(path).open("rb") as f:
        while block:=f.read(8<<20):
            h.update(block)
            if check: check()
    return h.hexdigest()


def mapped(path):
    """Map stored NPY members directly, honoring ZIP64 local extra fields."""
    cols={}
    with zipfile.ZipFile(path) as z, path.open("rb") as f:
        names=z.namelist()
        allowed=REQUIRED|{"safe_offsets","hns_offsets"}
        if (len(set(names))!=len(names) or not {n+".npy" for n in REQUIRED}<=set(names)
                or not set(names)<={n+".npy" for n in allowed}):
            raise ValueError("unexpected, missing or duplicate members")
        for info in z.infolist():
            name=info.filename[:-4]
            if info.compress_type!=zipfile.ZIP_STORED or info.flag_bits&1:
                raise ValueError("need stored, unencrypted numeric NPY members")
            f.seek(info.header_offset)
            header=f.read(30)
            if len(header)!=30 or header[:4]!=b"PK\x03\x04":
                raise ValueError("bad local header")
            n,e=struct.unpack_from("<HH",header,26)
            if f.read(n)!=info.filename.encode("ascii"):
                raise ValueError("inconsistent member name")
            f.seek(e,1)
            start=f.tell()
            version=np.lib.format.read_magic(f)
            if version==(1,0): read=np.lib.format.read_array_header_1_0
            elif version==(2,0): read=np.lib.format.read_array_header_2_0
            else: raise ValueError("unsupported NPY version")
            shape,fortran,dtype=read(f,max_header_size=2048)
            if dtype.str not in ("<i8","|b1","<f2") or fortran or dtype.hasobject:
                raise ValueError("need C-contiguous numeric vectors and exact dtypes")
            if len(shape) not in (1,2) or min(shape)<1 or prod(shape)>500*MAX_ACTIONS*4096:
                raise ValueError("invalid numeric array size")
            if f.tell()-start+prod(shape)*dtype.itemsize!=info.file_size:
                raise ValueError("unexpected member size")
            cols[name]=np.memmap(path,dtype=dtype,mode="r",offset=f.tell(),shape=shape,order="C")
    return cols


class Source:
    def __init__(self,path,*,synthetic=False,alt=None,alt_sha=None,check=None):
        p=Path(path)
        expected=lock()["cohort"]
        if not synthetic and p.stat().st_size!=expected["bytes"]:
            raise ValueError("independent cohort byte count mismatch")
        self.digest=sha_file(p,check)
        if not synthetic and self.digest!=expected["sha256"]:
            raise ValueError("independent cohort SHA256 mismatch")
        self.synthetic=synthetic
        self.cols=c=mapped(p)
        if not synthetic and set(c)!=REQUIRED:
            raise ValueError("unexpected independent cohort members")
        for key,shape,dtype in (("key",(500,2),"<i8"),("success",(500,),"|b1"),("offsets",(501,),"<i8")):
            if c[key].shape!=shape or c[key].dtype.str!=dtype:
                raise ValueError(f"bad {key} header")
        self.idx={tuple(map(int,k)):i for i,k in enumerate(c["key"])}
        if set(self.idx)!={(t,e) for t in range(10) for e in range(50)}:
            raise ValueError("expected exactly 10 x 50 distinct identities")
        count=int(c["offsets"][-1])
        if not 500<=count<=500*MAX_ACTIONS or c["offsets"][0]!=0:
            raise ValueError("invalid raw offsets")
        self.dim=8 if synthetic else expected["raw_shape"][1]
        if not synthetic and count!=expected["raw_shape"][0]:
            raise ValueError("inconsistent raw action count")
        self.width={}
        for key in ("hns","safe"):
            field=key+"_offsets"
            self.width[key]=4 if field in c else 1
            off=c.get(field,c["offsets"])
            if off.shape!=(501,) or off.dtype.str!="<i8" or off[0]!=0:
                raise ValueError("invalid stream offsets")
            if c[key].shape!=(int(off[-1]),self.dim) or c[key].dtype.str!="<f2":
                raise ValueError(f"bad {key} matrix")
        self.alt_digest=None
        if (alt is None)!=(alt_sha is None):
            raise ValueError("supply both --safe-alt and --safe-alt-sha256")
        if alt is not None:
            if sha_file(alt,check)!=alt_sha:
                raise ValueError("last-labelled SHA256 mismatch")
            a=np.load(alt,allow_pickle=False,mmap_mode="r",max_header_size=2048)
            if (not isinstance(a,np.memmap) or a.shape!=(count,self.dim) or a.dtype.str!="<f2"
                    or not a.flags.c_contiguous or a.offset+a.nbytes!=Path(alt).stat().st_size):
                raise ValueError("last-labelled input must align exactly to raw rows")
            c["last"]=a
            self.width["last"]=1
            self.alt_digest=alt_sha


def pool_windows(raw,lengths,width):
    """Non-overlapping means over valid actions only. Inputs have padded width."""
    t=raw.shape[1]
    if t%width: raise ValueError("pad storage to a whole number of windows")
    keep=torch.arange(t,device=raw.device)[None,:]<lengths[:,None]
    valid=raw.float().masked_fill(~keep[:,:,None],0.)
    sums=valid.unflatten(1,(-1,width)).sum(2)
    denom=keep.unflatten(1,(-1,width)).sum(2).clamp_min(1)
    return sums/denom[:,:,None]


def authorize(rows,phase):
    if not rows or len({r.key for r in rows})!=len(rows):
        raise ValueError("empty or repeated stage identities")
    full=partition(rows[0].seed)
    if phase=="pilot": permitted=set(pilot_roles(full))
    elif phase=="train": permitted={r for r in full if r.role=="train"}
    elif phase=="evaluate": permitted={r for r in full if r.role!="train"}
    else: raise ValueError("unknown staging phase")
    if not set(rows)<=permitted:
        raise ValueError(f"out-of-scope identities for {phase}")


@dataclass
class Staged:
    rows: list
    steps: list[int]
    ns: list[int]
    failure: list[bool]
    data: torch.Tensor
    lengths: torch.Tensor
    labels: torch.Tensor

    @property
    def counts(self):
        n=sum(self.failure)
        return (len(self.rows)-n,n)


def stage(source,rows,cfg,device,*,phase,chunk=12,check=None):
    """Select only authorized rows. Right-pad on host, transfer and pool once per chunk."""
    authorize(rows,phase)
    if cfg.stream not in source.width:
        raise ValueError("missing feature stream")
    native=source.width[cfg.stream]
    if cfg.width not in (1,4) or cfg.width%native:
        raise ValueError("cannot reconstruct raw actions from a pooled stream")
    pool=cfg.width//native
    c=source.cols
    raw=c["offsets"]
    offsets=c.get(cfg.stream+"_offsets",raw)
    x=c[cfg.stream]
    steps,spans,fail,ns=[],[],[],[]
    for r in rows:
        i=source.idx[r.key]
        a,b=int(raw[i]),int(raw[i+1])
        lo,hi=int(offsets[i]),int(offsets[i+1])
        if (not 0<=a<b<=int(raw[-1]) or b-a>MAX_ACTIONS or not 0<=lo<hi<=x.shape[0]
                or (hi-lo)!=(b-a+native-1)//native):
            raise ValueError("inconsistent action and feature offsets")
        failure=not bool(c["success"][i])
        n=(b-a+cfg.width-1)//cfg.width
        if r.role=="train" and cfg.objective=="contrastive" and failure and n<2:
            raise ValueError("training failure has fewer than two windows")
        steps.append(b-a)
        spans.append((lo,hi))
        fail.append(failure)
        ns.append(n)
    dtype=torch.float32 if pool>1 else torch.float16
    horizon=max(ns)
    store=torch.empty((len(rows),horizon,source.dim),dtype=dtype,device=device)
    lengths=torch.tensor(ns,dtype=torch.long,device=device)
    labels=torch.tensor(fail,dtype=torch.bool,device=device)
    raw_lengths=torch.tensor(steps,dtype=torch.long,device=device) if pool>1 else None
    finite=[]
    for start in range(0,len(rows),chunk):
        if check: check()
        batch=spans[start:start+chunk]
        stop=start+len(batch)
        block=np.zeros((len(batch),horizon*pool,source.dim),dtype="<f2")
        for j,(lo,hi) in enumerate(batch):
            block[j,:hi-lo]=x[lo:hi]
        frame=torch.from_numpy(block).to(device)
        finite.append(torch.isfinite(frame).all())
        if pool>1: frame=pool_windows(frame,raw_lengths[start:stop],pool)
        store[start:stop].copy_(frame)
    if not bool(torch.stack(finite).all()):
        raise ValueError("nonfinite authorized feature")
    return Staged(list(rows),steps,ns,fail,store,lengths,labels)
