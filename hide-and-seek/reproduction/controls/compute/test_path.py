"""Offline exercise of the actual CLI and both return filters on tiny synthetic inputs."""
from pathlib import Path
from tempfile import TemporaryDirectory
import subprocess,sys,os,json,time
import submit,worker
from unittest.mock import patch
from decimal import Decimal
study=Path(os.getenv('STUDY',str(Path(__file__).resolve().parents[2]))).resolve()
with TemporaryDirectory() as tmp:
    output=Path(tmp)
    plan={'name':'pilot','runtime':720,'slots':[],'pool_audit':False,'source_sha256':'a'*64}
    orig=subprocess.run
    def small(cmd,**kw):
        cmd[cmd.index('cuda')]='cpu'
        cmd.append('--fixture')
        kw['cwd']=study
        return orig(cmd,**kw)
    def fixture(channel,dst,check):
        orig([sys.executable,'-B','-m','hns','fixture','--data',str(dst)],cwd=study,check=True)
        return dict(synthetic=True)
    with patch.object(worker,'fetch',side_effect=fixture),patch.object(worker.subprocess,'run',side_effect=small):
        r=worker.run(plan,submit.clock_budget(720,Decimal(0)),{},time.time()+360)
        meta=submit.receive(r,output/'results',plan,{})
        if not meta['completed']:
            print(meta.get('diagnostic'))
            for name,raw in r.items():
                if name.endswith('.log'):print(raw[-400:])
            raise ValueError('broken CLI transport')
        print('dry, smoke',len(r),'files. No accelerator or remote computation.')
