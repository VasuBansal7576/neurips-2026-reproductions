"""One deterministic study stage, used for both the local rerun and Modal.

A pilot is the first 32 steps of the 3,000-step schedule, preserving the
Adam, cosine and RNG states. No pilot score is used to select a recipe.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import platform
import time
from importlib import metadata

import numpy as np
import torch

from learn import Fit, npz, PILOT, EPOCHS, BATCH
from milano import SEEDS, FRESH, read_grid, make_target, target_info, latent
from warp import TimeWarp


def encode(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


def trace(xy, method, seed):
    if method == 'cfm':
        s = np.linspace(0., 1., 101)[:-1] + .005
        cycle = np.r_[s, 1.+(1.-s[::-1])]
        t = (2*np.arange(1,128)[:,None]+cycle).ravel()
        t -= t[0]
        assert len(xy) == 25400
    else:
        t = .01*np.arange(25600)
    assert xy.shape == (len(t),2) and np.isfinite(xy).all()
    return npz(pos=xy.astype('float64'),times=t,method=method,seed=seed,
               domain=np.array([-1.,1.,-1.,1.]))


def settings(device):
    torch.set_num_threads(1)
    torch.set_float32_matmul_precision("highest")
    if device == 'cuda':
        if not torch.cuda.is_available() or torch.cuda.device_count()!=1:
            raise RuntimeError("Expected exactly one CUDA device")
        torch.backends.cuda.matmul.allow_tf32 = False
    torch.use_deterministic_algorithms(True)
    return dict(python=platform.python_version(), packages={k:metadata.version(k) for k in
                ('torch','numpy','scipy','POT')}, device=device,
                hardware=torch.cuda.get_device_name(0) if device=="cuda" else platform.machine(),
                cuda=torch.version.cuda, deterministic=True, precision="float32, TF32 off",
                torch_threads=torch.get_num_threads())


def run_stage(grid_bytes, stage, device, resume=None, deadline=None, blocks=None):
    wall = time.monotonic()
    pilot = stage == "pilot"
    seed = 21 if pilot else int(stage)
    if seed not in SEEDS or (resume is not None and (pilot or seed!=21)):
        raise ValueError("Invalid stage or resume")
    limit = PILOT if pilot else EPOCHS

    def budget_check():
        if deadline and time.time() > deadline - 15:
            raise TimeoutError("Measured wall time exceeded, halt before provider cutoff")

    budget_check()
    hardware = settings(device)
    grid = read_grid(grid_bytes)
    target = make_target(grid)
    report = dict(stage=stage,seed=seed,target=target_info(grid,target),environment=hardware,
                  epochs=EPOCHS, batch=BATCH, latent_seed=42, prepared_steps=limit)
    print("SETUP",json.dumps(report,sort_keys=True),flush=True)
    outputs={}
    if pilot or (seed==21 and resume is None):
        t0=time.monotonic()
        base=TimeWarp(target)
        for s in SEEDS:
            outputs[f"warp-{s}.npz"]=trace(base.sample(s),"warp",s)
        outputs["warp-fresh.npz"]=npz(seeds=np.array(FRESH),
                                         pos=np.stack([base.sample(s) for s in FRESH]))
        report["baseline_seconds_including_controls"]=time.monotonic()-t0
        print("BASELINE",len(SEEDS),"primary and",len(FRESH),"separate control trajectories",flush=True)
    fit=Fit(target,seed,device)
    if resume is not None:
        fit.restore(resume,resume=True)
        if fit.steps!=PILOT:
            raise ValueError("Wrong continuation point")
        report["resumed_sha256"]=hashlib.sha256(resume).hexdigest()
    report.update(parameters=sum(p.numel() for p in fit.net.parameters()),first_step=fit.steps+1)
    matching=None
    if blocks is not None:
        from coupling_cache import CheckedPairs
        matching=CheckedPairs(target,seed,fit.steps,limit,blocks,recheck=True)
        report["assignment_block_sha256"]=[hashlib.sha256(b).hexdigest() for b in blocks]
    rows=[]
    t0=time.monotonic()
    while fit.steps < limit:
        budget_check()
        row=fit.update() if matching is None else fit.update(matching)
        if matching is not None:
            row["cpu_cached_assignment_s"]=row.pop("assignment_s")
            row["gpu_draw_and_verify_s"]=row.pop("sampling_ot_s")
        row["seed"]=seed
        rows.append(row)
        if pilot or fit.steps%50==0 or len(rows)==1:
            print("STEP",json.dumps(row,sort_keys=True,allow_nan=False),flush=True)
    report["training_s"]=time.monotonic()-t0
    if matching is not None:
        report["cached_assignment_check"]=matching.finish()
    outputs[f"steps-{stage}.jsonl"]=("".join(json.dumps(r,sort_keys=True,allow_nan=False)+"\n"
                                              for r in rows)).encode()
    budget_check()
    t0=time.monotonic()
    xy=fit.predict(latent(42))
    report["inference_s"]=time.monotonic()-t0
    if pilot:
        outputs["resume.npz"]=fit.checkpoint(training=True)
        report["inference_timing_only"]=True
        # Validate GPU restoration without any new training step or score.
        trial=Fit(target,seed,device)
        trial.restore(outputs["resume.npz"],resume=True)
        if trial.steps!=PILOT or not np.array_equal(xy,trial.predict(latent(42))):
            raise AssertionError("Resume prediction mismatch")
        report["checkpoint_roundtrip"]=True
    else:
        outputs[f"cfm-{seed}.npz"]=trace(xy,'cfm',seed)
        outputs[f"weights-{seed}.npz"]=fit.checkpoint()
        t0=time.monotonic()
        controls=[]
        for s in FRESH:
            budget_check()
            controls.append(fit.predict(latent(s)))
        outputs[f"cfm-{seed}-fresh.npz"]=npz(seeds=np.array(FRESH),pos=np.stack(controls))
        report["angle_controls_s"]=time.monotonic()-t0
    report.update(worker_seconds=time.monotonic()-wall,
                  gpu_peak_allocated=int(torch.cuda.max_memory_allocated()) if device=='cuda' else 0)
    report["artifact_sha256"]={k:hashlib.sha256(v).hexdigest() for k,v in outputs.items()}
    outputs[f"run-{stage}.json"]=encode(report)
    print("DONE",json.dumps(report,sort_keys=True),flush=True)
    return outputs
