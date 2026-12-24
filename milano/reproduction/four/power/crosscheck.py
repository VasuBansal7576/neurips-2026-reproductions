"""Optional run against the pinned software. The offline verifier only needs the saved numeric responses."""
from pathlib import Path
import json,sys,math,argparse,hashlib,itertools
import numpy as np
import compare
from bound import need,HERE

def source(repo):
    pinned=compare.read('plan.lock')['source']
    for name,sha in pinned.items():
        p=repo/name
        need(p.is_file() and not p.is_symlink() and compare.digest(p)==sha,'changed source '+name)
    for d in ('evaluation','ergodic_cfm','ergodic_cfm/baselines'):
        need(not (repo/d/'__init__.py').exists(),'unexpected initializer')
    sys.path.insert(0,str(repo))
    from evaluation.eval_fair import kinematics_and_energy,HEADLINE_COLUMNS
    need(HEADLINE_COLUMNS[3][0]=='P_mean_W','headline definition')
    for name in ['evaluation.eval_fair','ergodic_cfm.fair_comparison','ergodic_cfm.baselines.milano_baselines','evaluation.eval_nofly']:
        need(Path(sys.modules[name].__file__).resolve()==repo/(name.replace('.','/')+'.py'),'module path')
    return kinematics_and_energy
def run(root,repo):
    fun=source(repo)
    out=[]
    for k,s,p,t in compare.paths(root):
        values=fun(p,t,200.,v_clip=(.01,100.),v_clip_realistic=30.)
        keep={label:float(v) for label,v in values.items() if label in
              {'P_mean_W','P_mean_W_realistic','P_mean_W_realizable','E_total_kJ','E_total_kJ_realistic',
               'E_realizable_kJ','E_per_metre_J','E_per_metre_J_realistic','E_per_metre_J_realizable',
               'T_total_s','T_realizable_s','realizable_time_factor','frac_v_over_realistic_cap'}}
        need(len(keep)==13,'observables')
        out.append(dict(path=k,seed=s,reference=keep))
    return out
def confirm(rows,observations):
    sampled={(r['path'],r['seed'],r['clock']):r for r in rows if r['equation']=='release' and r['scale']==200}
    need(len(sampled)==63 and len(observations)==21,'reference inventory')
    worst={};n=0
    for record in observations:
        stored=record['reference']
        for c,tail in zip(compare.RULES,('','_realistic','_realizable')):
            row=sampled.pop((record['path'],record['seed'],c))
            extra=c=='retime30'
            for k,v in [('power',stored['P_mean_W'+tail]),
                        ('energy',stored['E_realizable_kJ' if extra else 'E_total_kJ'+tail]),
                        ('per_distance',stored['E_per_metre_J'+tail]),
                        ('seconds',stored['T_realizable_s' if extra else 'T_total_s']),
                        ('over_pct',100*stored['frac_v_over_realistic_cap']),
                        ('extension',stored['realizable_time_factor'] if extra else 1.)]:
                gap=abs(row[k]-v)
                need(math.isclose(row[k],v,abs_tol=1e-10,rel_tol=1e-12),'reference '+k)
                worst[k]=max(worst.get(k,0.),gap)
                n+=1
    need(not sampled,'incomplete coverage')
    print('PASS',n,'reference checks, max |error|',worst)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('repo',type=Path)
    ap.add_argument('--root',type=Path,default=HERE.parent.parent)
    ap.add_argument('--create',action='store_true')
    args=ap.parse_args()
    out=run(args.root.resolve(),args.repo.resolve())
    if args.create:
        with (HERE/'author-summary.json').open('x') as h:json.dump(out,h,sort_keys=True,indent=2,allow_nan=False);h.write('\n')
    compare.comparable(out,compare.read('author-summary.json'))
    confirm(compare.read('per-seed.json'),out)
