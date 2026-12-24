"""Optional coordinate comparison with a local copy of the pinned public reference."""
import argparse,tempfile
from paths import check,DISCS,HERE,need,SEEDS
from pathlib import Path
import sys,json,numpy as np
def run(repo,root):
    ref=repo/'ergodic_cfm'
    for a in [repo/'scripts/run_baselines_nfz_masked.sh',repo/'scripts/table1_eval.sh',
              ref/'baselines/milano_baselines.py',ref/'target_density.py']:
        check(a)
    for d in [ref,ref/'baselines']:
        need(not (d/'__init__.py').exists(),'Unexpected package initializer')
    sys.path.insert(0,str(repo))
    from ergodic_cfm.baselines.milano_baselines import NonUniformErgodic,MilanoRateMap
    check(root/'data/milano_grid_corrected.npy')
    check(root/'data/monthly-sums.npz')
    rows=[]
    with tempfile.TemporaryDirectory() as wd,np.load(HERE/'routes.npz',allow_pickle=False) as f:
        extra=Path(wd)/'full.npy'
        with np.load(root/'data/monthly-sums.npz',allow_pickle=False) as m:
            np.save(extra,(m['nov']+m['dec']).sum(0).reshape(100,100)/(144*61),allow_pickle=False)
        for dates,field in [('nov',root/'data/milano_grid_corrected.npy'),('both',extra)]:
            for layout,discs in dict(plain=(),**DISCS).items():
                d=[((x,y),r) for x,y,r in discs]
                planner=NonUniformErgodic(MilanoRateMap(field,nfz_discs=d))
                for seed in SEEDS:
                    ident=f'{dates}_{layout}_{seed}'
                    got=planner.generate(64,200,seed)
                    gap=float(np.abs(f[ident]-got).max())
                    need(gap<1.e-9,'coordinates failed '+ident)
                    rows.append(dict(path=ident,max_difference=gap))
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo',type=Path)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--save',action='store_true')
    a=p.parse_args();r=run(a.repo.resolve(),a.root.resolve())
    if a.save:
        with (HERE/'coordinate-check.json').open('x') as out:json.dump(r,out,indent=2,sort_keys=True);out.write('\n')
    print('PASS',len(r),'reference paths. Maximum absolute coordinate difference',max(q['max_difference'] for q in r))
