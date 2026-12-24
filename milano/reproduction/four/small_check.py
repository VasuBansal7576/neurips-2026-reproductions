"""Recompute the printed comparisons and the two map choices. Standard library only."""
import math,json,hashlib,csv,io,argparse,statistics,itertools
from pathlib import Path
HERE=Path(__file__).resolve().parent
def need(ok,why):
    if not ok:raise ValueError(why)
def read(k):
    return json.loads((HERE/k).read_bytes())
def score(rows,claims):
    grouped={};stats=[]
    for g,c,m,v in itertools.product(('one','four'),('nov','both'),('masked','plain'),('masked','plain')):
        group=[r for r in rows if (r['geometry'],r['calendar'],r['plan'],r['score'])==(g,c,m,v)]
        need([r['seed'] for r in group]==[21,42,63],'seed coverage')
        for q in group:
            t=g if m=='masked' else m
            need(q['path']==f"{c}_{t}_{q['seed']}",'coordinate key')
            need(isinstance(q['hits'],int) and 0<=q['entries']<=q['hits']<=25600 and -1<=q['rho']<=1,'data bounds')
            need(abs(q['inside_pct']-q['hits']/256)<1e-12 and abs(q['dwell_s']-.1*q['hits'])<1e-9,'duration and units')
        point=True;spread=True
        for k,(mu,sigma) in claims[g].items():
            values=[r[k] for r in group]
            x,y=statistics.mean(values),statistics.pstdev(values)
            tol={'rho':.001,'inside_pct':.01}.get(k)
            if tol:
                point&=abs(x-mu)<=tol
                spread&=abs(y-sigma)<=tol
            places={'rho':3,'inside_pct':3,'entries':1,'dwell_s':1,'depth':3,'length':2}[k]
            stats.append(dict(geometry=g,calendar=c,plan=m,score=v,metric=k,mean=f'{x:.10f}',sd=f'{y:.10f}',
                             paper=mu,paper_sd=sigma,mean_difference=f'{x-mu:.10f}',sd_difference=f'{y-sigma:.10f}',
                             mean_rounds=round(x,places)==mu,sd_rounds=round(y,places)==sigma,tolerance=tol))
        grouped[(g,c,m,v)]=(point,spread)
    need(len(rows)==48 and len(stats)==96,'evaluation coverage')
    for q in rows:
        pair,=[t for t in rows if t['path']==q['path'] and t['score']!=q['score'] and t['geometry']==q['geometry']]
        need(all(q[k]==pair[k] for k in ['inside_pct','hits','entries','dwell_s','depth','length']),'scoring cross')
    answer={}
    for g,c in itertools.product(('one','four'),('nov','both')):
        mask=grouped[(g,c,'masked','masked')]
        plain=grouped[(g,c,'plain','masked')]
        answer[g+'_'+c]='masked' if all(mask) and not plain[0] else ('plain' if all(plain) and not mask[0] else 'unresolved')
    return stats,answer
def csv_bytes(rows):
    buf=io.StringIO(newline='')
    w=csv.DictWriter(buf,rows[0].keys(),lineterminator='\n')
    w.writeheader();w.writerows(rows)
    return buf.getvalue().encode()
def images():
    prior=read('single-region.json')
    newer=read('figure-check.json')
    need(prior['figure']==10 and prior['page']==45 and len(prior['rows'])==54,'previous single-disc check')
    need(len(newer)==2 and [f['page'] for f in newer]==[46,50] and
            newer[0]['pixel_sha256']==newer[1]['pixel_sha256'] and newer[0]['scores']==newer[1]['scores'],'same published figure')
    out=[]
    for t in prior['rows']:
        if t['tolerance_px']!=3:continue
        out.append(dict(geometry='one',calendar='nov',plan='plain' if t['input']=='unmasked' else 'masked',
             seed=t['seed'],threshold=t['threshold'],pixels=t['observed_pixels'],hits=t['pixels_near_path'],
             points=t['path_points'],reverse=t['points_near_foreground']))
    for t in newer[0]['scores']:
        c,p,s=t['path'].split('_')
        need(t['distance']==3,'pixel distance')
        out.append(dict(geometry='four',calendar=c,plan='plain' if p=='plain' else 'masked',seed=int(s),
             threshold=t['threshold'],pixels=t['pixels'],hits=t['matches'],points=t['points'],reverse=t['reverse']))
    need(len(out)==len({tuple(list(q.values())[:5]) for q in out})==54,'image checks')
    for r in out:
        need(0<=r['hits']<=r['pixels'] and 0<=r['reverse']<=r['points'],'pixel counts')
        r.update(forward_fraction=f"{r['hits']/r['pixels']:.9f}",reverse_fraction=f"{r['reverse']/r['points']:.9f}")
    return out
def verify(write=False):
    lock=read('question.lock')
    need(hashlib.sha256((HERE/'QUESTION.md').read_bytes()).hexdigest()==lock['sha256']['QUESTION.md'],'question')
    original=read('claims.json')
    rows=read('observations.json')
    metrics,winner=score(rows,original)
    px=images()
    ref=read('coordinate-check.json')
    need(len(ref)==18 and {x['path'] for x in ref}=={r['path'] for r in rows} and
         all(0<=r['max_difference']<1.e-9 for r in ref),'author path coverage')
    files={'comparison.csv':csv_bytes(metrics),'shapes.csv':csv_bytes(px),
           'decisions.json':(json.dumps(winner,sort_keys=True,indent=2)+'\n').encode()}
    for k,b in files.items():
        if write:
            with (HERE/k).open('xb') as o:o.write(b)
        need((HERE/k).read_bytes()==b,'changed comparison '+k)
    print('PASS reported means, spreads, exact printing and diagnostic thresholds across 96 rows.')
    print('PASS 54 figure checks from two unique published rasters.',winner)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    verify(p.parse_args().write)
