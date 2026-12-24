"""Bounded CPU matching and sequential L4 fitting. No service is deployed.

Only use with explicit opt-in and sufficient prepaid credit. Private provider
receipts belong outside the public trees. Direct training requires no cache.
"""
import argparse
import json
import math
from pathlib import Path
import signal
import statistics
import time

from on_modal import MODULES, ORDER, GRID, ROOT, RATE, SETUP, START, EXIT, bound, sha, check_credit, alarm

FILES=(*MODULES,"coupling_cache.py")
SEEDS=(21,42,63)
WIDTH=250
CPU_WALL=16200   # all three independent banks combined, not per block
CPU_RATE=.0473+4*.008
CPU_PROVISION=(CPU_WALL+SETUP+START+EXIT)*3*CPU_RATE/3600+.18
GPU_WALL=2400
GPU_PROVISION=bound(GPU_WALL)
PILOT_PROVISION=2*bound(600)


def sha_sources():
    return {f:sha((ROOT/'src'/f).read_bytes()) for f in FILES} | {"gpu.lock":sha((ROOT/'gpu.lock').read_bytes())}


def forecast():
    observations=json.loads((ROOT/'provenance/pilot-observations.json').read_text())
    if len(observations)!=2 or PILOT_PROVISION>1:
        raise ValueError("Review pilot evidence")
    warm=[]
    inference=[]
    for t in observations.values():
        info=t['summary']
        if info['target']['input_sha256']!=GRID or info['gpu_peak_allocated']>18*2**30:
            raise ValueError("Wrong pilot")
        if [r['step'] for r in t['steps']]!=list(range(1,33)):
            raise ValueError("Incomplete pilot")
        warm.extend(t['steps'][1:])
        inference.append(info['inference_s'])
    cpu=statistics.mean(r['sampling_ot_s'] for r in warm)
    gpu=statistics.mean(r['step_s']-r['sampling_ot_s'] for r in warm)
    if 2.35*cpu*3000+600>=CPU_WALL or 3*gpu*3000+34*max(inference)+240>=GPU_WALL:
        raise RuntimeError("Measured costs exceed the time guard")
    if PILOT_PROVISION+CPU_PROVISION+3*GPU_PROVISION>14:
        raise RuntimeError("Cost guard")
    return dict(cpu_seconds_per_update=cpu,gpu_seconds_per_update=gpu,
                gpu_s_per_seed=3000*gpu+17*max(inference)+90,
                cpu_s_per_seed=3000*cpu+300,
                estimate_main_compute=((3000*gpu+17*max(inference)+90)*RATE+
                                       (3000*cpu+300)*CPU_RATE)*3/3600,
                pilot_provision=PILOT_PROVISION,cpu_provision=CPU_PROVISION,
                gpu_provision_per_seed=GPU_PROVISION,
                total_provision=PILOT_PROVISION+CPU_PROVISION+3*GPU_PROVISION)


