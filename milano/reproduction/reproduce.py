#!/usr/bin/env python3
"""One local entry point. No provider calls, account operations or network access.

python reproduce.py                          # complete new fit and measurement
python reproduce.py replay                   # verify saved experiment, NumPy only
python reproduce.py audit                    # source and comparator diagnostics
python reproduce.py checkpoint               # small inference check, 16 points per model
"""
from __future__ import annotations

import argparse
from contextlib import redirect_stdout, redirect_stderr
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
import traceback

for key in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS", "BLIS_NUM_THREADS"):
    os.environ[key] = "1"
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/"src"))

import numpy as np
from analysis import (SEEDS, compare_json, display, read_primary, require, sha,
                      summarize, write_json)


class Tee:
    def __init__(self, screen, logfile):
        self.screen, self.logfile = screen, logfile

    def write(self, message):
        self.screen.write(message)
        self.logfile.write(message)
        self.flush()
        return len(message)

    def flush(self):
        self.screen.flush()
        self.logfile.flush()

    def isatty(self):
        return False


def check_lock():
    checksum, name = (ROOT/"protocol.sha256").read_text().strip().split()
    require(name=="PROTOCOL.md" and sha((ROOT/"PROTOCOL.md").read_bytes())==checksum,
            "Study protocol digest mismatch")


def device_for(requested):
    import torch
    if requested=="auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    return requested


def train(destination, device, reuse):
    """Direct, uncached coupling. Runs every registered update, with no early selection."""
    from experiment import run_stage
    from milano import make_target, read_grid
    used = device_for(device)
    print("New reproduction in",destination,"on",used)
    data = (ROOT/"data/milano_grid_corrected.npy").read_bytes()
    target = make_target(read_grid(data))
    np.save(destination/"target.npy",target,allow_pickle=False)
    folder = destination/"results"
    folder.mkdir()
    for seed in SEEDS:
        blocks = None
        if reuse:
            from bank import read_blocks
            blocks = [blob for blob,_ in read_blocks(seed,target)]
        bundle = run_stage(data,str(seed),used,blocks=blocks)
        for key, contents in bundle.items():
            require(Path(key).name==key,"Only direct artifact names are accepted")
            with (folder/key).open("xb") as f:
                f.write(contents)
        del bundle
    results = summarize(folder,target)
    write_json(destination/"results.json",results)
    display(results)
    from diagnostics import save
    save(destination/"diagnostics", target=target, source_folder=folder)
    from excursions import assemble
    write_json(destination/"diagnostics/excursions.json",assemble(folder,target,results))


def replay(base):
    target_path = base/("data/target.npy" if base==ROOT else "target.npy")
    target = np.load(target_path,allow_pickle=False)
    answer = summarize(base/"results", target)
    from bank import audit
    audit(base/"results",target)
    display(answer)
    expected = json.loads((base/"results.json").read_text())
    compare_json(expected,answer)
    from excursions import assemble
    extra=json.loads((base/"diagnostics/excursions.json").read_text())
    compare_json(extra,assemble(base/"results",target,answer))
    print("PASS secondary equal-excursion comparisons on all saved angle draws")
    print("PASS all native scores, training logs, controls, model files and decision fields")


def checkpoint(base, device, full):
    from experiment import settings
    from learn import Fit
    from milano import latent
    pmf = np.load(base/("data/target.npy" if base==ROOT else "target.npy"),allow_pickle=False)
    used = device_for(device)
    print("Checkpoint check",settings(used))
    latent_points = latent()
    index = (np.arange(len(latent_points)) if full else
             np.linspace(0,len(latent_points)-1,16,dtype=int))
    for seed in SEEDS:
        learned = Fit(pmf,seed,used)
        learned.restore((base/f"results/weights-{seed}.npz").read_bytes(),resume=False)
        expected = read_primary(base/"results","cfm",seed)[index]
        pred = learned.predict(latent_points[index])
        diff = np.max(np.abs(pred-expected))
        print("Seed",seed,"points",len(index),"max coordinate error",float(diff))
        # Different accelerator and matrix tiling need not be bitwise identical.
        np.testing.assert_allclose(pred,expected,rtol=0,atol=1.e-4)
    print("PASS checkpoint inference against saved positions")


def main():
    p=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mode",nargs="?",choices=["train","replay","audit","checkpoint"],default="train")
    p.add_argument("--device",choices=["cpu","cuda","auto"],default="auto")
    p.add_argument("--run",type=Path,help="Fresh output directory for train, existing run for replay/checkpoint")
    p.add_argument("--all-points",action="store_true",help="Check every checkpoint prediction (expensive)")
    p.add_argument("--reuse-assignments",action="store_true",help="Use the supplied Linux matching bank during a new fit")
    args=p.parse_args()
    if args.reuse_assignments and args.mode!="train":
        p.error("--reuse-assignments applies to new fits only")
    check_lock()
    base=args.run.resolve() if args.run else ROOT
    if args.mode=="train":
        if args.run is None:
            stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            base=ROOT/"reruns"/stamp
        base.mkdir(parents=True,exist_ok=False)
        with (base/"run.log").open("x") as logfile:
            with redirect_stdout(Tee(sys.stdout,logfile)), redirect_stderr(Tee(sys.stderr,logfile)):
                try:
                    train(base,args.device,args.reuse_assignments)
                except BaseException:
                    traceback.print_exc()
                    raise
    elif args.mode=="replay":
        replay(base)
    elif args.mode=="audit":
        if args.run:
            p.error("audit checks the shipped data and diagnostics")
        from diagnostics import audit
        audit()
    else:
        checkpoint(base,args.device,args.all_points)


if __name__=="__main__":
    main()
