"""End-to-end dry run. No network, GPU or original cache."""
import sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE),str(HERE.parents[1])]
import numpy as np
from hns import fixture,persist,training,spec
from run import run,anchors,gate,check_runtime
from window import Detector,need
import torch

def reject(fn,*args,**kwargs):
    try:fn(*args,**kwargs)
    except (ValueError,FileExistsError,TimeoutError):return
    raise AssertionError('invalid run accepted')


def main():
    training.configure('cpu')
    ref=anchors()
    for seed in range(3):
        torch.manual_seed(seed)
        m=Detector(4096,spec.spec('hide_seek'),'past')
        need(persist.model_digest(m)==ref[str(seed)]['initial'],'original CPU state')
        del m
    reject(gate,[1]*4)
    reject(gate,[1]*5+[float('nan')])
    reject(check_runtime,training.configure('cpu'))
    need(abs(gate([100]*6)-690)<1e-10,'timing gate')
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        p=d/'fake.npz'
        np.savez(p,**fixture.fixture())
        collect=[]
        def execute(k,**kw):
            return run(p,d/k,'cpu',synthetic=True,emit=lambda *x:collect.append(x),**kw)
        reject(execute,'expired',deadline=time.monotonic()-1)
        reject(execute,'remote',provider=True)
        reject(run,p,d/'fake','cpu')
        a=execute('first')
        need(a['synthetic'] and a['status']=='complete' and len(a['fits'])==12,'synthetic')
        with patch('run.gate',return_value=1e9):
            b=execute('second',deadline=time.monotonic()+600.)
        need(b['status']=='complete_cycle' and len(b['fits'])==6,'gate')
        for name,v in b['fits'].items():
            need(all(v[k]==a['fits'][name][k] for k in ('model','predictions','initial','draws')),'replay')
        reject(execute,'first')
        print('3 original CPU starts. 12 synthetic fits, 6 matched reruns. Timing gate and six failure paths passed.')
if __name__=='__main__':main()
