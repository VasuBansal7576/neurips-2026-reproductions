"""Offline evidence replay by default. Full training requires the allowlisted Git source objects."""
from pathlib import Path
import argparse,sys,os,json,subprocess
from acquire import fetch,verify,HERE
for var in 'OPENBLAS_NUM_THREADS OMP_NUM_THREADS MKL_NUM_THREADS VECLIB_MAXIMUM_THREADS'.split():os.environ[var]='1'
os.environ.update(CUDA_VISIBLE_DEVICES='',PYTHONDONTWRITEBYTECODE='1')
for var in list(os.environ):
    if var.startswith('AL_'):del os.environ[var]
def call(file,*args):
    subprocess.run([sys.executable,'-Bu',str(HERE/file),*map(str,args)],check=True)
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--cache',type=Path,default=HERE/'.local')
    p.add_argument('--fetch',action='store_true',help='Populate external input cache from public Git history')
    p.add_argument('--full',action='store_true',help='Run all five rounds and both evaluations')
    p.add_argument('--smoke',action='store_true',help='One epoch per arm for a wiring test')
    p.add_argument('--fail',action='store_true',help='Inject a duplicate training ID into an in-memory trace')
    args=p.parse_args()
    root=args.cache.resolve()
    if args.fetch:fetch(root)
    if args.full or args.smoke:
        verify(root)
        target=root/('smoke-report' if args.smoke else 'report')
        (target/'results').mkdir(parents=True,exist_ok=True)
        call('source_audit.py',root,target/'results/source.json')
        call('train.py',root/'source',root/('smoke' if args.smoke else 'run'),*(['--smoke'] if args.smoke else []))
        if args.smoke:
            assert len(list((root/'smoke').glob('*.done')))==8
            print('Wiring check only. No scientific result.')
            return
        call('evaluate.py',root,target)
    elif args.fetch:return
    else:target=HERE
    call('report.py',target,*(['--fail'] if args.fail else []))
if __name__=='__main__':main()