def stage_setup(stage,work,available,execute):
    import modal
    numbers=forecast()
    print("Measured guard",json.dumps(numbers,sort_keys=True),flush=True)
    if not 0<available<=14-PILOT_PROVISION:
        raise ValueError("Give a conservative remaining credit budget after pilots")
    cpu=stage=='pairs'
    owed=CPU_PROVISION+3*GPU_PROVISION if cpu else GPU_PROVISION*(3-SEEDS.index(int(stage)))
    credit=check_credit(owed,available)
    print("Active credits, rates and reserve checked. Maximum remaining provision",round(owed,6),flush=True)
    src=sha_sources()
    name=work/(stage+".json")
    if name.exists():
        raise FileExistsError("Refusing to repeat an existing stage")
    if not cpu:
        for earlier in ('pairs',*(str(k) for k in SEEDS[:SEEDS.index(int(stage))])):
            prior=json.loads((work/(earlier+'.json')).read_text())
            if not prior.get("completed") or prior['sources']!=src:
                raise RuntimeError("Incomplete or changed matching/training pass")
    if not execute:
        print("No worker requested")
        return
    grid=(ROOT/'data/milano_grid_corrected.npy').read_bytes()
    if sha(grid)!=GRID:
        raise RuntimeError("Unknown data")
    cache=work/'coupling'
    outputs=work/'outputs'
    for d in (cache,outputs):
        d.mkdir(mode=0o700,exist_ok=True,parents=True)
    deps=(ROOT/'gpu.lock').read_text().strip().splitlines()
    image=modal.Image.debian_slim(python_version='3.12').pip_install(deps).env(
        dict(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',BLIS_NUM_THREADS='1',
             NUMEXPR_NUM_THREADS='1',CUBLAS_WORKSPACE_CONFIG=':4096:8',PYTHONDONTWRITEBYTECODE='1'))
    for f in FILES:
        image=image.add_local_file(ROOT/'src'/f,'/root/study/'+f)
    app=modal.App('milano-study-'+stage,include_source=False)
    receipt=dict(stage=stage,begin=time.time(),completed=False,input_sha=sha(grid),
                 provision=CPU_PROVISION if cpu else GPU_PROVISION,
                 sources=src,preflight=credit,calls=[],hashes={})
    with name.open('x') as fh:
        json.dump(receipt,fh,indent=2)

    def save():
        tmp=name.with_suffix('.partial')
        tmp.write_text(json.dumps(receipt,indent=2))
        tmp.replace(name)

    def persist(folder,filename,body):
        if Path(filename).name!=filename or filename.startswith('.') or len(body)>32*1024**2:
            raise ValueError("Invalid payload")
        path=folder/filename
        with path.open("xb") as fh:
            fh.write(body)
        receipt['hashes'][filename]=sha(body)
        save()

    if cpu:
        @app.function(image=image,serialized=True,cpu=(.5,1),memory=(1536,4096),
                      min_containers=0,max_containers=3,scaledown_window=5,retries=0,
                      timeout=1800,startup_timeout=START)
        def worker(data,seed,start,stop,deadline):
            import sys,time
            if time.time()>deadline:
                raise TimeoutError("Expired batch")
            sys.path.insert(0,'/root/study')
            from milano import read_grid,make_target
            from coupling_cache import compute
            return compute(make_target(read_grid(data)),seed,start,stop,deadline)
    else:
        @app.function(image=image,serialized=True,cpu=(1,2),memory=(4096,8192),gpu='L4',
                      min_containers=0,max_containers=1,scaledown_window=2,retries=0,
                      timeout=GPU_WALL,startup_timeout=START,single_use_containers=True)
        def worker(data,label,bank,deadline):
            import sys,time
            if time.time()>deadline:
                raise TimeoutError("Expired training call")
            sys.path.insert(0,'/root/study')
            from experiment import run_stage
            return run_stage(data,label,'cuda',deadline=deadline,blocks=bank)

    pending=[]
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(SETUP)
    try:
        with modal.enable_output(),app.run(detach=False):
            receipt.update(app=app.app_id,ready=time.time())
            save()
            wall=(CPU_WALL if cpu else GPU_WALL)+START
            stop_at=time.time()+wall
            signal.alarm(wall+EXIT)
            try:
                if cpu:
                    for start in range(0,3000,WIDTH):
                        end=start+WIDTH
                        if stop_at-time.time()<max(120,WIDTH*numbers["cpu_seconds_per_update"]):
                            raise TimeoutError("Insufficient allowance for another batch")
                        for seed in SEEDS:
                            c=worker.spawn(grid,seed,start,end,stop_at)
                            pending.append((c,seed))
                            receipt['calls'].append(dict(seed=seed,start=start,stop=end,at=time.time(),call=c.object_id))
                            save()
                        for c,seed in pending:
                            blob=c.get(timeout=max(2,min(stop_at-time.time(),1800+START)))
                            persist(cache,f'block-{seed}-{start:04d}.npz',blob)
                            print('RECEIVED',seed,start,end,len(blob),sha(blob),flush=True)
                        pending.clear()
                        if start in (0,1000,2000):
                            check_credit(owed,available)
                else:
                    ref=json.loads((work/'pairs.json').read_text())
                    banks=[]
                    for start in range(0,3000,WIDTH):
                        f=f'block-{stage}-{start:04d}.npz'
                        blob=(cache/f).read_bytes()
                        if sha(blob)!=ref['hashes'][f]:
                            raise ValueError('Bank digest mismatch')
                        banks.append(blob)
                    c=worker.spawn(grid,stage,banks,stop_at)
                    pending.append((c,stage))
                    receipt['calls'].append(dict(seed=int(stage),at=time.time(),call=c.object_id))
                    save()
                    bundle=c.get(timeout=wall)
                    pending.clear()
                    report=json.loads(bundle[f'run-{stage}.json'])
                    if (report['target']['input_sha256']!=GRID or report['stage']!=stage or
                        report["cached_assignment_check"]["verified_batches"]!=3000):
                        raise ValueError('Incomplete run')
                    for key,body in bundle.items():
                        if key!=f'run-{stage}.json' and report['artifact_sha256'][key]!=sha(body):
                            raise ValueError("Output digest mismatch")
                        persist(outputs,key,body)
                receipt.update(returned=time.time(),completed=True)
                save()
            except BaseException:
                for c,_ in pending:
                    try:
                        c.cancel(terminate_containers=True)
                    except Exception as ex:
                        print("CANCEL",type(ex).__name__,flush=True)
                raise
    finally:
        signal.alarm(0)
        receipt['end']=time.time()
        save()
        print("STAGE",stage,"success",receipt['completed'],"wall",receipt['end']-receipt['begin'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument("stage",choices=('pairs','21','42','63'))
    parser.add_argument('--work',type=Path,required=True)
    parser.add_argument('--available',type=float,required=True)
    parser.add_argument('--execute',action='store_true')
    args=parser.parse_args()
    stage_setup(args.stage,args.work,args.available,args.execute)
