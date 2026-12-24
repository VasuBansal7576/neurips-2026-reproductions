"""Private, single-use execution. Only numeric evidence and run telemetry leave the worker."""
from pathlib import Path
import hashlib,json,os,re,subprocess,sys,tempfile,time,traceback
from acquire import fetch,additional,manifest,require

def sha(blob):return hashlib.sha256(blob).hexdigest()
def encode(x):return (json.dumps(x,sort_keys=True,indent=2,allow_nan=False)+'\n').encode()
def collect(out):
    files={};total=0
    for p in sorted(out.rglob('*')):
        rel=p.relative_to(out)
        if '_checkpoints' in rel.parts or p.is_dir():continue
        if rel.as_posix()=='_logs/.runner.lock' and p.stat().st_size==0:continue
        require(not p.is_symlink() and re.fullmatch(r'[a-zA-Z0-9_/.-]+',rel.as_posix()) and
                all(not q.startswith('.') for q in rel.parts),'untrusted output path')
        require(p.name.endswith(('.json','.jsonl','.jsonl.gz','.csv','.tsv','.txt','.log','.md','.sha256')), 'unexpected evidence extension '+p.suffix)
        require(p.stat().st_size<=12<<20,'unexpected file size')
        content=p.read_bytes();total+=len(content)
        require(total<=96<<20 and len(files)<800,'evidence transfer budget')
        files[rel.as_posix()]=content
    return files
def run(schedule,budget,source,absolute_end):
    from hns.budget import quote
    from hns.data import mapped
    top=Path(__file__).resolve().parent.parent
    for f,d in source.items():
        require(sha((top/f).read_bytes())==d,'source mismatch '+f)
    times=dict(start=time.time(),budget=budget,quote=quote(budget),commands=[],inputs={},code=source,schedule=schedule)
    streams={}
    def room():return absolute_end-time.time()
    def check():
        if room()<55:raise TimeoutError('approaching hard timeout')
    def execute(action,arm='primary',part='all',alt=None):
        check()
        cmd=[sys.executable,'-u','-B','-m','hns',action,'--data',str(path),'--out',str(out),'--device','cuda','--budget',str(limit),
            '--wall-seconds',str(int(room()-42)),'--arm',arm,'--partition',str(part)]
        if action=='smoke':cmd.extend(['--smoke-epochs','5'])
        if action=='run':cmd.extend(['--checkpoint-every','50','--log-every','25','--resume'])
        if alt:cmd.extend(['--safe-alt',str(directory/'last.npy'),'--safe-alt-sha256',alt])
        info=dict(action=action,arm=arm,partition=part,start=time.time())
        times['commands'].append(info)
        print('Beginning',action,arm,str(part),'remaining',int(room()),'s',flush=True)
        t=time.monotonic()
        job=subprocess.run(cmd,cwd=top,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=int(room()-30),check=False)
        captured=job.stdout
        require(len(captured)<4<<20,'command log bound')
        name=f'{action}-{arm}-{part}.log'
        streams['transport/'+name]=captured
        info.update(seconds=time.monotonic()-t,exit=job.returncode,log_sha256=sha(captured))
        print('Done',action,arm,job.returncode,round(info['seconds'],2),'s',flush=True)
        if job.returncode:raise RuntimeError('training command failed, see '+name)
    with tempfile.TemporaryDirectory(prefix='independent-') as folder:
        root=Path(folder);directory=root/'data';directory.mkdir()
        out=root/'outputs';out.mkdir()
        path=directory/'s7.npz';limit=root/'budget.json'
        limit.write_bytes(encode(budget))
        try:
            times['inputs']['base']=fetch('base',path,check)
            if schedule['name']=='pilot':
                execute('dry',part=0);execute('smoke',part=0)
                require((out/'_smoke/primary/p0/timing.json').is_file(),'missing pilot timing')
            else:
                base=mapped(path)
                if schedule['pool_audit']:
                    times['inputs']['hns']=additional('hns',directory,base,check)
                    print('Window input verified',flush=True)
                for slot in schedule['slots']:
                    arm=slot['arm'];part=slot['partition']
                    alt=None
                    if arm=='safe-last':
                        if 'last' not in times['inputs']:
                            times['inputs']['last']=additional('last',directory,base,check)
                        alt=times['inputs']['last']['index_check']['npy_sha256']
                    execute('run',arm,part,alt)
            times.update(completed=True)
        except Exception as exc:
            times.update(completed=False,error_type=type(exc).__name__,
                 diagnostic=str(exc)[:350] if type(exc) in (RuntimeError,ValueError,TimeoutError) and 'http' not in str(exc).lower() else None,
                 stack=[(Path(x.filename).name,x.lineno,x.name) for x in traceback.extract_tb(exc.__traceback__)])
        files=collect(out)
        files.update(streams)
        times.update(end=time.time(),files={n:dict(sha256=sha(blob),bytes=len(blob)) for n,blob in files.items()})
        require(sum(len(v) for v in files.values())<100*2**20,'output bound')
        files['transport/run.json']=encode(times)
        return files
