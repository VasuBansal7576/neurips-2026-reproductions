"""Optional credit-only private runner. Dry by default. A unique record prevents double use."""
from pathlib import Path
import argparse,datetime,hashlib,json,math,os,re,signal,sys,time
from decimal import Decimal,ROUND_CEILING
HERE=Path(__file__).resolve().parent
CAP=Decimal('5.00')
HOURLY=Decimal('0.9626') # L4 + <=2 physical cores + <=16 GiB
EXTRA=Decimal('0.12') # transfer and safety reserve per invocation
SETUP,START,EXIT=540,240,120
LIMITS={'gpu_hour_cost_l4':.74,'cpu_hour_cost':.0473,'mem_gib_hour_cost':.008,'egress_gib_cost':.04}
def sha(b):return hashlib.sha256(b).hexdigest()
def require(b,note):
    if not b:raise ValueError(note)
def encode(o):return (json.dumps(o,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def provision(runtime):
    seconds=math.ceil((runtime+SETUP+START+EXIT)/60)*60
    billed=(HOURLY*seconds/3600).quantize(Decimal('.01'),rounding=ROUND_CEILING)
    return billed+EXTRA
def check_credit(need):
    from modal import Workspace
    bill=Workspace.from_context().billing
    s=bill.summary();rates=bill.rates()
    require(all(0<=float(rates[k])<=cap for k,cap in LIMITS.items()),'hourly rates changed')
    used=-float(s.adjustments['Credits'])
    require(float(s.billed_cost)==float(s.adjustments['Plan Cost'])==0 and
            0<used<=30-float(need)-3,'need fresh zero-bill active-credit headroom')
    return dict(checked_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),already_applied=used,
                billed=float(s.billed_cost),metered=float(s.metered_cost),rates={k:float(rates[k]) for k in LIMITS})
def sources(study):
    files={'protocol/'+n:study/'protocol'/n for n in ('primary.json','splits.csv')}
    for item in sorted((study/'hns').iterdir()):
        if item.name=='__pycache__':continue
        require(re.fullmatch('[a-zA-Z0-9_]+[.](py|json)',item.name),'review study file')
        files['hns/'+item.name]=item
    for name in ['worker.py','acquire.py','inputs.json','gpu.lock']:
        files['transport/'+name]=HERE/name
    require('hns/__main__.py' in files and all(f.is_file() and not f.is_symlink() and f.stat().st_size<220000 for f in files.values()),'review source code')
    return files,{k:sha(p.read_bytes()) for k,p in files.items()}
def validate(schedule):
    require(set(schedule)=={'name','runtime','slots','pool_audit','source_sha256'},'schedule fields')
    require(type(schedule['pool_audit'])==bool,'audit flag')
    name=schedule['name'];slots=schedule['slots'];runtime=schedule['runtime']
    require(re.fullmatch('[a-z][a-z0-9-]{0,21}',name) and type(runtime)==int and 120<=runtime<=13000,'invalid run')
    require(0<=len(slots)<=12 and bool(slots)==(name!='pilot'),'schedule')
    if name=='pilot':
        require(runtime==720 and not schedule['pool_audit'] and provision(runtime)<=Decimal('.60'),'pilot cap')
    seen=set()
    for v in slots:
        require(set(v)=={'arm','partition'} and v['arm'] in ('primary','uniform','shared4','safe-last') and
                v['partition'] in ('all',0,1,2),'unplanned study')
        for part in (range(3) if v['partition']=='all' else [v['partition']]):
            key=(v['arm'],part)
            require(key not in seen,'duplicate fit');seen.add(key)
    return seen
def reserve(folder,schedule):
    wanted=validate(schedule)
    receipts=[]
    for f in sorted(folder.glob('*/private.json')):
        rec=json.loads(f.read_text())
        require(rec.get('stage')==f.parent.name,'ambiguous history')
        require(rec['stage']!=schedule['name'],'refuse duplicate stage')
        require(rec.get('end') and rec.get('completed'),'review pending or incomplete prior attempt')
        require(not (wanted & validate(rec['schedule'])),'repeat training')
        receipts.append(rec)
    if schedule['name']=='pilot':require(not receipts,'pilot already attempted')
    else:require(any(r['stage']=='pilot' for r in receipts),'measured pilot required')
    return sum((Decimal(r['provision']) for r in receipts),Decimal('0'))
def clock_budget(sec,held):
    require(provision(sec)+held<=CAP,'over study cap')
    return dict(cap_usd=str(CAP),active_usd=str(CAP-held),prior_usd=str(held),reserve_usd=str(EXTRA),
                hourly_usd=str(HOURLY),quantum_s=60,timeout_s=sec+START+SETUP+EXIT,
                start_unix=int(time.time()),teardown_s=EXIT,prepaid_only=True)
def alarm(*_):raise TimeoutError('attached wall-clock guard')
def receive(raw,folder,schedule,code):
    manifest=json.loads(raw['transport/run.json'])
    require(manifest['schedule']==schedule and manifest['code']==code,'source or invocation mismatch')
    names=set(raw)-{'transport/run.json'}
    require(set(manifest['files'])==names and len(names)<850 and sum(map(len,raw.values()))<100<<20,'file set')
    for name,payload in raw.items():
        require(re.fullmatch('[a-zA-Z0-9_/.-]+',name) and not name.startswith('/') and
                not any(not x or x.startswith('.') or x=='_checkpoints' for x in name.split('/')) and
                name.endswith(('.csv','.json','.jsonl','.jsonl.gz','.txt','.md','.log','.sha256','.tsv')),'unexpected path')
        if name in names:require(manifest['files'][name]==dict(bytes=len(payload),sha256=sha(payload)),'different bytes')
    for name,payload in raw.items():
        file=folder/name;file.parent.mkdir(exist_ok=True,parents=True,mode=0o700)
        with file.open('xb') as fd:fd.write(payload)
    return manifest
def main(study,folder,schedule,execute):
    import modal
    os.umask(0o077)
    require(modal.__version__=='1.7.0','check Modal SDK version')
    stage=schedule['name'];sec=schedule['runtime']
    prior=reserve(folder,schedule);cost=provision(sec)
    require(prior+cost<=CAP and (not (folder/stage).exists()),'attempt exists or cap exhausted')
    files,code=sources(study)
    require(sha(encode(code))==schedule['source_sha256'],'review source changes before use')
    credit=check_credit(CAP-prior)
    print('Zero billed. Active rates and credits checked. Upper provision',str(cost),'including reserved overhead. Prior',str(prior),flush=True)
    if not execute:
        print('Dry only. No worker requested.');return
    dst=folder/stage;dst.mkdir(mode=0o700,parents=True)
    app=modal.App('monitor-probe-'+stage,include_source=False)
    image=modal.Image.debian_slim(python_version='3.12').pip_install((HERE/'gpu.lock').read_text().strip().splitlines())
    image=image.env(dict(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
                         BLIS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',CUBLAS_WORKSPACE_CONFIG=':4096:8',PYTHONDONTWRITEBYTECODE='1'))
    for name,file in files.items():image=image.add_local_file(file,'/root/study/'+name)
    @app.function(image=image,gpu='L4',cpu=(1,2),memory=(8192,16384),serialized=True,
                  min_containers=0,max_containers=1,retries=0,timeout=sec,startup_timeout=START,
                  single_use_containers=True,scaledown_window=2)
    def attached(plan,limit,pins,deadline):
        import sys,time
        if time.time()>=deadline:raise TimeoutError('expired before start')
        sys.path[0:0]=['/root/study','/root/study/transport']
        from worker import run
        return run(plan,limit,pins,min(deadline,time.time()+plan['runtime']))
    rec=dict(stage=stage,schedule=schedule,begin=time.time(),completed=False,sources=code,
             sdk=modal.__version__,preflight=credit,provision=str(cost),previous=str(prior))
    receipt=dst/'private.json'
    def save():
        p=dst/'temp.json';p.write_bytes(encode(rec));p.replace(receipt)
    limits=clock_budget(sec,prior)
    rec['guard']=limits
    save()
    signal.signal(signal.SIGALRM,alarm);signal.alarm(SETUP)
    try:
        with app.run(detach=False):
            ready=time.time()
            rec.update(app=app.app_id,ready=ready);save()
            signal.alarm(sec+START+EXIT)
            call=attached.spawn(schedule,limits,code,ready+START+sec)
            rec.update(call=call.object_id);save();print('Private single worker requested.',flush=True)
            try:result=call.get(timeout=sec+START+30)
            except BaseException:
                call.cancel(terminate_containers=True);raise
            rec.update(returned=time.time(),bytes=sum(map(len,result.values())))
            verified=receive(result,dst/'outputs',schedule,code)
            rec['response_sha256']=sha(result['transport/run.json'])
            rec['completed']=bool(verified['completed'])
            require(rec['completed'],'worker stopped, review returned evidence')
    finally:
        signal.alarm(0);rec['end']=time.time();save()
        print('Completed',rec['completed'],'wall seconds',round(rec['end']-rec['begin'],2),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--study',type=Path,required=True);p.add_argument('--work',type=Path,required=True)
    p.add_argument('--schedule',type=Path,required=True);p.add_argument('--execute',action='store_true')
    opts=p.parse_args();main(opts.study.resolve(),opts.work.resolve(),json.loads(opts.schedule.read_text()),opts.execute)
