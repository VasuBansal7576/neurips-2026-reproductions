"""Versioned file contracts shared by the training runner and stdlib-only grader."""
from __future__ import annotations

from dataclasses import asdict,replace
import math
from pathlib import Path
import re

from .persist import decode,digest,encode,fingerprint,read_json,records
from .report import validate_rows
from .spec import LOCK,lock,partition,schedule,spec


def effective(method,arm,synthetic):
    base=spec(method,arm)
    # The simulator control is deliberately ineligible for scientific comparison.
    return replace(base,hidden=6,epochs=2,warmup=min(base.warmup,1)) if synthetic else base


def version():
    here=Path(__file__).parent
    files=sorted(here.glob("*.py"))+[here/"table1.json"]
    return fingerprint({p.name:digest(p) for p in files})


def valid_sha(s):
    return isinstance(s,str) and re.fullmatch("[0-9a-f]{64}",s) is not None


def describe(cfg,seed,*,synthetic,source_sha,alternate_sha,micro,env):
    if not valid_sha(source_sha): raise ValueError("invalid cohort hash")
    if not synthetic and source_sha!=lock()["cohort"]["sha256"]:
        raise ValueError("wrong source")
    if (cfg.arm=="safe-last" and not valid_sha(alternate_sha)) or (cfg.arm!="safe-last" and alternate_sha is not None):
        raise ValueError("last-labelled hashes belong only to that sensitivity")
    if type(micro) is not int or not 1<=micro<=64 or (cfg.balanced and micro<64):
        raise ValueError("invalid microbatch cap")
    if not env["deterministic"] or env["tf32"] or env["threads"]!=1 or env["interop"]!=1:
        raise ValueError("unexpected numerical runtime")
    config=decode(encode(asdict(cfg)))
    return dict(format="independent-fit-v1",protocol_sha256=LOCK,code_sha256=version(),
                synthetic=synthetic,partition=seed,source_sha256=source_sha,alt_sha256=alternate_sha,
                micro=micro,config=config,environment=env)


def check_fit(folder,seed,arm,method,*,verify_draws=True):
    """Verify identity, training-only dependencies, all scheduled epochs and updates."""
    fit=read_json(folder/"fit.json")
    info=fit["identity"]
    if type(info["synthetic"]) is not bool: raise ValueError("bad control declaration")
    cfg=effective(method,arm,info["synthetic"])
    expected=describe(cfg,seed,synthetic=info["synthetic"],source_sha=info["source_sha256"],
                      alternate_sha=info["alt_sha256"],micro=info["micro"],env=info["environment"])
    if info!=expected or fingerprint(expected)!=fit["fit_id"]:
        raise ValueError("declared identity differs from active runner")
    if not valid_sha(fit["initial_sha256"]) or not valid_sha(fit["model_sha256"]):
        raise ValueError("bad model fingerprints")
    epoch_file=folder/"epochs.jsonl.gz"
    if digest(epoch_file)!=fit["epochs_sha256"]: raise ValueError("training log changed")
    train=[r for r in partition(seed) if r.role=="train"]
    manifest=fit["train"]
    if [(r["task"],r["episode"]) for r in manifest]!=[r.key for r in train]:
        raise ValueError("fit contains out-of-scope or noncanonical training rows")
    if any(type(r["success"]) is not bool or type(r["T"]) is not int or not 1<=r["T"]<=1024 for r in manifest):
        raise ValueError("invalid training manifest")
    failure=[not r["success"] for r in manifest]
    ns=[(r["T"]+cfg.width-1)//cfg.width for r in manifest]
    if not any(failure) or all(failure):
        raise ValueError("train requires two classes")
    if cfg.objective=="contrastive" and any(f and n<2 for f,n in zip(failure,ns)):
        raise ValueError("invalid training support for onset")
    n_epochs=0
    for i,row in enumerate(records(epoch_file),1):
        n_epochs+=1
        if i!=row["epoch"] or i>cfg.epochs:
            raise ValueError("invalid epoch sequence")
        if row["intra_active"]!=(cfg.objective=="contrastive" and i>cfg.warmup):
            raise ValueError("wrong warmup state")
        if len(row["steps"])!=math.ceil(len(train)/cfg.batch):
            raise ValueError("wrong update count")
        for s in row["steps"]:
            if not all(math.isfinite(s[k]) for k in ("loss","data","intra","l2","mean_proxy_onset","seconds")):
                raise ValueError("nonfinite update statistics")
            if not row["intra_active"] and (s["intra"]!=0 or s["mean_proxy_onset"]!=0):
                raise ValueError("intra term active during warmup")
            if not math.isclose(s["loss"],s["data"]+cfg.lambda_intra*s["intra"]+s["l2"],
                                rel_tol=2e-5,abs_tol=1e-6):
                raise ValueError("inconsistent loss decomposition")
        if verify_draws:
            batches=schedule(train,failure,cfg,i)
            draws=[[train[j].key for j in b] for b in batches]
            if (row["draw_sha256"]!=fingerprint(draws)
                    or [s["batch"] for s in row["steps"]]!=list(map(len,batches))
                    or [s["microbatches"] for s in row["steps"]]!=[math.ceil(len(b)/info["micro"]) for b in batches]
                    or row["draws"]!=sum(map(len,batches))
                    or row["valid_positions"]!=sum(ns[j] for b in batches for j in b)
                    or row["padded_positions"]!=max(ns)*row["draws"]):
                raise ValueError("training schedule differs from frozen sampler")
    if n_epochs!=cfg.epochs: raise ValueError("incomplete training log")
    return fit,cfg


def check_prediction(folder,fit,cfg,roles):
    pred=read_json(folder/"predict.json")
    path=folder/"scores.jsonl.gz"
    if (pred.get("fit_sha256")!=digest(folder/"fit.json") or pred.get("model_sha256")!=fit["model_sha256"]
            or pred.get("scores_sha256")!=digest(path) or pred.get("fit_id")!=fit["fit_id"]):
        raise ValueError("prediction provenance or score digest mismatch")
    rows=list(records(path))
    validate_rows(rows,roles,cfg)
    return rows
