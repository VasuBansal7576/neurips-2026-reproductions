"""Offline regrade. NumPy only. No path generator, original evaluator, SciPy, or PDF needed."""
from pathlib import Path
import argparse,hashlib,itertools,json,math,sys
import numpy as np
import small_check
import dashboard,print_check,subprocess
HERE=Path(__file__).resolve().parent
def must(q,w):
    if not q: raise ValueError(w)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def documents(k):return json.loads((HERE/k).read_bytes())
# Use a transition matrix to apply a separable Gaussian with symmetric boundary conditions.
def kernel(n=100):
    steps=np.arange(-6,7)
    support=np.exp(-steps**2/4.5)
    support/=sum(support)
    i=np.arange(n)[:,None]+steps
    i=np.where(i<0,-i-1,np.where(i>=n,2*n-i-1,i))
    w=np.zeros((n,n))
    np.add.at(w,(np.arange(n)[:,None],i),support)
    return w
K=kernel()
def blur(a):
    row=np.einsum('ij,jk->ik',K,a,optimize=False)
    return np.einsum('ij,kj->ik',row,K,optimize=False)
def discs(z):
    if z=='one':return np.array([[.19,.03]]),.10
    if z=='four':return .5*np.vstack((np.eye(2),-np.eye(2))),.20
    raise ValueError('invalid zone')
def distance(xy,centers):
    return np.hypot(*(xy[:,None,:]-centers).transpose(2,0,1)).min(axis=1)
def fields(root):
    sha=documents('question.lock')['sha256']
    paths=[root/'data'/k for k in ('milano_grid_corrected.npy','monthly-sums.npz')]
    for f in [HERE/'QUESTION.md',*paths,root/'src/score.py',root/'src/warp.py']:
        must(digest(f)==sha[f.name],'source changed '+f.name)
    with np.load(paths[1],allow_pickle=False) as f:
        all_activity=sum(np.sum(f[k],axis=0) for k in ('nov','dec')).reshape(100,100)/8784.
    x=np.arange(100)/49.5-1
    xy=np.stack(np.meshgrid(x,x),axis=-1).reshape(-1,2)
    expected={}
    for when,grid in [('nov',np.load(paths[0],allow_pickle=False)),('both',all_activity)]:
        positive=np.maximum(blur(grid),1.e-12)
        for mode in ('plain','one','four'):
            pmf=positive.copy()
            if mode!='plain':
                c,r=discs(mode)
                pmf[(distance(xy,c)<r).reshape(100,100)]=0
            expected[when+'_'+mode]=pmf/pmf.sum()
    return expected
def length(xy,centers,r):
    # Project each center onto a line, intersect the chord with the finite step.
    step=np.diff(xy,axis=0)
    width=np.hypot(*step.T)
    keep=width>0
    width=width[keep]
    ux,uy=(step[keep]/width[:,None]).T
    total=0.
    for center in centers:
        vx,vy=(center-xy[:-1][keep]).T
        middle=vx*ux+vy*uy
        side=vx*uy-vy*ux
        radius=np.sqrt(np.maximum(0.,r*r-side*side))
        total+=np.sum(np.maximum(0.,np.minimum(middle+radius,width)-np.maximum(0.,middle-radius)))
    return total
def geometry(xy,z):
    centers,r=discs(z)
    dist=distance(xy,centers)
    inside=(dist<=r)
    hits=int(np.count_nonzero(inside))
    entries=int(np.diff(inside.astype(int),prepend=0).clip(0).sum())
    return dict(hits=hits,entries=entries,dwell_s=hits*.1,depth=max(0.,float(r-np.min(dist))),
                inside_pct=hits/256.,length=length(xy,centers,r))
