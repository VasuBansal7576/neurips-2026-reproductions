"""One additional excursion in an offline, fixed-field comparison.

Only the final excursion of the learned arm is recomputed live. Reuse the
stored prefix, as disclosed in the UI and card. Both analytical prefixes
and all scores are evaluated locally. No provider or arbitrary path inputs.
"""
import hashlib
import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path

for k in ("VECLIB_MAXIMUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS"):
    os.environ[k]="1"

import numpy as np
from score import score

ROOT=Path(__file__).resolve().parent
ASSETS=ROOT/"assets"
TRAIN=(21,42,63)
ANGLE=tuple(range(1001,1017))
PMF_SHA="7c27abfec997102ff48514f618d5fa0e289deb1ac6880d17cc6a2e1c9faef7dc"
METHODS=("learned","warp","unmasked")


def parse(text):
    if not isinstance(text,str) or len(text)>32 or re.fullmatch(r"[\d\s]+",text,flags=re.ASCII) is None:
        raise ValueError("Enter three integers, for example 21 1001 16")
    parts=text.split()
    if len(parts)!=3:
        raise ValueError("Use the training seed, the angle seed and the number of excursions")
    s,a,k=map(int,parts)
    if s not in TRAIN or a not in ANGLE or k not in range(2,65):
        raise ValueError("Pick 21, 42 or 63, then 1001 through 1016, then 2 through 64")
    return s,a,k


def case_id(text):
    return " ".join(str(v) for v in parse(text))


@lru_cache(maxsize=1)
def checked():
    hashes=json.loads((ROOT/"digests.json").read_text())["assets"]
    known={"target.npy","matched.npz","no_mask.npz","warp-fresh.npz"}
    known.update(f"weights-{s}.npz" for s in TRAIN)
    known.update(f"cfm-{s}-fresh.npz" for s in TRAIN)
    if set(hashes)!=known: raise ValueError("Incomplete asset list")
    for name in sorted(known):
        if hashlib.sha256((ASSETS/name).read_bytes()).hexdigest()!=hashes[name]:
            raise ValueError("Changed study asset")
    target=np.load(ASSETS/"target.npy",allow_pickle=False)
    if hashlib.sha256(target.astype("<f8").tobytes()).hexdigest()!=PMF_SHA:
        raise ValueError("Wrong scoring target")
    target.setflags(write=False)
    return target


def inverse(cdf, nodes, u):
    upper=np.clip(np.searchsorted(cdf,u,side="right"),1,len(cdf)-1)
    prev=upper-1
    w=cdf[upper]-cdf[prev]
    flat=np.abs(w)<1e-10
    t=np.divide(u-cdf[prev],w,out=np.ones_like(u),where=~flat)
    return np.where(flat,nodes[upper],nodes[prev]+t*(nodes[upper]-nodes[prev]))


@lru_cache(maxsize=2)
def lookup(mask):
    with np.load(ASSETS/("matched.npz" if mask else "no_mask.npz"),allow_pickle=False) as t:
        if (str(t["pmf_sha256"])==PMF_SHA)!=mask: raise ValueError("Switched planning field")
        return tuple(t[k] for k in ("starts","phase","prob","clocks"))


def analytical(a,k,mask=True):
    """Time-warp's released two inverse CDFs, measured at every other native point."""
    starts,phase,prob,clocks=lookup(mask)
    draw=np.random.default_rng(a).random(k)
    angles=inverse(prob,starts,draw)
    nearest=np.floor((angles-starts[0])/np.ptp(starts)*(len(starts)-1)).astype(int).clip(0,len(starts)-1)
    u=np.arange(0,200,2)/200
    q=np.r_[u,1-u]
    s=np.stack([inverse(clocks[j],phase,q) for j in nearest])
    theta=(angles[:,None]+(np.pi/5)*s)%(2*np.pi)
    return np.stack([s*s*np.cos(theta),s*s*np.sin(theta)],axis=-1).reshape(-1,2)


@lru_cache(maxsize=3)
def weights(s):
    layers=[]
    with np.load(ASSETS/f"weights-{s}.npz",allow_pickle=False) as w:
        if json.loads(str(w["metadata"]))!={"batch":2048,"seed":s,"steps":3000,"training":False}:
            raise ValueError("Invalid model checkpoint")
        for j in range(0,25,2):
            matrix=w[f"w_{j}.weight"].T.copy()
            bias=w[f"w_{j}.bias"].copy()
            layers.append((matrix,bias))
    return layers


def latent_outwards(a,k):
    # The first generated direction is discarded. Cycle k is one-indexed.
    theta=np.random.default_rng(a).uniform(0,2*np.pi,128)[k]
    phase=np.linspace(0.,1.,101)[:-1]+.005
    r=np.sqrt(.05**2+(1-.05**2)*phase)
    return (r[:,None]*np.array([np.cos(theta),np.sin(theta)])).astype(np.float32)


