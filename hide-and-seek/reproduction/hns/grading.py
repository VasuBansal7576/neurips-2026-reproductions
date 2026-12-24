"""Portable replay. No torch, NumPy, cloud clients, raw vectors or checkpoints."""
from __future__ import annotations
import csv
from io import StringIO
from itertools import chain
from pathlib import Path

from .audit import audit_result
from .evidence import check_fit,check_prediction,version
from .metrics import rounded
from .persist import digest,put,save_json,write_records
from .report import layout,panels,summarize
from .spec import LOCK,lock,partition

RETURN=("fit.json","epochs.jsonl.gz","predict.json","scores.jsonl.gz")


def csv_bytes(rows):
    stream=StringIO(newline="")
    w=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return stream.getvalue().encode("utf-8")


def collect(root,arm):
    """The same episode must have the same label and action clock in every role."""
    traces={}
    base=set()
    alt=set()
    labels={}
    hashes={}
    modes=set()
    environments=[]
    for seed in range(3):
        roles=partition(seed)
        traces[seed]={}
        reference=None
        for name,(family,method) in layout(arm).items():
            rel=Path(family)/f"p{seed}"/method
            folder=root/rel
            if not all((folder/f).is_file() for f in RETURN):
                raise ValueError(f"incomplete fit or prediction for {rel}")
            fit,cfg=check_fit(folder,seed,family,method)
            info=fit["identity"]
            modes.add(info["synthetic"])
            base.add(info["source_sha256"])
            if family=="safe-last": alt.add(info["alt_sha256"])
            for f in RETURN: hashes[(rel/f).as_posix()]=digest(folder/f)
            if info["environment"] not in environments: environments.append(info["environment"])
            evaluated=check_prediction(folder,fit,cfg,roles)
            traces[seed][name]=evaluated
            for row in chain(fit["train"],evaluated):
                key=row["task"],row["episode"]
                meta=row["success"],row["T"]
                if labels.setdefault(key,meta)!=meta:
                    raise ValueError("inconsistent per-episode label or action clock")
            if name=="hide_seek": reference=fit
            if name in ("uniform","full-context"):
                if fit["initial_sha256"]!=reference["initial_sha256"]:
                    raise ValueError("paired LSTM initializations differ")
    if len(base)!=1 or len(alt)!=int(arm=="safe-last") or len(modes)!=1 or len(labels)!=500:
        raise ValueError("mismatched input cohort, spin-off or coverage")
    inputs=dict(protocol_sha256=LOCK,split_sha256=lock()["split_sha256"],code_sha256=version(),
                cohort_sha256=next(iter(base)),last_labelled_sha256=next(iter(alt),None),
                inventory=hashes,environments=environments)
    return traces,next(iter(modes)),inputs


def write_result(folder,groups,arm,replay,synthetic,inputs):
    def joined(key): return [row for group in groups for row in group[key]]
    cases=joined("panels")
    summary=summarize(cases,arm,synthetic=synthetic,replay=replay)
    manifest={
        "inputs.json":save_json(folder/"inputs.json",inputs),
        "summary.json":save_json(folder/"summary.json",summary),
        "panels.csv":put(folder/"panels.csv",csv_bytes([rounded(r) for r in cases])),
        "alarms.csv":put(folder/"alarms.csv",csv_bytes(joined("alarms"))),
        "calibration.json":save_json(folder/"calibration.json",joined("groups")),
        "bands.jsonl.gz":write_records(folder/"bands.jsonl.gz",joined("bands")),
    }
    save_json(folder/"digests.json",manifest)


def process(root,arm,replay,*,audit_only=False):
    root=Path(root)
    traces,synthetic,inputs=collect(root,arm)
    folder=root/"reports"/arm/replay
    if not audit_only:
        groups=[panels(traces[seed],partition(seed),replay) for seed in range(3)]
        write_result(folder,groups,arm,replay,synthetic,inputs)
    receipt=audit_result(folder,traces,arm,replay,synthetic,inputs)
    if not audit_only: save_json(folder/"audit.json",receipt)
    return receipt
