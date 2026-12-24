"""Independent Hide-and-Seek and SAFE detector runner, with offline scalar grading."""
from __future__ import annotations
import argparse
import datetime as dt
import json
import os
from pathlib import Path
import sys
import time
import uuid

from .budget import Budget
from .persist import digest,encode,read_json
from .report import REPLAYS
from .spec import ARMS,METHODS,lock,methods


def parser():
    p=argparse.ArgumentParser(description=__doc__)
    subs=p.add_subparsers(dest="command",required=True)
    q=subs.add_parser("fixture",help="write small synthetic data for software controls")
    q.add_argument("--data",type=Path,required=True)
    q.add_argument("--safe-alt",type=Path)
    for cmd in ("grade","audit"):
        q=subs.add_parser(cmd,help="local, standard-library-only "+cmd)
        q.add_argument("--out",type=Path,required=True)
        q.add_argument("--arm",choices=ARMS,default="primary")
        q.add_argument("--replay",choices=REPLAYS,default="main")
    for cmd,helptext in (("dry","verify cache and runtime without touching labels"),
                         ("smoke","timed epochs and disjoint mock roles, all within TRAIN"),
                         ("fit","fit only, no calibration or evaluation data"),
                         ("predict","score from complete local checkpoint"),
                         ("run","fit selected partition(s), then score")):
        q=subs.add_parser(cmd,help=helptext,formatter_class=argparse.ArgumentDefaultsHelpFormatter)
        q.add_argument("--data",type=Path,required=True)
        q.add_argument("--out",type=Path,required=True)
        q.add_argument("--device",choices=("cpu","cuda"),default="cpu")
        q.add_argument("--fixture",action="store_true",help="8-D synthetic controls only, shortened fits")
        q.add_argument("--arm",choices=ARMS,default="primary")
        q.add_argument("--method",choices=("all",*METHODS),default="all")
        q.add_argument("--partition",choices=("0","1","2","all"),default="0" if cmd in ("dry","smoke") else "all")
        q.add_argument("--safe-alt",type=Path,help="aligned last-labelled NPY only for safe-last")
        q.add_argument("--safe-alt-sha256")
        q.add_argument("--checkpoint-every",type=int,default=50)
        q.add_argument("--log-every",type=int,default=25)
        q.add_argument("--micro-batch",type=int,default=64,help="smaller caps only for SAFE")
        q.add_argument("--resume",action="store_true")
        q.add_argument("--until-epoch",type=int,help="pause fit at a checkpoint, fit stage only")
        q.add_argument("--smoke-epochs",type=int,default=4,help="3 through 12")
        q.add_argument("--wall-seconds",type=float,required=True)
        guard=q.add_mutually_exclusive_group(required=True)
        guard.add_argument("--budget",type=Path,help="prepaid operator guard JSON, independent of provider timeout")
        guard.add_argument("--unbilled",action="store_true",help="only for confirmed unmetered execution")
    return p


def validate(args):
    if args.method!="all" and args.method not in methods(args.arm): raise ValueError("inactive fit in this arm")
    if args.arm=="safe-last":
        if args.safe_alt is None or args.safe_alt_sha256 is None:
            raise ValueError("last-labelled aligned NPY and SHA256 required")
    elif args.safe_alt is not None or args.safe_alt_sha256 is not None:
        raise ValueError("cannot alter the feature stream in this arm")
    if args.until_epoch is not None and (args.command!="fit" or args.until_epoch<1):
        raise ValueError("only a fit can stop at a positive epoch")
    if not 3<=args.smoke_epochs<=12: raise ValueError("choose 3 through 12 timing epochs")
    if min(args.log_every,args.checkpoint_every)<1: raise ValueError("positive intervals required")
    active=methods(args.arm) if args.method=="all" else (args.method,)
    if not 1<=args.micro_batch<=64 or ("hide_seek" in active and args.micro_batch!=64):
        raise ValueError("do not split balanced batches")


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="milliseconds")


def bound_threads():
    for k in ("OMP_NUM_THREADS","MKL_NUM_THREADS","OPENBLAS_NUM_THREADS","NUMEXPR_NUM_THREADS",
              "VECLIB_MAXIMUM_THREADS","BLIS_NUM_THREADS"):
        os.environ[k]="1"
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG",":4096:8")


def fixture(args):
    import numpy as np
    from .fixture import fixture as synth
    data=synth()
    args.data.parent.mkdir(parents=True,exist_ok=True)
    with args.data.open("xb") as f: np.savez(f,**data)
    result=dict(status="synthetic",data_sha256=digest(args.data))
    if args.safe_alt is not None:
        args.safe_alt.parent.mkdir(parents=True,exist_ok=True)
        with args.safe_alt.open("xb") as f: np.save(f,-data["safe"])
        result["alt_sha256"]=digest(args.safe_alt)
    print(encode(result).decode(),flush=True)


def compute(args):
    import fcntl
    limits=read_json(args.budget) if args.budget else None
    budget=Budget(args.wall_seconds,limits)
    logs=args.out/"_logs"
    logs.mkdir(parents=True,exist_ok=True)
    run_id=uuid.uuid4().hex[:12]
    log_path=logs/f"{args.command}-{args.arm}-{args.partition}-{run_id}.jsonl"
    with (logs/".runner.lock").open("a") as marker,log_path.open("xb") as stream:
        fcntl.flock(marker.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
        def emit(event,stdout=True,**fields):
            row=encode(dict(event=event,utc=now(),run_id=run_id,elapsed_seconds=budget.elapsed(),
                            remaining_seconds=budget.remaining(),**fields))
            stream.write(row+b"\n")
            stream.flush()
            if stdout: print(row.decode(),flush=True)

        emit("start",command=args.command,arm=args.arm,method=args.method,partition=args.partition,
             fixture=args.fixture,resume=args.resume,unbilled=args.unbilled,bound=budget.bound,
             wall_seconds=args.wall_seconds,checkpoint_every=args.checkpoint_every,
             budget_sha256=digest(args.budget) if args.budget else None,micro=args.micro_batch,
             smoke_epochs=args.smoke_epochs,until_epoch=args.until_epoch,device=args.device)
        try:
            from .runner import Runner
            emit("framework_imported")
            budget.check()
            Runner(args,budget,emit).execute()
            budget.check()
        except BaseException as exc:
            detail=str(exc)
            for path in (args.data,args.out,args.safe_alt,args.budget,Path.home()):
                if path is not None: detail=detail.replace(str(path),"<local>")
            emit("failed",kind=type(exc).__name__,detail=detail[:480])
            raise
        emit("complete",command=args.command)


def main(argv=None):
    args=parser().parse_args(argv)
    lock()
    if args.command in ("grade","audit"):
        from .grading import process
        print(encode(process(args.out,args.arm,args.replay,audit_only=args.command=="audit")).decode(),flush=True)
        return
    bound_threads()
    if args.command=="fixture": return fixture(args)
    validate(args)
    compute(args)


if __name__=="__main__":
    main()
