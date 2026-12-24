"""Portable private worker. The rerun in run.py is local and has no Modal dependency."""
from __future__ import annotations
from pathlib import Path
import hashlib,json,zlib

HERE=Path(__file__).resolve().parent
LOCK='1a1a9aceac9c92464b8e5ca7543c37101d3386db6f589cbcda07ae2cd43a3f28'
CONTROL='7ee806256f6f2234bd3df1d073d4a9bcaec2686ef73a3d9801f28f29e0e08c97'
SOURCE='737cfaa6d3f49c71d3678dec289c6025cc1d314225a4a3d0d2291acd7df4cf63'
HARD=1740
STARTUP=180
PROVISION='0.63943000'


def need(ok,msg):
    if not ok: raise ValueError(msg)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def bundle(root):
    original=root/'protocol/runner.sha256'
    need(sha(original.read_bytes())==SOURCE,'original code manifest')
    files={name:pin for pin,name in [line.split('  ') for line in original.read_text().splitlines()]}
    files.update({'controls/compute/'+name:pin for name,pin in (
        ('gpu.lock',LOCK),('acquire.py','0fe38ba0cc89e20f06ba217fa8311fc37478bb8987a7ca198ebaeba557e67580'),
        ('inputs.json','843ebc77e4f0f24faad63a664678cde8bb97c130674e221d32aa7cd2c9c56795'))})
    text={}
    for path,expected in files.items():
        file=root/path
        need(file.is_file() and not file.is_symlink() and sha(file.read_bytes())==expected,'source '+path)
        text[path]=file.read_text()
    for path in ('window.py','run.py','original.json'):
        raw=HERE/path
        need(raw.is_file() and not raw.is_symlink(),'new source')
        text['monitor/refit/'+path]=raw.read_text()
    need(sha(text['monitor/refit/original.json'].encode())==CONTROL,'original draw history')
    content=json.dumps(text,sort_keys=True,separators=(',',':')).encode()
    need(len(text)==26 and len(content)<390000,'transport size')
    return zlib.compress(content),sha(content),{k:sha(v.encode()) for k,v in text.items()}


def isolated():
    def invoke(blob,pin,expiry,diagnostic=False):
        from pathlib import Path
        import sys,time,hashlib,json,io,os,re,tempfile,zlib
        start=time.monotonic()
        limit=start+min(1695.,expiry-time.time()-30.)
        os.umask(0o077)
        os.environ.update(OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',MKL_NUM_THREADS='1',
                         BLIS_NUM_THREADS='1',NUMEXPR_NUM_THREADS='1',CUBLAS_WORKSPACE_CONFIG=':4096:8',
                         PYTHONDONTWRITEBYTECODE='1')
        stream=io.StringIO()
        def out(*args):
            print(*args,file=stream)
            print(*args,flush=True)
        def guard():
            if time.monotonic()>=limit:raise TimeoutError('stage timeout')
        files={}
        status='interrupted'
        with tempfile.TemporaryDirectory() as d:
            root=Path(d).resolve()
            b=zlib.decompress(blob)
            if len(b)>390000 or hashlib.sha256(b).hexdigest()!=pin:
                raise ValueError('source commitment')
            for key,txt in json.loads(b).items():
                if not re.fullmatch(r'(hns|protocol|controls/compute|monitor/refit)/[a-zA-Z0-9_]+[.](json|lock|csv|py)',key):
                    raise ValueError('source path')
                p=root/key
                p.parent.mkdir(parents=True,exist_ok=True)
                with p.open('x') as f:f.write(txt)
            mod=root/'monitor/refit'
            sys.path[:0]=[str(mod),str(root),str(root/'controls/compute')]
            path=root/'input.npz'
            dst=root/'outputs'
            try:
                import acquire,run,hns,window
                for item,where in ((acquire,root/'controls/compute'),(run,mod),(window,mod),(hns,root/'hns')):
                    if Path(item.__file__).resolve().parent!=where:raise ValueError('source origin')
                guard()
                run.anchors()
                if diagnostic:
                    import numpy as np
                    from hns import fixture
                    np.savez(path,**fixture.fixture())
                else:
                    if limit-time.monotonic()<840:raise TimeoutError('expired before fetch')
                    run.check_runtime(run.training.configure('cuda'))
                    acquire.fetch('base',path,guard)
                out('source_ready',round(time.monotonic()-start,3))
                if not diagnostic and limit-time.monotonic()<800:raise TimeoutError('expired after ingest')
                state=run.run(path,dst,'cpu' if diagnostic else 'cuda',limit,
                              synthetic=diagnostic,provider=not diagnostic,emit=out)
                status=state['status']
            except Exception as exc:
                # No upstream URL, headers or identity fields in the log.
                import traceback
                out('stopped',type(exc).__name__,[(Path(x.filename).name,x.lineno) for x in traceback.extract_tb(exc.__traceback__)])
            if (dst/'run.json').exists():
                files['run.json']=(dst/'run.json').read_bytes()
                for name in json.loads(files['run.json'])['fits']:
                    if not re.fullmatch('(cycle|replace)-(current|past)-p[0-2]',name):
                        raise ValueError('unexpected arm')
                    for artifact in ('epochs.jsonl.gz','scores.jsonl.gz'):
                        rel=name+'/'+artifact
                        if (dst/rel).is_symlink():raise ValueError('nonregular file')
                        files[rel]=(dst/rel).read_bytes()
            out('transport',status,round(time.monotonic()-start,3))
            files['worker.log']=stream.getvalue().encode()
            if sum(map(len,files.values()))>12000000:raise ValueError('return limit')
            return status,files,time.monotonic()-start
    return invoke


def unpack(result,diag):
    import gzip
    status,files,elapsed=result
    need(0<elapsed<1740 and status in ('complete','complete_cycle','interrupted'),'status')
    need(isinstance(files,dict) and sum(map(len,files.values()))<=12000000,'transport cap')
    expected={'worker.log'}
    if 'run.json' in files:
        info=json.loads(files['run.json'])
        expected.add('run.json')
        need(info['synthetic'] is diag and info['provider'] is not diag,'fixture isolation')
        order=[f'{r}-{c}-p{s}' for r in ('cycle','replace') for s in range(3) for c in ('current','past')]
        count=len(info['fits'])
        need(set(info['fits'])==set(order[:count]),'fit sequence')
        if status!='interrupted':
            need(info['status']==status and count==(12 if status=='complete' else 6),'completion')
        for name,row in info['fits'].items():
            for part,k,n in [('epochs','epoch_log',2 if diag else 300),('scores','predictions',290)]:
                rel=name+'/'+part+'.jsonl.gz'
                expected.add(rel)
                need(sha(files[rel])==row[k] and len(gzip.decompress(files[rel]).splitlines())==n,'output bytes')
    else:need(status=='interrupted','missing evidence')
    need(set(files)==expected,'return path')
    return files