def rk4(s,a,k):
    """Recompute the 100 unique samples of excursion k. Return the mirrored half too."""
    layers=weights(s)
    def vector(t,y):
        v=np.empty((len(y),3),dtype=np.float32)
        v[:,0]=t
        v[:,1:]=y
        for j,(w,b) in enumerate(layers):
            v=v@w+b
            if j<len(layers)-1:
                v=v/(1+np.exp(-v))
        return v
    y=latent_outwards(a,k)
    h=1./30.
    for j in range(30):
        t=j*h
        k1=vector(t,y)
        k2=vector(t+h/2,y+(h/2)*k1)
        k3=vector(t+h/2,y+(h/2)*k2)
        k4=vector(t+h,y+h*k3)
        y=y+(h/6)*(k1+2*k2+2*k3+k4)
    result=np.concatenate([y,y[::-1]],axis=0).astype(np.float64)
    if not np.isfinite(result).all(): raise ValueError("Nonfinite fitted excursion")
    return result


@lru_cache(maxsize=4)
def saved(label):
    if label not in ("warp",*(f"cfm-{s}" for s in TRAIN)): raise ValueError("Unknown arm")
    with np.load(ASSETS/f"{label}-fresh.npz",allow_pickle=False) as z:
        if not np.array_equal(z["seeds"],ANGLE): raise ValueError("Angle IDs differ")
        points=z["pos"]
    points.setflags(write=False)
    return points


@lru_cache(maxsize=12)
def run(which,key):
    s,a,k=parse(key)
    target=checked()
    drift=None
    if which=="learned":
        control=saved(f"cfm-{s}")[a-1001,:200*k]
        last=rk4(s,a,k)
        drift=float(np.max(np.abs(last-control[-200:])))
        if drift>1.e-4: raise ValueError("Model output disagrees with saved control")
        xy=np.concatenate([control[:-200],last],axis=0)
    elif which in ("warp","unmasked"):
        xy=analytical(a,k,which=="warp")
        if which=="warp":
            drift=float(np.max(np.abs(xy-saved("warp")[a-1001,:200*k])))
            if drift>1.e-9: raise ValueError("Time-warp differs from saved control")
    else: raise ValueError("Unrecognized method")
    xy.setflags(write=False)
    result=dict(case=key,method=which,before=score(xy[:-200],target),after=score(xy,target),
                max_live_drift=drift,target=PMF_SHA)
    return result,xy


def branch(which,text):
    record,_=run(which,case_id(text))
    return json.dumps(record,sort_keys=True,separators=(",",":"),allow_nan=False)


def join(learned,warp,unmasked):
    packets=[learned,warp,unmasked]
    if any(not isinstance(x,str) or len(x)>1800 for x in packets):
        raise ValueError("Unexpected branch payload")
    key=case_id(json.loads(learned)["case"])
    for name,received in zip(METHODS,packets,strict=True):
        if received!=branch(name,key):
            raise ValueError("Branches must use the same registered case and measured outputs")
    return key


def label(delta):
    return "OT-CFM" if delta>1.e-12 else ("time-warp" if delta< -1.e-12 else "tie")


def report(key):
    s,a,k=parse(key)
    left,right,alternate=[run(m,key)[0] for m in METHODS]
    lines=[f"Additional test    fit {s}    angles {a}    {k*200:,} points per arm",
           "Equal horizon. Both planners receive the same masked field.",""]
    winners=[]
    for tag,count in (("before",k-1),("after",k)):
        l,r=left[tag],right[tag]
        d=l["rho"]-r["rho"]
        v=r["inside_pct"]-l["inside_pct"]
        winners.append((label(d),label(v)))
        lines.append(f"After {count} excursions")
        for name,item in (("OT-CFM +NFZ",l),("Time-warp",r)):
            lines.append(f"{name}    ρ {item['rho']:.4f}    inside {item['inside']}/{item['n']} ({item['inside_pct']:.4f}%)")
        lines.append(f"Learned advantage    Δρ {d:+.4f}    reduction {v:+.4f} pp")
        lines.append("")
    lines.append("Coverage lead    "+" → ".join(z[0] for z in winners))
    lines.append("Fewer hits    "+" → ".join(z[1] for z in winners))
    z=alternate["after"]
    lines.extend(("", "Diagnostic only. Hide the disc from time-warp while keeping the score fixed.",
                  f"ρ {z['rho']:.4f}    inside {z['inside']}/{z['n']} ({z['inside_pct']:.4f}%)",
                  "", "Recomputed last learned excursion. Earlier learned points are archived.",
                  f"Maximum coordinate drift from saved control    {left['max_live_drift']:.2g}",
                  "This draw cannot establish the three-seed Table 1 claim."))
    return "\n".join(lines)
