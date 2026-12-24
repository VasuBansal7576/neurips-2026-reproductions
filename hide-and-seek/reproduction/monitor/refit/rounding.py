"""Exact midpoint tests, plus a consistency check on every aggregate first-step panel."""
import argparse,csv,random,math,struct
from fractions import Fraction as F
from pathlib import Path
from collections import defaultdict
BASE=Path(__file__).resolve().parent
U=struct.Struct('>I')
B=struct.Struct('>f')
def val(i):return B.unpack(U.pack(i))[0]
def single(x):return B.unpack(B.pack(x))[0]
def need(ok):
    if not ok:raise ValueError('midpoint or aggregate equality')
def controls():
    rng=random.Random(62)
    cases=0
    for idx in [0,1,2,2**23-1,2**23,0x3e800000,0x3f000000,0x3f000001,0x3f800000]+[
            rng.randint(0,0x3f800000) for _ in range(250)]:
        lo=val(idx)
        hi=val(idx+1)
        mid=float((F(lo)+F(hi))/2)
        for y in [math.nextafter(mid,0),mid,math.nextafter(mid,math.inf)]:
            expected=lo if y<mid or y==mid and idx%2==0 else hi
            need(single(y)==expected and (lo>=single(y))==(expected==lo) and not lo>single(y))
            cases+=1
    need(.5+1e-8>.5==single(.5+1e-8))
    print(cases,'rounding comparisons, below, at and above the midpoint.')

def inspect(path):
    with path.open() as f:rows=list(csv.DictReader(f))
    groups=defaultdict(dict)
    for z in rows:
        groups[z['fit'],z['role'],z['alpha']][z['setting']]=z
    total=0;detected=defaultdict(int)
    for key,views in groups.items():
        need(set(views)=={'main','strict','band32','drop_first'})
        if int(views['main']['distinct_first'])!=1:continue
        total+=1
        for label,z in views.items():
            n=sum(int(z[k]) for k in ('TP','FN','TN','FP'))
            start=int(z['first_alarm'])
            need(start in (0,n) and start==int(z['first_ties']))
            if label in ('strict','drop_first'):need(start==0)
            if start:
                detected[label]+=1
                need(float(z['bACC'])==.5 and float(z['TPR'])==1 and float(z['TNR'])==0 and
                     float(z['wACC'])==int(z['TP'])/n and float(z['TWA'])==float(F(129,260)))
        need(int(views['main']['first_alarm'])<=int(views['band32']['first_alarm']))
    print(total,'constant-score panels, all-alarm panels by rule',dict(detected))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--measured',action='store_true')
    controls()
    if p.parse_args().measured:inspect(BASE/'results/panels.csv')
