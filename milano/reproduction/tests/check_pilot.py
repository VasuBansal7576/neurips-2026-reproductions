"""Compare each original direct pilot with the exact split-run prefix.

These checks never score a pilot prediction. Numerical and timing fields
are distinct. Wall times and hardware utilization should vary across runs.
"""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def assert_same(expected,observed,keys):
    if len(expected)!=len(observed):
        raise ValueError("Different prefix sizes")
    for key in keys:
        diffs=[abs(r[key]-v[key]) for r,v in zip(expected,observed,strict=True)]
        print(key,len(diffs),"comparisons maximum abs difference",max(diffs))
        if any(diffs):
            raise ValueError(f"Numerical prefix differs for {key}")


def run(blocks,results,cpu_only=False):
    pilots=json.loads((ROOT/"provenance/pilot-observations.json").read_text())
    with np.load(blocks/"block-21-0000.npz",allow_pickle=False) as out:
        meta=json.loads(str(out["meta"]))
        rows=json.loads(str(out["records"]))[:32]
    if not cpu_only:
        fitlog=[json.loads(x) for x in (results/"steps-21.jsonl").read_text().splitlines()[:32]]
        info=json.loads((results/"run-21.json").read_text())
    for k,attempt in pilots.items():
        print("Pilot",k)
        before=attempt["summary"]
        original=attempt["steps"]
        if len(original)!=32 or not before["checkpoint_roundtrip"] or not before["inference_timing_only"]:
            raise ValueError("Missing pilot evidence")
        if before['target']['pmf_sha256_float64_le']!=meta['target']:raise ValueError("Different field")
        assert_same(original,rows,("step","seed","sinkhorn_iters","sinkhorn_stop_error"))
        if not cpu_only:
            if before["target"]!=info["target"] or info["first_step"]!=1: raise ValueError("Changed setup")
            assert_same(original,fitlog,("step","seed","cfm","penalty","loss","lr","grad_norm",
                                         "jitter_hits","sinkhorn_iters","sinkhorn_stop_error"))
            for name,value in before["artifact_sha256"].items():
                if not name.startswith("warp"):continue
                digest=hashlib.sha256((results/name).read_bytes()).hexdigest()
                print(name,"SHA-256",digest,"matches pilot",value==digest)
                if digest!=value: raise ValueError("Different analytical trajectory")
    print("PASS direct timing pilots agree with split", "matching prefix" if cpu_only else "optimizer prefix and all baseline files")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--blocks",type=Path,default=ROOT/"assignments")
    p.add_argument("--results",type=Path,default=ROOT/"results")
    p.add_argument("--matching-only",action="store_true")
    q=p.parse_args()
    run(q.blocks,q.results,q.matching_only)
