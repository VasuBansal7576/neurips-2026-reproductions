"""Fit, predict and profile on exactly the requested partitions. No submission logic."""
from __future__ import annotations
from dataclasses import replace
from pathlib import Path
from statistics import median
import tempfile
import time

import torch

from .data import Source,stage
from .evidence import check_fit,check_prediction,describe,effective
from .metrics import rounded
from .persist import digest,fingerprint,model_digest,read_state,save_json,save_state,write_records
from .report import panels,validate_rows
from .spec import methods,partition,pilot_roles
from .training import Engine,configure,infer,sync


def train_manifest(data):
    return [dict(task=r.task,episode=r.episode,T=t,success=not f)
            for r,t,f in zip(data.rows,data.steps,data.failure)]


def score_rows(data,values,cfg):
    if len(data.rows)!=len(values): raise ValueError("incomplete predictions")
    return [dict(partition=r.seed,task=r.task,episode=r.episode,role=r.role,success=not fail,T=t,
                 method=cfg.method,arm=cfg.arm,width=cfg.width,scores=v)
            for r,t,fail,v in zip(data.rows,data.steps,data.failure,values)]


def peak(device):
    if device!="cuda": return {}
    return dict(peak_allocated_bytes=torch.cuda.max_memory_allocated(),
                peak_reserved_bytes=torch.cuda.max_memory_reserved())


