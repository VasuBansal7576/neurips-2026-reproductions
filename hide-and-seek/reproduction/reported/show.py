"""Render a private, offline, dependency-free comparison of the two arguments."""
import argparse
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path
import json
from clock import sources,HERE,need,write_or_check
from proof import rows,verify_all

def values():
    verify_all(HERE)
    _,_,methods=sources()
    curves=rows(HERE,'frontier.csv')
    table={}
    for r in curves:
        if r['policy']=='OpenVLA':
            table[int(r['action']),r['sd_divisor']]=r
    grid=[]
    for j in range(1,521):
        a,b=table[j,'n'],table[j,'n-1']
        grid.append([int(a['fp_high']),int(b['fp_high']),int(a['no_sd_fp_high']),int(a['no_sd_fn_high'])])
    lead=defaultdict(dict)
    for r in rows(HERE,'summary.csv'):
        d=r['detector']
        role=r['role']
        lead[role][d]={'lower':float(r['lead_per_hit_min']),'curve':[]}
    for x in rows(HERE,'warning.csv'):
        lead[x['role']][x['detector']]['curve'].append(float(F(x['exact'])))
    return dict(grid=grid,methods=methods,lead=lead)

def render(standalone=True):
    tmp=(HERE/'view.txt').read_text(encoding='utf-8')
    s=json.dumps(values(),default=float,allow_nan=False,separators=(',',':'))
    need('<' not in s and tmp.count('__FACTS__')==1,'chart data')
    return tmp.replace('__FACTS__',s).replace('__LOCAL__',
               'body{padding:clamp(12px,3vw,30px)}main{padding-bottom:10px}' if standalone else '')

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--write',action='store_true')
    write_or_check({'index.html':render()},ap.parse_args().write)
    print('PASS chart built from verified counts, rounding bounds and Table 1.')
