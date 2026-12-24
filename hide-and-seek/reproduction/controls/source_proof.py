"""Small public commitments to the provenance checks. No upstream arrays or individual labels."""
from pathlib import Path
from collections import Counter
import argparse,hashlib,json
def need(b,msg):
    if not b:raise ValueError(msg)
def pack(x):return (json.dumps(x,indent=2,sort_keys=True)+'\n').encode()
def sha(b):return hashlib.sha256(b).hexdigest()
ROOT=Path(__file__).resolve().parent
def snap(path):
    x=path.read_bytes()
    j=json.loads(x)
    spans=j['ranges']
    need(j['repo']=='youhan-lee/vla-fd-libero-openvla' and j['revision']=='5820a42d59d105b237b85937310f0ff0ad3dd882','upstream')
    return dict(sha256=sha(x),range_reads=len(spans),returned_bytes=sum(r[2] for r in spans)),j
def check(root):
    book={}
    for k in (7,101,202,303,404,505,606,707,808,909):
        f,g=[f'index/{v}{k}.json' for v in ('s','check-')]
        book[f],j=snap(root/f);book[g],m=snap(root/g)
        need(j['seed']==m['seed']==k and j['kind']=='mean' and len(j['rows'])==m['counts']==500 and
             m['base_index']==book[f]['sha256'],'length sources')
        if k==7:means=j['structure'];pooled=m['structure']
    return book
def channel(root):
    b,x=snap(root/'probe.json')
    a,y=snap(root/'mapping.json')
    hits=Counter((r['channel'],tuple(r['exact'])) for r in x['results'])
    other=Counter((r['series'],tuple(r['match'])) for r in y['results'])
    need(hits==Counter({('hns',(0,)):6,('safe',(2,)):6}) and other==Counter({('last',(1,)):6,('mean',(2,)):6}),'channel match')
    for records,src,slot,key in [(x['results'],'channel','hns','row'),(x['results'],'channel','safe','row'),
                                 (y['results'],'series','mean','step'),(y['results'],'series','last','step')]:
        sample=sorted((r['episode'],r[key]) for r in records if r[src]==slot)
        expect=sorted((r['episode'],r['row']) for r in x['results'] if r['channel']=='safe')
        need(sample==expect and len(set(sample))==6,'alignment')
    for r in x['results']:
        need(r['row'] in (0,r['steps']//2,r['steps']-1),'position')
    raw=json.loads((root/'index/s7.json').read_text())
    need(y['structure']['mean']==raw['structure'],'mean source drift')
    return dict(reads={'mapping.json':a,'probe.json':b},multiple_channel_matches=[
      dict(source='s7 hns',reference='per-episode hns',matches=6),
      dict(source='s7 safe',reference='per-episode safe slot 2',matches=6),
      dict(source='mean directory',reference='per-episode safe slot 2',matches=6),
      dict(source='last directory',reference='per-episode safe slot 1',matches=6)],
      scope='Two episodes of task zero at first, middle and final step. Byte-level vector equality on those positions only.')
def record(root):
    return dict(timing=check(root),alignment=channel(root),
                catalogue_sha256=sha((root/'source-files.json').read_bytes()))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--write',action='store_true')
    args=p.parse_args();x=record(ROOT);p=ROOT/'source-proof.json'
    if args.write:
        with p.open('xb') as fh:fh.write(pack(x))
    need(json.loads(p.read_bytes())==x,'source reconstruction')
    print('PASS ten index pairs and channel checks, bytes for indexes',sum(r['returned_bytes'] for r in x['timing'].values()))
