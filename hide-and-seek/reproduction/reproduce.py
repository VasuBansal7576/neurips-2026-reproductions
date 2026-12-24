"""Fit and grade one complete arm on an independently supplied local cache.

This command launches no provider and performs no download. For short allocations
run the separate hns commands and move grading to a private CPU environment.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import sys
import time

from hns.__main__ import main
from hns.budget import Budget
from hns.persist import digest, read_json
from hns.spec import ARMS


def run(args):
    start = time.monotonic()
    limits = read_json(args.budget) if args.budget else None
    guard = Budget(args.wall_seconds, limits)
    options = ["--out", str(args.out), "--arm", args.arm, "--device", args.device, "--partition", "all"]
    if args.fixture:
        if args.arm != "primary" or args.device != "cpu" or not args.unbilled or args.data:
            raise ValueError("fixture mode is an unbilled primary CPU control without external data")
        args.data = args.out / "synthetic-fixture.npz"
        if not args.resume or not args.data.exists():
            main(["fixture", "--data", str(args.data)])
        options.append("--fixture")
    elif not args.data:
        raise ValueError("provide the pinned source file with --data")
    if args.safe_alt or args.safe_alt_sha256:
        if not args.safe_alt or not args.safe_alt_sha256:
            raise ValueError("supply the alternate array and its digest together")
        options += ["--safe-alt", str(args.safe_alt), "--safe-alt-sha256", args.safe_alt_sha256]
    if args.arm in ("uniform", "shared4", "safe-last", "safe512", "full-context"):
        for seed in range(3):
            if not (args.out / "primary" / f"p{seed}" / "hide_seek" / "predict.json").is_file():
                raise ValueError("complete the paired primary HnS reference for all partitions first")
    options += ["--budget", str(args.budget)] if args.budget else ["--unbilled"]
    if args.resume:
        options.append("--resume")
    guard.check(args.grade_reserve)
    options += ["--wall-seconds", str(guard.remaining()-args.grade_reserve)]
    main(["run", "--data", str(args.data), *options])
    guard.check()
    main(["grade", "--out", str(args.out), "--arm", args.arm])
    guard.check()
    print(json.dumps(dict(completed=True, elapsed_s=time.monotonic()-start,
                          main_report=digest(args.out / "reports" / args.arm / "main" / "digests.json"))))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--data", type=Path)
    p.add_argument("--fixture", action="store_true")
    p.add_argument("--arm", choices=ARMS, default="primary")
    p.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    p.add_argument("--safe-alt", type=Path)
    p.add_argument("--safe-alt-sha256")
    p.add_argument("--wall-seconds", type=int, required=True)
    p.add_argument("--grade-reserve", type=int, default=30)
    p.add_argument("--resume", action="store_true")
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--budget", type=Path)
    group.add_argument("--unbilled", action="store_true")
    args = p.parse_args()
    if args.grade_reserve <= 0:
        p.error("grade reserve must be positive")
    run(args)
