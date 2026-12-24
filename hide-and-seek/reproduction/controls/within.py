"""Optional one-pass exact-match audit. Raw vectors never enter a local file."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import argparse,ast,io,itertools,json,math,struct,sys,time,urllib.request,zlib
from timers import HERE,STUDY,need,read_source,splitmap,digest
def fingerprints(src,case,take):
    # The pinned stored member begins at byte zero of an inner NPZ.
    inner=src['internal'];z=inner['arrays']['z.npy']
    need(z['offset']==0 and inner['start']<16384,'unexpected header')
    header=take(inner['start']+30)
    local=header[-30:]
    need(local[:4]==b'PK\x03\x04' and local[6:10]==b'\0'*4,'stored zip required')
    a,b=struct.unpack_from('<HH',local,26)
    need(a==5 and b<256 and take(a+b)[:a]==b'z.npy','array header')
    raw=take(128)
    need(raw.startswith(b'\x93NUMPY\x01\x00') and struct.unpack_from('<H',raw,8)[0]==118,'version')
    attr=ast.literal_eval(raw[10:].decode('ascii'))
    bins=[(q.T+3)//4 for q in case]
    need(min(bins)>=25 and attr=={'descr':'<f2','fortran_order':False,'shape':(sum(bins),4096)}
         and z['size']==128+sum(bins)*8192,'array size')
    crc=zlib.crc32(raw);digests={k:{} for k in ('w1','w10','w25','complete')}
    locations=defaultdict(set);n=0;pos=0
    for q,count in zip(case,bins,strict=True):
        buf=take(count*8192)
        crc=zlib.crc32(buf,crc)
        for length in [1,10,25]:
            digests['w'+str(length)][q.key]=sha256(memoryview(buf)[:length*8192]).hexdigest()
        digests['complete'][q.key]=sha256(buf).hexdigest()
        for j in range(count):
            sig=sha256(memoryview(buf)[j*8192:(j+1)*8192]).digest()
            locations[sig].add(q.key)
            n+=1
    need(f'{crc:08x}'==z['crc'],'z.npy CRC')
    return digests,dict(total=n,distinct=len(locations),repeated_across_episodes=sum(len(v)>1 for v in locations.values()))
def compare(values,roster):
    sigs=defaultdict(list)
    for key,v in values.items():sigs[v].append(key)
    matches=[(a,b) for keys in sigs.values() for a,b in itertools.combinations(keys,2)]
    output=dict(unique=len(sigs),exact_pairs=len(matches),across_tasks=sum(a[0]!=b[0] for a,b in matches),roles=[])
    for p,parts in sorted(roster.items()):
        need(set(parts)==set(values),'identity coverage')
        groups=Counter(tuple(sorted((parts[a],parts[b]))) for a,b in matches)
        output['roles'].append(dict(partition=p,**{a+'_'+b:groups[a,b] for a,b in itertools.combinations_with_replacement(sorted(set(parts.values())),2)}))
    return output
def run(pins,roster):
    ref=read_source(7);p=HERE/'index/check-7.json'
    item=pins['files']['hns']
    need(json.loads(p.read_text())['structure']==item['internal'],'metadata mismatch')
    need([row[:2] for row in json.loads((HERE/'index/s7.json').read_text())['rows']]==[list(q.key) for q in ref],'canonical row order')
    size=item['size']
    need(size==409241600,'download size')
    url='https://huggingface.co/datasets/'+pins['repo']+'/resolve/'+pins['revision']+'/'+item['path']+'?download=true'
    req=urllib.request.Request(url,headers={'Accept-Encoding':'identity','User-Agent':'Robot-monitor-audit/1.0'})
    n=0;full=sha256()
    with urllib.request.urlopen(req,timeout=40) as f:
        need(f.geturl().startswith('https://') and f.status==200 and int(f.headers.get('Content-Length',size))==size,'response')
        t0=time.monotonic()
        def take(length):
            nonlocal n
            need(0<length<=1100000 and n+length<=size,'range')
            delay=n/(4*1024*1024)-(time.monotonic()-t0)
            if delay>0:time.sleep(delay)
            data=f.read(length)
            need(len(data)==length,'truncated source')
            full.update(data);n+=length
            return data
        digests,distinct=fingerprints(item,ref,take)
        if n<size:take(size-n)
        need(not f.read(1) and full.hexdigest()==item['sha256'],'pin')
    return dict(archive_sha256=full.hexdigest(),size=n,episode_count=len(ref),windows=distinct,
        prefixes={name:compare(mapping,roster) for name,mapping in digests.items()},
        commitment=digest(json.dumps({k:sorted(v.items()) for k,v in digests.items()},sort_keys=True).encode()))
if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--stream',action='store_true');a.add_argument('--write',action='store_true')
    x=a.parse_args()
    if not x.stream:print('No download. Optional --stream reads 409,241,600 bytes.');raise SystemExit
    m=(HERE/'compute/inputs.json').read_bytes()
    need(digest(m)=='843ebc77e4f0f24faad63a664678cde8bb97c130674e221d32aa7cd2c9c56795','input manifest')
    try:v=run(json.loads(m),splitmap(STUDY/'protocol/splits.csv'))
    except OSError as e:raise SystemExit('Public source unavailable '+type(e).__name__) from None
    file=HERE/'results/within.json'
    if x.write:
        with file.open('x') as w:json.dump(v,w,indent=2,sort_keys=True);w.write('\n')
    need(v==json.loads(file.read_text()),'previous result differs')
    print(v['windows'],{k:r['exact_pairs'] for k,r in v['prefixes'].items()})
