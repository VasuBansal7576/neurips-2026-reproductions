"""Compile a standalone reader from the exact tested observations."""
import json,csv,base64,argparse
from pathlib import Path
import numpy as np
from paths import DISCS
from small_check import HERE,verify,read,need

def make():
    data=dict(claims=read('claims.json'),decision=read('decisions.json'),routes={},flags={},metrics={},shape={})
    for r in csv.DictReader((HERE/'comparison.csv').read_text().splitlines()):
        if r['metric'] not in {'rho','inside_pct'} or r['score']!='masked':continue
        k='_'.join([r['geometry'],r['calendar'],r['plan']])
        data['metrics'].setdefault(k,{})[r['metric']]=[float(r['mean']),float(r['sd'])]
    for r in csv.DictReader((HERE/'shapes.csv').read_text().splitlines()):
        if r['threshold']=='32':
            key='_'.join([r['geometry'],r['calendar'],r['plan'],r['seed']])
            data['shape'][key]=[r['hits'],r['pixels']]
    with np.load(HERE/'routes.npz',allow_pickle=False) as archive:
        for k in archive.files:
            if len(k.split('_'))!=3:continue
            route=archive[k][::3]
            points=np.rint((route+1)*32767.5).astype('<u2')
            need(np.max(np.abs(points.astype(float)/32767.5-1-route))<1.53e-5,'display quantization')
            data['routes'][k]=base64.b64encode(points.tobytes()).decode()
            for geom,discs in DISCS.items():
                if k.split('_')[1] not in ('plain',geom):continue
                mask=np.logical_or.reduce([np.linalg.norm(route-[x,y],axis=1)<=r for x,y,r in discs])
                data['flags'][geom+'_'+k]=base64.b64encode(np.packbits(mask).tobytes()).decode()
    need(len(data['flags'])==24,'exact display labels')
    need(len(data['routes'])==18 and len(data['metrics'])==8 and len(data['shape'])==18,'reader coverage')
    blob=json.dumps(data,separators=(',',':'),sort_keys=True,allow_nan=False)
    return (HERE/'map.template').read_text().replace('@@PAYLOAD@@',blob)
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write',action='store_true')
    args=p.parse_args();verify()
    expected=make();path=HERE/'index.html'
    if args.write:path.write_text(expected)
    need(path.read_text()==expected,'changed view')
    print('PASS offline visualization.')
