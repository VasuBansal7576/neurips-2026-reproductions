"""Build or check the small offline Figure 4 reader."""
from pathlib import Path
from math import sqrt
import argparse,json
import bounds,moments
from moments import HERE,MODES,NAMES,need

def build():
    m=moments.report()
    b=bounds.report()
    for name,d in [('bounds',b),('moments',m)]:
        need(json.loads((HERE/(name+'.json')).read_text())==d,'stale summary')
    panels=[]
    for context,types in b.items():
        v=context[:2]
        for mode,report in types.items():
            n=report['Random']['n']
            factor=sqrt(moments.factor(n,mode)*(n-1)/n)
            data=[]
            for key in NAMES:
                row=m['rows'][key];r=report.get(key)
                lo,hi=row[v+'_mean_interval'];wide=row[v+'_half_span_interval'][1]*factor
                data.append(dict(name='WAV' if key=='Ours' else key,mean=row[v+'_mean'],
                                 left=lo-wide,right=hi+wide,
                                 min_wins=r['min_strict_wins'] if r else None,
                                 winner=('WAV' if r['lower_mean']=='Ours' else key) if r else None))
            panels.append(dict(label=context,mode=mode,n=n,series=data,
                               gap=report['Random']['lower_bound_on_support_gap']))
    template=(HERE/'view.template').read_text()
    need(template.count('__DATA__')==1,'template')
    return template.replace('__DATA__',json.dumps(panels,allow_nan=False,separators=(',',':')))

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--emit',action='store_true')
    args=ap.parse_args()
    out=build()
    if args.emit:print(out,end='')
    else:
        need((HERE/'index.html').read_text()==out,'offline viewer changed')
        print('Verified all nine panels and source files.')