class Runner:
    def __init__(self,args,budget,emit):
        self.args=args
        self.out=Path(args.out)
        self.budget=budget
        self.emit=emit
        self.cache=None
        self.cache_key=None
        self.device=args.device
        self.micro=args.micro_batch
        self.env=configure(self.device)
        self.selected=methods(args.arm) if args.method=="all" else (args.method,)
        self.emit("runtime",**self.env)
        budget.check()
        start=time.perf_counter()
        self.source=Source(args.data,synthetic=args.fixture,alt=args.safe_alt,
                           alt_sha=args.safe_alt_sha256,check=budget.check)
        self.open_seconds=time.perf_counter()-start
        self.emit("source_verified",source_sha256=self.source.digest,alt_sha256=self.source.alt_digest,
                  open_seconds=self.open_seconds,dim=self.source.dim,keys=len(self.source.idx),
                  scope="synthetic" if args.fixture else "independent-third-party")

    def identity(self,cfg,seed):
        return describe(cfg,seed,synthetic=self.source.synthetic,source_sha=self.source.digest,
                        alternate_sha=self.source.alt_digest,micro=self.micro,env=self.env)

    def load(self,cfg,rows,phase,*,reuse=True):
        key=(cfg.stream,cfg.width,phase,tuple(rows))
        if self.cache_key==key and reuse:
            self.emit("reuse_staged_tensor",stream=cfg.stream,phase=phase,width=cfg.width,n=len(rows))
            return self.cache
        self.cache=self.cache_key=None
        start=time.perf_counter()
        data=stage(self.source,rows,cfg,self.device,phase=phase,check=self.budget.check)
        sync(self.device)
        self.emit("staged",phase=phase,partition=rows[0].seed,stream=cfg.stream,width=cfg.width,
                  storage=str(data.data.dtype),shape=list(data.data.shape),seconds=time.perf_counter()-start,
                  **peak(self.device))
        if reuse: self.cache,self.cache_key=data,key
        return data

    def fit(self,seed,cfg,roles):
        rel=Path(cfg.arm)/f"p{seed}"/cfg.method
        folder=self.out/rel
        ck=self.out/"_checkpoints"/rel
        identity=self.identity(cfg,seed)
        fit_id=fingerprint(identity)
        start=time.perf_counter()
        have=(folder/"fit.json").is_file()
        saved=(ck/"head.json").is_file()
        if (have or saved) and not self.args.resume:
            raise ValueError("existing fit or checkpoint, require explicit --resume")
        if have:
            fit,_=check_fit(folder,seed,cfg.arm,cfg.method,verify_draws=False)
            if fit["fit_id"]!=fit_id: raise ValueError("cannot resume a different fit")
            self.emit("fit_already_complete",partition=seed,method=cfg.method,fit_id=fit_id)
            return
        until=self.args.until_epoch or cfg.epochs
        if not 1<=until<=cfg.epochs: raise ValueError("invalid checkpoint boundary")
        data=self.load(cfg,[r for r in roles if r.role=="train"],"train")
        engine=Engine(cfg,self.source.dim,seed,self.device)
        initial=model_digest(engine.model)
        epochs=[]
        if saved:
            state=read_state(ck,fit_id)
            if state["initial_sha256"]!=initial: raise ValueError("initialization differs")
            engine.restore(state)
            epochs=state["epochs"]
            if engine.done>until: raise ValueError("cannot move checkpoint backward")
            del state
        self.emit("fit_start",partition=seed,method=cfg.method,fit_id=fit_id,completed=engine.done,
                  epochs=cfg.epochs,until=until,train_n=len(data.rows),start_seconds=time.perf_counter()-start)
        previous=engine.done
        for i in range(previous+1,until+1):
            self.budget.check()
            row=engine.epoch(data,i,micro=self.micro,check=self.budget.check)
            epochs.append(row)
            self.emit("epoch",stdout=False,fit_id=fit_id,**row)
            if i%self.args.log_every==0 or i in (1,2,cfg.warmup,cfg.warmup+1,until):
                self.emit("progress",partition=seed,method=cfg.method,epoch=i,of=cfg.epochs,
                          elapsed_s=time.perf_counter()-start,epoch_s=row["seconds"],
                          loss=sum(s["loss"] for s in row["steps"])/len(row["steps"]),
                          intra_active=row["intra_active"],**peak(self.device))
            if i%self.args.checkpoint_every==0 or i==until:
                tick=time.perf_counter()
                state=engine.state(epochs)
                state["initial_sha256"]=initial
                head=save_state(ck,fit_id,state)
                del state
                self.emit("checkpoint",fit_id=fit_id,epoch=i,sha256=head["sha256"],
                          seconds=time.perf_counter()-tick)
        if until<cfg.epochs:
            self.emit("fit_paused",epoch=until,fit_id=fit_id)
            return
        log_sha=write_records(folder/"epochs.jsonl.gz",epochs)
        model_sha=model_digest(engine.model)
        fit=dict(fit_id=fit_id,identity=identity,train=train_manifest(data),
                 initial_sha256=initial,model_sha256=model_sha,epochs_sha256=log_sha)
        save_json(folder/"fit.json",fit)
        self.emit("fit_complete",partition=seed,method=cfg.method,fit_id=fit_id,
                  model_sha256=model_sha,elapsed_s=time.perf_counter()-start,
                  resumed_from=previous,updates=sum(len(r["steps"]) for r in epochs))

    def predict(self,seed,cfg,roles):
        rel=Path(cfg.arm)/f"p{seed}"/cfg.method
        folder=self.out/rel
        if not (folder/"fit.json").is_file(): raise ValueError("complete fit required before prediction")
        fit,saved_cfg=check_fit(folder,seed,cfg.arm,cfg.method,verify_draws=False)
        if fit["identity"]!=self.identity(cfg,seed) or saved_cfg!=cfg:
            raise ValueError("cannot score a different fit")
        if (folder/"predict.json").exists():
            if not self.args.resume: raise ValueError("prediction exists, require --resume")
            check_prediction(folder,fit,cfg,roles)
            self.emit("predict_already_complete",method=cfg.method,partition=seed)
            return
        start=time.perf_counter()
        engine=Engine(cfg,self.source.dim,seed,self.device)
        state=read_state(self.out/"_checkpoints"/rel,fit["fit_id"])
        if len(state["epochs"])!=cfg.epochs: raise ValueError("incomplete fit")
        engine.model.load_state_dict(state["model"],strict=True)
        del state
        if model_digest(engine.model)!=fit["model_sha256"]:
            raise ValueError("checkpoint does not match frozen model")
        data=self.load(cfg,[r for r in roles if r.role!="train"],"evaluate")
        values=infer(engine.model,data,cfg,check=self.budget.check)
        rows=score_rows(data,values,cfg)
        validate_rows(rows,roles,cfg)
        result=write_records(folder/"scores.jsonl.gz",rows)
        save_json(folder/"predict.json",dict(fit_id=fit["fit_id"],fit_sha256=digest(folder/"fit.json"),
                  scores_sha256=result,model_sha256=fit["model_sha256"]))
        self.emit("predict_complete",partition=seed,method=cfg.method,rows=len(rows),scores_sha256=result,
                  seconds=time.perf_counter()-start,**peak(self.device))

    def _profile(self,cfg,seed,roles,folder):
        """Profile true training-set epoch sizes, then discard that model."""
        if self.device=="cuda": torch.cuda.reset_peak_memory_stats()
        start=time.perf_counter()
        work=replace(cfg,warmup=min(cfg.warmup,1),epochs=self.args.smoke_epochs)
        data=self.load(work,[r for r in roles if r.role=="train"],"train",reuse=False)
        engine=Engine(work,self.source.dim,seed,self.device)
        sync(self.device)
        setup=time.perf_counter()-start
        epochs=[]
        for i in range(1,work.epochs+1):
            self.budget.check()
            row=engine.epoch(data,i,micro=self.micro,check=self.budget.check)
            epochs.append(row)
            self.emit("smoke_epoch",partition=seed,method=cfg.method,epoch=i,
                      epoch_seconds=row["seconds"],updates=len(row["steps"]),
                      intra_active=row["intra_active"],**peak(self.device))
        write_records(folder/"timed_epochs.jsonl.gz",epochs)
        return dict(epoch_seconds=[r["seconds"] for r in epochs],setup_seconds=setup,
                    train_n=len(data.rows),updates_per_epoch=len(epochs[0]["steps"]),
                    padded_length=max(data.ns),actual_epochs=cfg.epochs,**peak(self.device))

    def _pilot(self,cfg,seed,roles,folder):
        """A second freshly initialized two-epoch run with disjoint mock roles."""
        short=replace(cfg,warmup=min(cfg.warmup,1),epochs=2)
        pilot=pilot_roles(roles)
        data=self.load(short,[r for r in pilot if r.role=="train"],"pilot",reuse=False)
        engine=Engine(short,self.source.dim,seed,self.device)
        one=engine.epoch(data,1,micro=self.micro,check=self.budget.check)
        folder.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(prefix=".pilot-",dir=folder) as tmp:
            tick=time.perf_counter()
            save_state(Path(tmp),"train-only",engine.state([one]))
            saved=time.perf_counter()-tick
            expected=model_digest(engine.model)
            del engine
            engine=Engine(short,self.source.dim,seed,self.device)
            engine.restore(read_state(Path(tmp),"train-only"))
            if model_digest(engine.model)!=expected: raise ValueError("pilot checkpoint mismatch")
        two=engine.epoch(data,2,micro=self.micro,check=self.budget.check)
        write_records(folder/"pilot_epochs.jsonl.gz",[one,two])
        del data
        tick=time.perf_counter()
        data=self.load(short,[r for r in pilot if r.role!="train"],"pilot",reuse=False)
        predictions=infer(engine.model,data,short,check=self.budget.check)
        rows=score_rows(data,predictions,short)
        validate_rows(rows,pilot,short)
        write_records(folder/"pilot_scores.jsonl.gz",rows)
        evaluated=panels({cfg.method:rows},pilot)
        evaluated["panels"]=[rounded(row) for row in evaluated["panels"]]
        write_records(folder/"pilot_evaluation.jsonl.gz",[evaluated])
        return dict(pilot_panels=len(evaluated["panels"]),pilot_eval_seconds=time.perf_counter()-tick,
                    pilot_train_n=90,pilot_eval_n=len(rows),checkpoint_seconds=saved,**peak(self.device))

    def smoke(self,seed,configs,roles):
        out=self.out/"_smoke"/self.args.arm/f"p{seed}"
        if (out/"timing.json").exists(): raise ValueError("preserve previous smoke; use a fresh output root")
        details={}
        for cfg in configs:
            self.budget.check()
            folder=out/cfg.method
            info=self._profile(cfg,seed,roles,folder)
            info.update(self._pilot(cfg,seed,roles,folder))
            observed=info["epoch_seconds"]
            steady=median(observed[1:])
            n_ck=(cfg.epochs+self.args.checkpoint_every-1)//self.args.checkpoint_every
            overhead=(info["setup_seconds"]+3*info["pilot_eval_seconds"]+
                      n_ck*info["checkpoint_seconds"]+observed[0])
            central=cfg.epochs*steady+overhead
            upper=cfg.epochs*max(observed[1:])*1.5+2*overhead+10
            info.update(projected_seconds_per_partition=central,
                        conservative_seconds_per_partition=upper)
            details[cfg.method]=info
            self.emit("smoke_method",method=cfg.method,**info)
        payload=dict(scope="TRAIN ONLY. Functional control, no scientific estimates.",
                     synthetic=self.source.synthetic,environment=self.env,arm=self.args.arm,partition=seed,
                     source_sha256=self.source.digest,alt_sha256=self.source.alt_digest,
                     open_seconds=self.open_seconds,methods=details,checkpoint_every=self.args.checkpoint_every,
                     micro=self.micro,identities={c.method:self.identity(c,seed) for c in configs})
        for prefix in ("projected","conservative"):
            payload[prefix+"_seconds_all_partitions"]=self.open_seconds+3*sum(
                i[prefix+"_seconds_per_partition"] for i in details.values())
        save_json(out/"timing.json",payload)
        self.emit("smoke_complete",partition=seed,**{k:v for k,v in payload.items()
                  if k.endswith("_seconds_all_partitions")})

    def execute(self):
        configs=[effective(m,self.args.arm,self.source.synthetic) for m in self.selected]
        for seed in range(3) if self.args.partition=="all" else [int(self.args.partition)]:
            self.budget.check()
            roles=partition(seed)
            if self.args.command=="dry":
                info=[self.identity(c,seed) for c in configs]
                if not all(c.stream in self.source.width and c.width%self.source.width[c.stream]==0 for c in configs):
                    raise ValueError("incompatible source widths")
                for r in roles:
                    if r.role=="train" and r.key not in self.source.idx: raise ValueError("missing training ID")
                save_json(self.out/"_dry"/self.args.arm/f"p{seed}"/"setup.json",
                          dict(identities=info,open_seconds=self.open_seconds,labels_read=0))
                self.emit("dry_complete",partition=seed,labels_read=0)
            elif self.args.command=="smoke":
                self.smoke(seed,configs,roles)
            else:
                if self.args.command in ("fit","run"):
                    for cfg in configs:
                        self.budget.check()
                        self.fit(seed,cfg,roles)
                if self.args.command in ("predict","run"):
                    for cfg in configs:
                        self.budget.check()
                        self.predict(seed,cfg,roles)
            self.cache=self.cache_key=None
