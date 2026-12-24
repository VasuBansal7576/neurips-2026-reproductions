"""Build a self-contained illustrated explanation from the checked outcomes."""
from pathlib import Path
import argparse,json
from grade import ROOT,APPS,STOPS,fetch,load,need
def build(small=False,tests=False):
    r=load(fetch(ROOT/'evidence/results.json'))
    supplement=load(fetch(ROOT/'evidence/supplement.json'))
    def short(row):
        need(row['approved']==10 and row['duplicates']==row['wrong']==0,'unexpected result')
        return dict(delivered=10-row['misses'],missed=row['misses'])
    records={(j['h'],j['app'],j['mode']):dict(needed=j['expected'],sent=(j['actual'] or [None])[0],log=j['log']) for j in r['jobs']}
    x=dict(counts=[[short(r['measured'][p][s]) for s in STOPS] for p in APPS],
        records=[[[records[i,p,s] for s in STOPS] for p in APPS] for i in range(16)],
        permutations=supplement['binary']['total']['histories'],prefixes=supplement['binary']['total']['prefixes'])
    foot='<footer><a href="README.md">Study and results</a><a href="PROOF.md">Proof</a><a href="evidence/results.json">Receipts</a><a href="../index.html">First restart study</a></footer>'
    source=(ROOT/'interactive.in').read_text()
    qa=(ROOT/'check-ui.js').read_text() if tests else ''
    return source.replace('@@DATA@@',json.dumps(x,separators=(',',':')).replace('<','\\u003c')).replace('@@FOOT@@','' if small else foot).replace('@@QA@@',qa)
if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--review',action='store_true')
    a.add_argument('--check',action='store_true')
    opts=a.parse_args()
    dest=ROOT/'index.html'
    if opts.check:need(fetch(dest)==build().encode(),'view changed')
    else:dest.write_text(build())
    if opts.review:
        out=ROOT/'../local/wake-ui'
        out.mkdir(parents=True,exist_ok=True)
        for name,t in [('inline',False),('checked',True)]: (out/(name+'.html')).write_text(build(True,t))
