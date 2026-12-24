"""Anonymous Hub range reads. Never persist signed URLs. All archived arrays numeric, never pickle."""
from pathlib import Path
import ast, io, json, struct, urllib.request, urllib.error, zipfile, hashlib, zlib, re, time
import numpy as np
REV='5820a42d59d105b237b85937310f0ff0ad3dd882'
REPO='youhan-lee/vla-fd-libero-openvla'
ROOT='https://huggingface.co/datasets/'+REPO+'/resolve/'+REV+'/'
HERE=Path(__file__).resolve().parent
if not __debug__:raise RuntimeError("Python optimization disables source checks")
def digest(x):return hashlib.sha256(x).hexdigest()
def catalogue(section):
    p=HERE/'source-files.json'
    return json.loads(p.read_text())[section]
def entry(section,basename):
    return next(x for x in catalogue(section) if x['path']==section+'/'+basename)
class File:
    def __init__(self,meta,log):
        self.meta=meta
        self.size=meta['size']
        self.path=meta['path']
        self.log=log
        assert re.fullmatch('[A-Za-z0-9/_\\-.]+',self.path) and '..' not in self.path
    def read(self,offset,n):
        assert 0<n<=1024*1024 and 0<=offset<=self.size-n
        span='%d-%d'%(offset,offset+n-1)
        req=urllib.request.Request(ROOT+self.path,headers={'Accept-Encoding':'identity','Range':'bytes='+span,'User-Agent':'OpenVLA-numerical-reproduction/1.0'})
        for retry in range(3):
            try:
                with urllib.request.urlopen(req,timeout=16) as r:
                    if r.status!=206 or r.headers.get('Content-Range')!=f'bytes {span}/{self.size}':
                        raise ValueError('unexpected response for '+self.path+' '+span)
                    b=r.read(n+1)
                    assert len(b)==n
                    self.log.append([self.path,offset,n,digest(b)])
                    return b
            except (OSError, urllib.error.HTTPError) as ex:
                if retry==2 or getattr(ex,'code',0) in (403,404,429):
                    raise RuntimeError(self.path+' '+span+' '+str(getattr(ex,'code',type(ex).__name__))) from None
                time.sleep(0.35*(retry+1))
class Tail(io.BytesIO):
    def __init__(self,x,size):super().__init__(x);self.base=size-len(x)
    def seek(self,n,w=0):return self.base+super().seek(n-self.base if w==0 else n,w)
    def tell(self):return self.base+super().tell()
def layout(file,base=0,size=None,n=4096,limit=60):
    size=size or file.size
    n=min(n,size)
    tail=file.read(base+size-n,n)
    directory=zipfile.ZipFile(Tail(tail,size))
    items=directory.infolist()
    assert len(items)<=limit and len(set(i.filename for i in items))==len(items)
    return {it.filename:it for it in items},tail
def npy(raw,i,complete=False):
    assert not i.flag_bits and i.compress_type==0 and raw[:4]==b'PK\x03\x04'
    a,b=struct.unpack_from('<HH',raw,26)
    assert raw[30:30+a].decode()==i.filename
    start=30+a+b
    d=raw[start:start+i.file_size]
    assert d.startswith(b'\x93NUMPY\x01\x00')
    head=10+struct.unpack_from('<H',d,8)[0]
    assert 10<head<=256 and len(d)>=head
    info=ast.literal_eval(d[10:head].decode().strip())
    assert info['descr'] in ('<f2','<f4','<i8','<i4','|b1','|u1','|i1') and not info['fortran_order']
    shape=info['shape']; typ=np.dtype(info['descr'])
    assert len(shape)<=4 and all(type(x)==int and 0<x<1000000 for x in shape)
    assert int(np.prod(shape))*typ.itemsize+head==i.file_size
    if complete:
        assert len(d)==i.file_size and zlib.crc32(d)==i.CRC
        return np.frombuffer(d[head:],dtype=typ).reshape(shape)
    return start+head,shape,typ
def small(file,i,base=0,tail=None):
    if tail and file.size-len(tail)<=base+i.header_offset:raw=tail[base+i.header_offset+len(tail)-file.size:]
    else:raw=file.read(base+i.header_offset,i.file_size+96)
    return npy(raw,i,True)
def vector(file,i,base=0):
    offset=base+i.header_offset
    n,shape,typ=npy(file.read(offset,320),i)
    assert typ.str=='<f2' and shape[-1]==4096
    return offset+n,shape
