"""Post-hoc integer check on the printed means, keeping original protocol untouched."""
import json,argparse
from fractions import Fraction as Q
from pathlib import Path
HERE=Path(__file__).resolve().parent
def need(q,msg):
    if not q:raise ValueError(msg)
def allowed(center,unit,decimals):
    half=Q(1,2*10**decimals)
    # Both ties included deliberately, so either conventional tie rule is covered.
    return [k for k in range(max(0,((center-half)*unit).__ceil__()),min(3*25600,((center+half)*unit).__floor__())+1)
            if abs(Q(k,unit)-center)<=half]
def check():
    table=json.loads((HERE/'claims.json').read_bytes(),parse_float=Q)
    observed=json.loads((HERE/'observations.json').read_bytes())
    rows=[]
    for zone in ('one','four'):
        claims=table[zone]
        expected=claims['inside_pct'][0];duration=claims['dwell_s'][0]
        for case,a,b in [('printed',3,1),('one_less_pct_digit',2,1),('three_significant_figures',2,0 if zone=='one' else 1)]:
            by_pct=allowed(expected,768,a)
            by_time=allowed(duration,30,b)
            joint=sorted(set(by_pct)&set(by_time))
            hits={}
            for layout in ('masked','plain'):
                selected=[r for r in observed if r['geometry']==zone and r['calendar']=='nov' and r['plan']==layout and r['score']=='masked']
                need([r['seed'] for r in selected]==[21,42,63],'draws')
                hits[layout]=sum(r['hits'] for r in selected)
            rows.append(dict(zone=zone,assumption=case,percent_decimals=a,seconds_decimals=b,
                      totals_from_percent=by_pct,totals_from_dwell=by_time,intersection=joint,recovered_totals=hits))
    return rows
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--create',action='store_true')
    a=p.parse_args();result=check();f=HERE/'printing.json'
    if a.create:
        with f.open('x') as h: json.dump(result,h,indent=2,sort_keys=True);h.write('\n')
    need(json.loads(f.read_bytes())==result,'printing record')
    for r in result:print(r['zone'],r['assumption'],r['intersection'])
