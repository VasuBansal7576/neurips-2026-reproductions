"""Pin, retrieve and check numeric inputs in the operator's private workspace.

HTTPS through the public Hugging Face Hub. No credentials, pickle, extraction
of arbitrary paths or execution of upstream code. No files are uploaded.
"""
from pathlib import Path
import hashlib, io, json, re, struct, tarfile, time, urllib.error, urllib.request, zipfile
import numpy as np
HERE=Path(__file__).resolve().parent
MANIFEST='843ebc77e4f0f24faad63a664678cde8bb97c130674e221d32aa7cd2c9c56795'
def require(test,message):
    if not test:raise ValueError(message)
def manifest():
    raw=(HERE/'inputs.json').read_bytes()
    require(hashlib.sha256(raw).hexdigest()==MANIFEST,'different input pin')
    return json.loads(raw)
def fetch(key,path,check,opener=urllib.request.urlopen):
    pins=manifest()
    item=pins['files'][key]
    n=item['size']
    url='https://huggingface.co/datasets/'+pins['repo']+'/resolve/'+pins['revision']+'/'+item['path']+'?download=true'
    headers={'Accept-Encoding':'identity','User-Agent':'Independent-robot-monitor-study/1.0'}
    started=time.monotonic()
    h=hashlib.sha256();pos=0
    # A single retry may resume a partial file. No parallel downloads.
    with Path(path).open('xb') as fp:
        for ix in range(2):
            check()
            if pos:headers['Range']='bytes='+str(pos)+'-'+str(n-1)
            req=urllib.request.Request(url,headers=headers)
            try:
                with opener(req,timeout=40) as response:
                    require(response.geturl().startswith('https://'),'insecure redirect')
                    require(int(response.headers.get('Content-Length',n-pos))==n-pos,'length')
                    if pos:
                        require(response.status==206 and response.headers.get('Content-Range')==f'bytes {pos}-{n-1}/{n}','resume')
                    else:require(response.status==200,'unexpected status')
                    while pos<n:
                        check()
                        raw=response.read(min(4<<20,n-pos))
                        if not raw:break
                        fp.write(raw);h.update(raw);pos+=len(raw)
                        if pos%(512<<20)==0:print('Input',key,pos,'bytes',flush=True)
                    if pos==n:
                        require(not response.read(1),'oversize input')
                        break
            except urllib.error.HTTPError as exc:
                status=int(exc.code);exc.close()
                if ix or status not in (500,502,503,504):
                    raise RuntimeError('input HTTP '+str(status)) from None
            except (urllib.error.URLError,OSError,EOFError) as exc:
                if ix or isinstance(exc,TimeoutError):
                    raise RuntimeError('transfer '+type(exc).__name__) from None
            if pos==n:break
            time.sleep(1)
    require(pos==n and h.hexdigest()==item['sha256'],'unverified input bytes')
    took=time.monotonic()-started
    print('Authenticated',key,n,'bytes in',round(took,2),'s',flush=True)
    return dict(repo=pins['repo'],revision=pins['revision'],path=item['path'],sha256=h.hexdigest(),bytes=pos,seconds=took,requests=ix+1)

class Region(io.RawIOBase):
    """An exact byte interval, including its own coordinate system for ZIP offsets."""
    def __init__(self,raw,start,size):
        self.raw=raw;self.start=start;self.size=size
        self.seek(0)
    def seekable(self):return True
    def readable(self):return True
    def tell(self):return self.raw.tell()-self.start
    def seek(self,offset,whence=0):
        p=(0,self.tell(),self.size)[whence]+offset
        if p<0 or p>self.size:raise OSError('outside embedded archive')
        return self.raw.seek(self.start+p)-self.start
    def read(self,n=-1):
        remaining=self.size-self.tell()
        return self.raw.read(remaining if n<0 else min(remaining,n))

