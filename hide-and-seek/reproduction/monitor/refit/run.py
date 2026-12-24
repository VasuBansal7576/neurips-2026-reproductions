"""Reproduce the two-by-two timing test on a local numeric input. No network calls."""
from __future__ import annotations

import argparse
import math
import os
from pathlib import Path
import sys
import time

HERE=Path(__file__).resolve().parent
if __name__=='__main__':
    sys.path[:0]=[str(HERE),str(HERE.parents[1])]
    os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG",":4096:8")

from hns import evidence,spec,runner,persist,data,training,report
from window import Fit,need

PREVIOUS='7ee806256f6f2234bd3df1d073d4a9bcaec2686ef73a3d9801f28f29e0e08c97'
VERSION='127ba1fb36beca0f3de9a5ca947f1f595997e60fc74fb50b3f2e7df5573893dc'
RULES=('cycle','replace')
CLOCKS=('current','past')


def key(rule,clock,seed):
    return f'{rule}-{clock}-p{seed}'


def gate(samples):
    """Estimate six more fits using the slower of per-fit or pooled time, with margin."""
    need(len(samples)==6 and all(math.isfinite(t) and t>0 for t in samples),'complete timing gate')
    return max(1.13*sum(samples),6*max(samples)*1.04)+12


def anchors():
    p=HERE/'original.json'
    need(persist.digest(p)==PREVIOUS and evidence.version()==VERSION,'runner and earlier training commitments')
    return persist.read_json(p)


def check_runtime(env):
    need(env['threads']==env['interop']==1 and env['deterministic'] and not env['tf32'],'determinism')
    need(env['device']=='cuda' and env['numpy']=='2.2.6' and env['torch']=='2.8.0+cu128'
         and env['cudnn']==91002 and env['cuda']=='12.8' and env['accelerator']=='NVIDIA L4'
         and env['workspace']==':4096:8' and env['python'].startswith('3.12.'),'original L4 path')


def run(path,out,device,deadline=None,*,synthetic=False,provider=False,emit=print):
    """Write local private scores and training evidence. Never write features or weights."""
    begin=time.monotonic()
    def remaining():
        return (deadline-time.monotonic()) if deadline is not None else float('inf')
    def check():
        if remaining()<=0:raise TimeoutError('fit budget exhausted')
    def say(event,*args):
        emit(event,round(time.monotonic()-begin,3),*args)
    def save(status):
        info.update(status=status,elapsed_s=time.monotonic()-begin,peaks=runner.peak(device))
        persist.save_json(out/'run.json',info)
    check()
    ref=anchors()
    env=training.configure(device)
    if provider:
        need(deadline is not None and not synthetic,'production run only')
        check_runtime(env)
    out=Path(out)
    out.mkdir(exist_ok=False,parents=True,mode=0o700)
    source=data.Source(path,synthetic=synthetic,check=check)
    cfg=evidence.effective('hide_seek','primary',synthetic)
    info=dict(synthetic=synthetic,provider=provider,environment=env,cohort=source.digest,
              runner=VERSION,protocol=spec.LOCK,anchor=PREVIOUS,fits={},timing_gate=None)
    save('starting')
    say('input_verified',source.dim)
    refs={}
    init={}
    elapsed=[]
    try:
        for rule in RULES:
            if rule=='replace':
                threshold=gate(elapsed)
                free=remaining()
                decision=free>=threshold
                info['timing_gate']=dict(required_s=threshold,remaining_s=free if math.isfinite(free) else None,
                                         allow=decision)
                say('timing_gate',round(threshold,2),decision)
                if not decision:
                    save('complete_cycle')
                    return info
            for seed in range(3):
                check()
                assignments=spec.partition(seed)
                train=[r for r in assignments if r.role=='train']
                evaluation=[r for r in assignments if r.role!='train']
                need((len(train),len(evaluation))==(210,290) and len({r.key for r in assignments})==500,'split')
                t0=time.monotonic()
                x=data.stage(source,train,cfg,device,phase='train',check=check)
                y=data.stage(source,evaluation,cfg,device,phase='evaluate',check=check)
                for clock in CLOCKS:
                    check()
                    name=key(rule,clock,seed)
                    f=Fit(x,cfg,clock,rule,seed,device)
                    need(init.setdefault(seed,f.initial)==f.initial,'initials paired')
                    if not synthetic:need(f.initial==ref[str(seed)]['initial'],'initial identity')
                    for epoch in range(1,cfg.epochs+1):
                        note=f.epoch(epoch,check)
                        digest=note['draw_sha256']
                        need(refs.setdefault((seed,rule,epoch),digest)==digest,'matched draws')
                        if not synthetic and rule=='cycle':
                            need(ref[str(seed)]['draws'][epoch-1]==digest,'original draw')
                        if epoch%100==0 or epoch==5:say('train_progress',name,epoch)
                    model=persist.model_digest(f.model)
                    scored=runner.score_rows(y,f.predict(y,check),cfg)
                    report.validate_rows(scored,assignments,cfg)
                    need(model==persist.model_digest(f.model),'prediction is read only')
                    logs=persist.write_records(out/name/'epochs.jsonl.gz',f.history)
                    scores=persist.write_records(out/name/'scores.jsonl.gz',scored)
                    dt=time.monotonic()-t0
                    elapsed.append(dt)
                    info['fits'][name]=dict(clock=clock,sampler=rule,partition=seed,model=model,
                        epoch_log=logs,predictions=scores,score_content=persist.fingerprint(scored),
                        initial=f.initial,draws=persist.fingerprint([v['draw_sha256'] for v in f.history]),
                        epochs=len(f.history),updates=sum(len(v['steps']) for v in f.history),elapsed_s=dt)
                    save('fitting')
                    say('fit_finished',name,round(dt,2))
                    del scored,f
                    t0=time.monotonic()
                del x,y
        save('complete')
        return info
    except TimeoutError:
        save('interrupted')
        say('wall_stop',len(info['fits']))
        return info


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('data',type=Path)
    ap.add_argument('out',type=Path)
    ap.add_argument('--device',choices=['cpu','cuda'],required=True)
    args=ap.parse_args()
    os.umask(0o077)
    run(args.data,args.out,args.device)
