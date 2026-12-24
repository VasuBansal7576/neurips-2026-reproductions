"""Prepare this independent study extension from the companion reproduction.

Use the reproduction's scientific Python environment once. The running graph
only needs NumPy, Pillow and Gradio. No fitting or remote access.
"""
import argparse
import json
import shutil
import hashlib
from pathlib import Path
import sys
import numpy as np

ROOT=Path(__file__).resolve().parent
BUNDLE=ROOT/"assets"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def prepare(source, analytical=False):
    sys.path.insert(0,str(source/"src"))
    from warp import TimeWarp
    pmf=np.load(source/"data/target.npy",allow_pickle=False)
    unmasked=np.load(source/"data/unmasked.npy",allow_pickle=False)
    shutil.copyfile(source/"data/target.npy",BUNDLE/"target.npy")
    for key,grid in (("matched",pmf),("no_mask",unmasked)):
        tw=TimeWarp(grid)
        np.savez_compressed(BUNDLE/f"{key}.npz",starts=tw.starts,phase=tw.phase,prob=tw.prob,clocks=tw.clocks,
                            pmf_sha256=hashlib.sha256(np.asarray(grid,"<f8").tobytes()).hexdigest())
    if analytical:
        print("Two analytical lookup tables ready. No fitting or model results.")
        return
    report=json.loads((source/"results.json").read_text())
    files=["target.npy","matched.npz","no_mask.npz"]
    for s in report["seeds"]:
        receipt=json.loads((source/"results"/f"run-{s}.json").read_text())
        names=[f"weights-{s}.npz",f"cfm-{s}-fresh.npz"]
        if s==21: names.append("warp-fresh.npz")
        for fname in names:
            src=source/"results"/fname
            if sha(src)!=receipt["artifact_sha256"][fname]:
                raise ValueError("Corrupt input")
            if fname.startswith("weights-"):
                shutil.copyfile(src,BUNDLE/fname)
            else:
                with np.load(src,allow_pickle=False) as z:
                    samples=z["pos"][:,::2] if fname.startswith("warp-") else z["pos"][:,:12800]
                    if samples.shape!=(16,12800,2) or not np.array_equal(z["seeds"],np.arange(1001,1017)):
                        raise ValueError("Unexpected fresh coordinates")
                    np.savez_compressed(BUNDLE/fname,pos=samples,seeds=z["seeds"])
            files.append(fname)
    obj={"source_results_sha256":sha(source/"results.json"),"assets":{f:sha(BUNDLE/f) for f in files}}
    (ROOT/"digests.json").write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n")
    print("Prepared",len(files),"assets. Three fitted maps, two fixed planners, one scoring field.")


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("source",type=Path)
    p.add_argument("--analytical-only",action="store_true",help="Build only time-warp lookup tables")
    a=p.parse_args()
    prepare(a.source.resolve(),a.analytical_only)
