"""Small numerical and deliberate-corruption tests for the supplemental checks."""
import argparse,hashlib,json,sys,math,itertools
from pathlib import Path
import numpy as np
import verify_maps as vm,small_check as small
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'power'))
import compare, bound
from crosscheck import confirm

def reject(fun,*args):
    try:fun(*args)
    except (ValueError,KeyError,AssertionError):return
    raise AssertionError('corruption accepted')
def main(base):
    need=vm.must
    need(abs(vm.length(np.array([[-1.,0.],[1.,0.]]),np.array([[0.,0.]]),.2)-.4)<1.e-14,'circle crossing')
    need(vm.length(np.array([[1.,1.],[1.,1.],[0.,1.]]),np.array([[0.,0.]]),.2)==0,'no crossing')
    a=np.array([[.19,.03],[.19,.03],[.5,.1],[.19,.03]])
    need(vm.geometry(a,'one')['entries']==2,'count initial and reentry')
    # Independent direct version of Eq. 6 vs reciprocal form.
    for v in [.01,.5,1.,4.03,17.,30.,100.]:
        b=79.86*(1+3*v*v/14400)+.5*.6*1.225*.05*.503*v**3
        q=v**2/(2*4.03**2)
        cited=b+88.63*math.sqrt(math.sqrt(1+q*q)-q)
        released=b+88.63*math.sqrt(1+q*q-q)
        need(math.isclose(compare.power(v,'equation6'),cited,abs_tol=1e-8),'nested root')
        need(math.isclose(compare.power(v,'release'),released,abs_tol=1e-8),'single root')
    # Equal paths with 10 m and 60 m segments at one second per segment.
    sample=list(compare.score('constructed',0,np.array([[0.,0.],[.1,0.],[.7,0.]]),np.array([0.,1.,2.]),100))
    for eq in compare.EQUATIONS:
        rows=[p for p in sample if p['equation']==eq]
        p,q,h=[compare.power(v,eq) for v in [10.,30.,60.]]
        expect=[(p+h)/2,(p+q)/2,(p+2*q)/3]
        for a,reading,sec in zip(rows,expect,[2.,2.,3.]):
            need(abs(a['power']-reading)<1e-9 and a['seconds']==sec,'weighted power')
    grid=vm.fields(base)
    with np.load(ROOT/'routes.npz',allow_pickle=False) as f:
        raw={name:f[name] for name in f.files}
    for name in ['nov_plain','nov_four_63']:
        changed=raw[name].copy();changed.flat[0]+=.035
        reject(vm.audit,raw|{name:changed},vm.documents('observations.json'),grid)
    for field in ['rho','inside_pct','hits','entries','length','dwell_s','depth']:
        rows=vm.documents('observations.json')
        rows[0][field]+=.01
        reject(vm.audit,raw,rows,grid)
    rows=vm.documents('observations.json')
    rows.pop()
    reject(small.score,rows,vm.documents('claims.json'))
    observations=compare.read('author-summary.json')
    for field in ('power','over_pct','energy','seconds','extension','per_distance'):
        rows=compare.read('per-seed.json')
        p=next(t for t in rows if t['scale']==200 and t['clock']=='retime30' and t['equation']=='release')
        p[field]+=1
        reject(confirm,rows,observations)
    print('PASS geometric controls, literal power equations, weighted duration and 16 corruptions rejected.')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--root',type=Path,default=ROOT.parent);args=ap.parse_args()
    main(args.root)
