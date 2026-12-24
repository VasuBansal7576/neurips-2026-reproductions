"""Compact illustration of a post-hoc clock rule using only aggregate public evidence."""
from pathlib import Path
import argparse
import json
from deadline import commitment,read,summaries,HERE,TRIGGERS,MODELS,ROLES
from balance import NAMES

def render(root,inline=False):
    commitment()
    rows=summaries(root,read(root/'deadline_edits.csv'))
    d={}
    for r in rows:
        out=d.setdefault(r['role'],{}).setdefault(r['method'],{})
        for mode in ('','new_'):
            k='original' if not mode else str(r['trigger'])
            v=[r[mode+f] for f in ('bACC','wACC','TWA','recall100')]
            if k in out and out[k]!=v:raise ValueError('baseline')
            out[k]=v
    for group in d.values():
        if set(group)!=set(MODELS):raise ValueError('methods')
        for v in group.values():
            if v['520'][2:]!=v['original'][2:]:raise ValueError('terminal invariance')
    ordered={'safe_mlp':NAMES['safe_mlp'],**NAMES}
    foot='<footer><a href="DEADLINE.md">Exact argument</a> · <a href="results/deadline_means.csv">Measurements</a> · <a href="README.md">Verification</a></footer>'
    return (HERE/'deadline.template').read_text().replace('@@DATA@@',json.dumps(d,allow_nan=False,separators=(',',':'))).replace('@@NAMES@@',json.dumps(ordered,ensure_ascii=False)).replace('@@LINKS@@','' if inline else foot)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=HERE/'results')
    p.add_argument('--target',type=Path,default=HERE/'deadline.html')
    p.add_argument('--inline',action='store_true')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    result=render(a.folder,a.inline)
    if a.write:
        with a.target.open('x') as f:f.write(result)
    if a.target.read_text()!=result:raise ValueError('stale page')
    print('Verified deadline demonstration.')
