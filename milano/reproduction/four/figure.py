"""Optional second-map foreground test. The PDFs remain external inputs."""
from pathlib import Path
import json,sys,hashlib,argparse
import numpy as np
from scipy.spatial import cKDTree
import pymupdf
from paths import check,DISCS,SEEDS,HERE,need
def pixels(path,page):
    with pymupdf.open(path) as doc:
        image,=doc[page-1].get_images()
        pix=pymupdf.Pixmap(doc,image[0])
        need((pix.height,pix.width,pix.n)==(2869,2080,3),'panel geometry')
        a=np.frombuffer(pix.samples_mv,dtype='u1').reshape(2869,2080,3)
        def view(i,j):
            x,y=8+j*696,8+i*727
            return a[y:y+672,x:x+672].astype(np.int16)
        base=np.median(np.stack([view(0,0),view(1,1),view(1,2)]),axis=0)
        return np.max(np.abs(view(0,1)-base),axis=-1).astype(np.uint8),hashlib.sha256(a).hexdigest()

def region(x,y):
    keep=(x*x+y*y>=.35**2)&(x*x+y*y<=.96**2)&(np.abs(y)<.75)
    for a,b,r in DISCS['four']:
        keep&=(x-a)**2+(y-b)**2>(r+.03)**2
    return keep
def compare(path,page,name):
    check(path,name)
    delta,sha=pixels(path,page)
    result=dict(page=page,source=name,pixel_sha256=sha,scores=[])
    with np.load(HERE/'routes.npz',allow_pickle=False) as routes:
        for cutoff in [20,32,44]:
            y,x=np.nonzero(delta>=cutoff)
            a=(x+.5)/336-1;b=1-(y+.5)/336
            obs=np.stack([x+.5,y+.5],axis=1)[region(a,b)]
            need(len(obs)>0,'empty panel')
            reference=cKDTree(obs)
            for dates in ('nov','both'):
                for mask in ('four','plain'):
                    for seed in SEEDS:
                        key=f'{dates}_{mask}_{seed}'
                        xy=routes[key][::3]
                        points=xy[region(*xy.T)]
                        xy=(points*np.array([1,-1])+1)*336
                        d=cKDTree(xy).query(obs,workers=1)[0]
                        b=reference.query(xy,workers=1)[0]
                        result['scores'].append(dict(path=key,threshold=cutoff,distance=3,
                             pixels=len(obs),points=len(xy),matches=int((d<=3).sum()),reverse=int((b<=3).sum())))
    return result
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('assigned',type=Path)
    ap.add_argument('conference',type=Path)
    ap.add_argument('--save',action='store_true')
    args=ap.parse_args()
    records=[compare(args.assigned,46,'paper.pdf'),compare(args.conference,50,'er-conference.pdf')]
    p=HERE/'figure-check.json'
    if args.save:
        with p.open('x') as f:json.dump(records,f,indent=2,sort_keys=True);f.write('\n')
    need(json.loads(p.read_bytes())==records,'pixel count change')
    print('Same image in both editions',records[0]['pixel_sha256']==records[1]['pixel_sha256'])
    for r in records[0]['scores']:
        if r['threshold']==32:
            print(r['path'],r['pixels'],r['points'],format(r['matches']/r['pixels'],'.2%'),format(r['reverse']/r['points'],'.2%'))
