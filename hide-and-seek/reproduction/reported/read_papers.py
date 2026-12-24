"""Optional verification from two local copies. Requires Poppler pdftotext.
Use the exact revisions specified in sources.json. No network calls.
"""
from pathlib import Path
import argparse, hashlib, re, subprocess
from fractions import Fraction as F
from clock import sources,need,sha

def extract(path,key):
    core,aux,data=sources()
    need(path.is_file() and sha(path)==core[key],'different PDF revision')
    run=subprocess.run(['pdftotext','-layout',str(path.resolve()),'-'],check=True,
                        timeout=85,capture_output=True)
    pages=run.stdout.decode('utf-8').strip().split('\f')
    need(len(pages)==(34 if key=='arxiv_sha256' else 41),'page count')
    def page(i):
        return ' '.join(pages[i-1].split())
    study=page(6)
    need('Success Rate: 51.0%' in study and 'Success Rate: 84.2%' in study and
         'weighted accuracy' in study and '3 random seeds' in study,'Table 1 header')
    for name in ('OpenVLA','pi0'):
        scope=study.split('Success Rate: 84.2%')[0 if name=='OpenVLA' else 1]
        for arm,label in [('hide_seek','Ours'),('safe_mlp','SAFE-MLP'),('safe_lstm','SAFE-LSTM')]:
            if name=='pi0' and arm!='hide_seek':
                continue
            entries=re.findall(r'([01]\.\d{3})±([01]\.\d{3})',scope.split(label,1)[1])[:6]
            if arm=='hide_seek':
                need([list(v) for v in entries]==sum([aux['table1'][name][r] for r in ('seen','unseen')],[]),
                     'published method cells '+name)
            if name=='OpenVLA':
                target=[tuple(data[r][arm][k][n] for n in ('mean','sd'))
                        for r in ('seen','unseen') for k in ('bACC','wACC','TWA')]
                need([tuple(map(F,v)) for v in entries]==target,'SAFE or HnS cells')
    need('LIBERO 7 3 10 210 35 105 150' in page(26),'test sizes from Table 15')
    need(all(w in page(21) for w in ['B.3','TNR','TPR','(10)','(11)','(12)','first alarm','trajectory length']),
         'metric definitions')
    return {i:hashlib.sha256(page(i).encode()).hexdigest() for i in (5,6,20,21,26)}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('assigned',type=Path)
    p.add_argument('conference',type=Path)
    a=p.parse_args()
    x=extract(a.assigned,'arxiv_sha256')
    y=extract(a.conference,'pdf_sha256')
    need(x==y,'comparison pages differ')
    print('PASS 24 table entries with spreads in both versions, split counts and metric headings.')
    print('Normalized text matches on pages',list(x))
