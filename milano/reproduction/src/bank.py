"""Validate the data-only assignment cache against its original GPU receipts."""
from __future__ import annotations

import io
import json
from pathlib import Path

import numpy as np
from analysis import SEEDS, ROOT, digest, require, sha, write_json

WIDTH=250


def check_blob(blob,seed,start,target,rows=None):
    with np.load(io.BytesIO(blob),allow_pickle=False) as z:
        meta=json.loads(str(z['meta']))
        expected=dict(target=target,batch=2048,seed=seed,start=start,stop=start+WIDTH)
        require(meta==expected,"Wrong seed, input or update interval")
        a=z['order']
        require(a.dtype==np.uint16 and a.shape==(WIDTH,2048),"Assignment array shape")
        require(np.all(np.sort(a,axis=1)==np.arange(2048,dtype=np.uint16)[None,:]),
                "Assignment repeat or omission")
        r=json.loads(str(z["records"]))
    require(len(r)==WIDTH,"Truncated CPU record")
    for j,v in enumerate(r,start):
        require(v['step']==j+1 and v['seed']==seed and len(v['inputs_order_sha256'])==64,
                "Invalid step label")
        require(v['sinkhorn_iters']>0 and np.isfinite(v['sinkhorn_stop_error']) and
                0<=v['assignment_s']<=v['cpu_prepare_s'],"Invalid timing or convergence stats")
        if rows is not None:
            row=rows[j]
            require(all(v[k]==row[k] for k in ["seed","step","sinkhorn_iters","sinkhorn_stop_error"])
                    and v["assignment_s"]==row["cpu_cached_assignment_s"],"CPU and fit records differ")
    return r


def read_blocks(seed,target, *, receipts=None, directory=None):
    require(seed in SEEDS,"Wrong seed")
    folder=directory or ROOT/"assignments"
    receipt_dir=receipts or ROOT/"results"
    info=json.loads((receipt_dir/f"run-{seed}.json").read_text())
    pmf=digest(target)
    require(pmf==info["target"]["pmf_sha256_float64_le"],
            "Assignment cache requires matching float64 target digest. Rerun direct training on this platform.")
    log=(receipt_dir/f"steps-{seed}.jsonl").read_bytes()
    require(sha(log)==info["artifact_sha256"][f"steps-{seed}.jsonl"],"GPU log digest")
    rows=[json.loads(s) for s in log.splitlines()]
    require(len(rows)==3000,"Missing GPU updates")
    recorded=info.get("assignment_block_sha256",[])
    require(len(recorded)==3000//WIDTH,"Missing reported assignment digests")
    for i,start in enumerate(range(0,3000,WIDTH)):
        name=f"block-{seed}-{start:04d}.npz"
        b=(folder/name).read_bytes()
        require(sha(b)==recorded[i],"Assignment data changed at "+name)
        yield b,check_blob(b,seed,start,pmf,rows)


def audit(folder,pmf):
    for seed in SEEDS:
        info=json.loads((folder/f"run-{seed}.json").read_text())
        if "assignment_block_sha256" not in info: continue
        records=[]
        for _,r in read_blocks(seed,pmf,receipts=folder): records.extend(r)
        total=sum(v["cpu_prepare_s"] for v in records)
        require(abs(total-info["cached_assignment_check"]["cpu_sampling_ot_s"])<1.e-6,
                "Pairing duration mismatch")
        print(f"PASS seed {seed}, {len(records)} permutations, {total:.3f} s matching, "
              f"maximum Sinkhorn error {max(r['sinkhorn_stop_error'] for r in records):.3g}")