def audit(raw,rows,target):
    names=[when+'_'+method+'_'+str(seed) for when,method,seed in itertools.product(
          ('nov','both'),('one','four','plain'),(21,42,63))]
    must(set(raw)==set(names)|set(target),'route and grid inventory')
    for key,expect in target.items():
        a=raw[key]
        must(a.shape==(100,100) and a.dtype==np.float64 and np.isfinite(a).all(),'grid')
        must(np.allclose(a,expect,rtol=1e-12,atol=1e-18) and np.array_equal(a==0,expect==0),'target '+key)
    h={};g={}
    for key in names:
        xy=raw[key]
        must(xy.shape==(25600,2) and xy.dtype==np.float64 and np.isfinite(xy).all() and
             (np.hypot(*xy.T)<1.0000001).all(),'route '+key)
        # Values on the origin or an exact internal border belong to the upper bin.
        a=np.histogram2d(*((xy+1)/2).T,bins=100,range=((0.,1.),(0.,1.)))[0].T
        must(a.sum()==25600,'missing positions')
        h[key]=blur(a).ravel()
        for z in ('one','four'):
            if key.split('_')[1] in (z,'plain'):g[key,z]=geometry(xy,z)
    must(len(g)==24 and len(rows)==48,'evaluation cardinality')
    expected=set(itertools.product(('one','four'),('nov','both'),('plain','masked'),('plain','masked'),(21,42,63)))
    errors={}
    for row in rows:
        z,t,m,s,k=[row[q] for q in ('geometry','calendar','plan','score','seed')]
        expected.remove((z,t,m,s,k))
        name=t+'_'+(z if m=='masked' else 'plain')+'_'+str(k)
        pmf=target[t+'_'+(z if s=='masked' else 'plain')]
        must(row['path']==name,'route assignment')
        metrics=dict(g[name,z],rho=float(np.corrcoef(h[name],pmf.ravel())[0,1]))
        must(set(row)==set(metrics)|set('geometry calendar plan score seed path'.split()),'row fields')
        for key,value in metrics.items():
            err=float(abs(value-row[key]));errors[key]=max(errors.get(key,0.),err)
            must(math.isfinite(err) and err<=(0 if key in {'entries','hits'} else 1.e-10),key+' at '+name)
    must(not expected,'missing score')
    return errors
def check_manifest():
    m=HERE/'SHA256SUMS'
    paths={}
    for line in m.read_text().splitlines():
        key,name=line.split('  ',1)
        must(name not in paths and not Path(name).is_absolute() and '..' not in Path(name).parts and (Path(name).parent in (Path('.'),Path('power'))) and len(key)==64,'bad manifest')
        paths[name]=key
    pool=list(HERE.iterdir())+list((HERE/'power').iterdir())
    actual={s.relative_to(HERE).as_posix():digest(s) for s in pool if s.is_file() and s!=m}
    must(paths==actual and not any(s.is_symlink() or (s.is_dir() and s.name not in ('power','__pycache__','.cache')) for s in pool),'manifest mismatch')
def main(root,release):
    if release:check_manifest()
    targets=fields(root)
    with np.load(HERE/'routes.npz',allow_pickle=False) as raw:
        errors=audit(raw,documents('observations.json'),targets)
    print('PASS six targets and 18 paths. Maximum absolute errors for 48 regrades',errors)
    small_check.verify()
    must((HERE/'index.html').read_text()==dashboard.make(),'chart differs from primary observations')
    must(print_check.check()==documents('printing.json'),'printed counts')
    must(digest(root/'results/figure-check.json')==digest(HERE/'single-region.json'),'source raster report')
    print('PASS displayed coordinates, original point classifications, printing check and metrics.',flush=True)
    subprocess.run([sys.executable,'-B',str(HERE/'power/compare.py'),'--root',str(root.resolve())],check=True)
    subprocess.run([sys.executable,'-B','-S',str(HERE/'power/show.py')],check=True)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--development',action='store_true',help='Only during construction, before SHA256SUMS exists')
    args=p.parse_args()
    main(args.root,not args.development)
