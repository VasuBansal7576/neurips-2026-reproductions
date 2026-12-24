"""An optional, credit-guarded, private attached Modal runner. See README first.

Use a new work directory. State and provider IDs in it must remain private.
Only the five study modules, pins, deposited grid and (when resuming) the
training state are sent. There is never a deployment, web endpoint or volume.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import signal
import statistics as stat
import time

ROOT=Path(__file__).resolve().parent
MODULES=('experiment.py','learn.py','milano.py','score.py','warp.py')
ORDER=('pilot','21','42','63')
GRID='e64a0de34ab0a1bb872564dbd3487904e65701464a5dcf2dfe204e1547fa1a71'
RATE=.74+2*.0473+8*.008
PILOT_SECONDS=600
SETUP=540
START=180
EXIT=60
OVERHEAD=.12


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bound(sec):
    # Count setup as if a worker were billed throughout build and startup.
    return RATE*(sec+SETUP+START+EXIT)/3600+OVERHEAD


def estimate(folder):
    report=json.loads((folder/'run-pilot.json').read_text())
    log=(folder/'steps-pilot.jsonl').read_bytes()
    if sha(log)!=report['artifact_sha256']['steps-pilot.jsonl']:
        raise ValueError('Pilot timing evidence mismatch')
    steps=[json.loads(line) for line in log.splitlines()]
    check=[r['step_s'] for r in steps]
    if [r['step'] for r in steps]!=list(range(1,33)) or not report['checkpoint_roundtrip']:
        raise ValueError("Bad pilot")
    if report['batch']!=2048 or report['epochs']!=3000 or report['gpu_peak_allocated']>18*1024**3:
        raise ValueError('Configuration or memory guard')
    elapsed=report["inference_s"]
    typical=stat.mean(check[1:])
    p90=stat.quantiles(check[1:], n=10,method='inclusive')[-1]
    # One-off channel and warm-up time is paid once per worker.
    typical_per=typical*3000+17*elapsed+90
    stress_per=math.ceil(max(2*typical,p90*1.45)*3000+max(180.,34*elapsed+90))
    ceiling=max(900,math.ceil(stress_per/300)*300)
    return dict(measured_avg_step=stat.mean(check),warm_mean_s=typical,warm_p90_s=p90,
                max_step_s=max(check),inference_s=elapsed,expected_seconds_per_seed=typical_per,
                main_expected_compute_usd=typical_per*3*RATE/3600,stress_s_per_seed=stress_per,
                timeout_per_seed_s=ceiling,all_stages_provision_usd=bound(PILOT_SECONDS)+3*bound(ceiling),
                gpu_peak_bytes=report['gpu_peak_allocated'])


def check_credit(needed,remaining):
    from modal import Workspace
    b=Workspace.from_context().billing
    s=b.summary()
    rates=b.rates()
    caps={'gpu_hour_cost_l4':.74,'cpu_hour_cost':.0473,
          'mem_gib_hour_cost':.008,'egress_gib_cost':.04}
    if any(not 0<=float(rates[k])<=v for k,v in caps.items()):
        raise ValueError('Review provider rates before launch')
    applied=-float(s.adjustments['Credits'])
    if not (float(s.billed_cost)==0 and applied>0 and float(s.adjustments['Plan Cost'])==0):
        raise ValueError('Active Starter credit evidence required')
    # The operator supplies a lower bound on available credits after other commitments.
    if not (math.isfinite(remaining) and min(remaining,30-applied)>=needed):
        raise ValueError('Insufficient credit headroom')
    return dict(checked_at=datetime.now(timezone.utc).isoformat(),applied=applied,
                billed=float(s.billed_cost),metered=float(s.metered_cost),
                rates={k:float(rates[k]) for k in caps},operator_available=remaining)


def alarm(*exc):
    raise TimeoutError('Attached run wall watchdog')


def main(stage, work, available, execute):
    import modal
    if not 0 < available <= 14:
        raise ValueError('Set a conservative remaining study budget up to $14')
    outputs=work/'outputs'
    sources={f:sha((ROOT/'src'/f).read_bytes()) for f in MODULES}
    sources['gpu.lock']=sha((ROOT/'gpu.lock').read_bytes())
    grid=(ROOT/'data/milano_grid_corrected.npy').read_bytes()
    if sha(grid)!=GRID:
        raise ValueError("Input hash mismatch")
    seconds=PILOT_SECONDS
    used=0
    for name in ORDER[:ORDER.index(stage)]:
        prev=json.loads((work/(name+".json")).read_text())
        if not prev.get('completed') or prev['sources']!=sources:
            raise RuntimeError('Missing stage or different experiment source')
        used+=prev['provision']
    state=None
    if stage!='pilot':
        stats=estimate(outputs)
        print('Forecast',json.dumps(stats),flush=True)
        if stats['all_stages_provision_usd']>14:
            raise RuntimeError('Main cost ceiling cannot be covered')
        seconds=stats['timeout_per_seed_s']
        if stage=='21':
            state=(outputs/'resume.npz').read_bytes()
            pilot=json.loads((outputs/'run-pilot.json').read_text())
            if sha(state)!=pilot['artifact_sha256']['resume.npz']:
                raise RuntimeError('Wrong checkpoint')
    if bound(PILOT_SECONDS)>1 or used+bound(seconds)>14 or (work/f'{stage}.json').exists():
        raise ValueError('Duplicate job or over budget')
    pending=bound(seconds)*(1 if stage=='pilot' else len(ORDER)-ORDER.index(stage))
    verified=check_credit(pending,available)
    print('Rates and active credits checked, current stage maximum provision',round(bound(seconds),5),
          'remaining planned work including stage',round(pending,5),flush=True)
    if not execute:
        print('Preflight only. No worker requested.')
        return
    work.mkdir(mode=0o700,parents=True,exist_ok=True)
    outputs.mkdir(mode=0o700,exist_ok=True)
    key=work/(stage+'.json')
    app=modal.App('milano-replay-'+stage,include_source=False)
    packages=(ROOT/'gpu.lock').read_text().strip().splitlines()
    image=modal.Image.debian_slim(python_version='3.12').pip_install(packages)
    image=image.env(dict(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',
                         MKL_NUM_THREADS='1',BLIS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',
                         CUBLAS_WORKSPACE_CONFIG=':4096:8',PYTHONDONTWRITEBYTECODE='1'))
    for f in MODULES:
        image=image.add_local_file(ROOT/'src'/f,'/root/study/'+f)

    @app.function(image=image,gpu='L4',cpu=(1,2),memory=(4096,8192),serialized=True,
                  max_containers=1,min_containers=0,retries=0,timeout=seconds,
                  startup_timeout=START,single_use_containers=True,scaledown_window=2)
    def train(data,label,ckpt,wall_limit):
        import sys,time
        if time.time()>wall_limit:
            raise TimeoutError('Request expired')
        sys.path.insert(0,'/root/study')
        from experiment import run_stage
        return run_stage(data,label,'cuda',ckpt,wall_limit)

    record=dict(stage=stage,begin=time.time(),sources=sources,input_sha=GRID,preflight=verified,
                provision=bound(seconds),max_run_seconds=seconds,completed=False)
    key.open('x').write(json.dumps(record,indent=2))
    def save():
        key.write_text(json.dumps(record,indent=2))
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(SETUP)
    try:
        with modal.enable_output(),app.run(detach=False):
            ready=time.time()
            record.update(app=app.app_id,ready=ready)
            save()
            signal.alarm(seconds+START+EXIT)
            call=train.spawn(grid,stage,state,ready+START+seconds)
            record['call']=call.object_id
            save()
            try:
                items=call.get(timeout=seconds+START)
            except BaseException:
                call.cancel(terminate_containers=True)
                raise
            record['returned']=time.time()
            report=json.loads(items[f'run-{stage}.json'])
            if report['stage']!=stage or report['target']['input_sha256']!=GRID:
                raise ValueError('Result provenance mismatch')
            for name,content in items.items():
                if Path(name).name!=name or name.startswith('.') or len(content)>32*1024**2:
                    raise ValueError('Unexpected artifact')
                if name!=f'run-{stage}.json' and sha(content)!=report['artifact_sha256'][name]:
                    raise ValueError('Result hash mismatch')
                with (outputs/name).open('xb') as w:
                    w.write(content)
            record.update(completed=True,bytes_received=sum(map(len,items.values())))
    finally:
        signal.alarm(0)
        record['end']=time.time()
        save()
        print('CLI wall seconds',record['end']-record['begin'],flush=True)
    if stage=='pilot':
        print("Measured",json.dumps(estimate(outputs)),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('stage',choices=ORDER)
    parser.add_argument('--work',type=Path,required=True,help='Private records directory outside the Space')
    parser.add_argument('--available',type=float,required=True)
    parser.add_argument('--execute',action='store_true',help='Use credits after a successful check')
    args=parser.parse_args()
    main(args.stage,args.work,args.available,args.execute)