def unpack(file,info,target,base,mode,check):
    """Called only after checking the full archive hash. No TAR paths are extracted."""
    start=info['start'];length=info['length'];arrays=info['arrays']
    with Path(file).open('rb') as raw:
        raw.seek(start-512)
        h=tarfile.TarInfo.frombuf(raw.read(512),'utf-8','strict')
        require(h.isreg() and h.size==length and h.name.split('/')[-1]==info['member'],'wrong TAR entry')
        with zipfile.ZipFile(Region(raw,start,length)) as z:
            require(len(z.infolist())==len(arrays) and set(z.namelist())==set(arrays),'unexpected archive')
            for i in z.infolist():
                a=arrays[i.filename]
                require(a['offset']==i.header_offset and a['size']==i.file_size and a['crc']==f'{i.CRC:08x}' and not i.flag_bits and not i.compress_type,'member metadata')
            def small(name):
                require(z.getinfo(name+'.npy').file_size<16000,'unexpected array')
                return np.load(io.BytesIO(z.read(name+'.npy')),allow_pickle=False)
            keys=np.column_stack((small('task_id'),small('episode_idx')))
            fail=small('label')
            off=small('offsets').astype('i8');width=1 if mode=='last' else 4
            steps=np.diff(base['offsets'])
            require(np.array_equal(keys,base['key']) and np.array_equal(fail,~base['success']),'identities or labels')
            require(np.array_equal(small('final_env_step').astype('i8'),steps+9+fail) and
                    np.array_equal(small('n_windows'),(steps+width-1)//width) and off[0]==0
                    and np.array_equal(np.diff(off),small('n_windows')),'clock mismatch')
            sha=hashlib.sha256()
            with z.open('z.npy') as src,target.open('xb') as dst:
                while block:=src.read(4<<20):
                    check()
                    dst.write(block);sha.update(block)
    a=np.load(target,allow_pickle=False,mmap_mode='r',max_header_size=2048)
    require(a.shape==(int(off[-1]),4096) and a.dtype.str=='<f2' and a.flags.c_contiguous and a.nbytes+a.offset==target.stat().st_size,'unexpected z matrix')
    stats=dict(npy_sha256=sha.hexdigest(),shape=list(a.shape),keys_verified=len(keys),step_count=int(steps.sum()),source_clock=width,
               npz_start=start,npz_bytes=length,member=info['member'],crc32=arrays['z.npy']['crc'])
    if mode=='hns':stats['raw_to_window']=reduction(base['hns'],base['offsets'],a,off,check)
    else:
        equal=0
        for p in range(0,len(a),512):
            check()
            rows=a[p:p+512]
            require(np.isfinite(rows).all(),'bad alternate features')
            equal+=int(np.all(rows==base['safe'][p:p+512],axis=1).sum())
        stats['equal_to_primary_rows']=equal
        require(equal<len(a),'unmodified SAFE stream')
    return stats
def reduction(raw,offsets,pooled,pindex,check):
    full=tail=match=last=0;maxerr=0.
    for i,(start,end) in enumerate(zip(offsets[:-1],offsets[1:],strict=True)):
        if not i%20:check()
        x=raw[start:end].astype('f4')
        z=pooled[pindex[i]:pindex[i+1]]
        require(np.isfinite(x).all() and np.isfinite(z).all(),'bad HnS features')
        # Raw order is preserved, with only valid values in the final mean.
        n=len(x)//4
        b=x[:n*4].reshape(n,4,4096).mean(1).astype('<f2')
        full+=n;match+=int(np.all(b==z[:n],axis=1).sum())
        if n:maxerr=max(maxerr,float(np.abs(b.astype('f4')-z[:n]).max()))
        if len(x)%4:
            tail+=1
            partial=x[n*4:].mean(0).astype('<f2')
            last+=int(np.array_equal(partial,z[-1]))
            maxerr=max(maxerr,float(np.abs(partial.astype('f4')-z[-1]).max()))
    return dict(full_windows=full,tail_windows=tail,exact_full_vectors=match,exact_tail_vectors=last,max_abs_error=maxerr)
def additional(key,directory,base,check):
    if key not in ('last','hns'):raise ValueError('additional input name')
    file=directory/(key+'.tar')
    data=fetch(key,file,check)
    target=directory/(key+'.npy')
    data['index_check']=unpack(file,manifest()['files'][key]['internal'],target,base,key,check)
    file.unlink()
    if key=='hns':target.unlink()
    return data
