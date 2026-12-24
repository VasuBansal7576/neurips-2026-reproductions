"""Small fixtures for the pinned numerical download, TAR view and pooling checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from unittest import TestCase,main
import hashlib,io,json,tarfile,urllib.error,zipfile
import numpy as np
import acquire as src
class Response(io.BytesIO):
    def __init__(self,x,off=0,override=None):
        super().__init__(x[off:])
        self.status=206 if off else 200
        self.headers={'Content-Length':str(len(x)-off),'Content-Range':f'bytes {off}-{len(x)-1}/{len(x)}'}|(override or {})
    def geturl(self):return 'https://huggingface.co/synthetic'
def fetch(p,source,channel):
    pin=dict(repo='private/fixture',revision='a'*40,files={'base':dict(path='a.npz',size=len(source),sha256=hashlib.sha256(source).hexdigest())})
    with patch.object(src,'manifest',return_value=pin),patch('time.sleep',return_value=None):
        return src.fetch('base',p,lambda:None,lambda req,timeout:next(channel))
def fixture(dir,kind):
    raw=np.arange(12*4096,dtype='i4').reshape(12,4096)%91
    raw=raw.astype('<f2')
    cols=dict(key=np.array([[0,7],[2,4]],'<i8'),offsets=np.array([0,5,12]),success=np.array([False,True]),safe=raw,hns=raw)
    full=kind=='last'
    n=np.array([5,7]) if full else np.array([2,2])
    z=raw+np.float16(1) if full else np.array([raw[a:b].astype('f4').mean(0) for a,b in [(0,4),(4,5),(5,9),(9,12)]],dtype='<f2')
    b=io.BytesIO()
    np.savez(b,z=z,offsets=np.r_[0,n.cumsum()],task_id=cols['key'][:,0],episode_idx=cols['key'][:,1],
             label=(~cols['success']).astype('u1'),n_windows=n,final_env_step=[15,16])
    tar=dir/'fixture.tar'
    with tarfile.open(tar,'w') as f:
        entry=tarfile.TarInfo('folder/arrays.npz');entry.size=len(b.getvalue())
        b.seek(0);f.addfile(entry,b)
    with zipfile.ZipFile(b) as f:
        fields={i.filename:dict(crc=f'{i.CRC:08x}',size=i.file_size,offset=i.header_offset) for i in f.infolist()}
    return tar,dict(start=512,length=entry.size,member='arrays.npz',arrays=fields),cols
class Verify(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.dir=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_pin(self):self.assertEqual(src.manifest()['files']['base']['size'],3267130906)
    def test_download(self):
        v=b'123456789'
        self.assertEqual(fetch(self.dir/'d',v,iter([Response(v)]))['requests'],1)
        self.assertEqual((self.dir/'d').read_bytes(),v)
    def test_resume(self):
        v=b'123456789'
        self.assertEqual(fetch(self.dir/'d',v,iter([Response(v[:4],override={'Content-Length':9}),Response(v,4)]))['requests'],2)
        self.assertEqual((self.dir/'d').read_bytes(),v)
    def test_wrong_size(self):
        with self.assertRaises(ValueError):fetch(self.dir/'out',b'1234',iter([Response(b'12345')]))
    def test_wrong_hash(self):
        with self.assertRaises(ValueError):fetch(self.dir/'out',b'1234',iter([Response(b'1324')]))
    def test_alt(self):
        status=src.unpack(*fixture(self.dir,'last')[:2],self.dir/'s.npy',fixture(self.dir,'last')[2],'last',lambda:None)
        self.assertEqual(status['shape'],[12,4096]);self.assertEqual(status['equal_to_primary_rows'],0)
    def test_aggregate(self):
        p,i,b=fixture(self.dir,'hns')
        out=src.unpack(p,i,self.dir/'p.npy',b,'hns',lambda:None)['raw_to_window']
        self.assertEqual((out['exact_full_vectors'],out['exact_tail_vectors'],out['max_abs_error']),(2,2,0))
    def test_label(self):
        f,i,b=fixture(self.dir,'last');b['success'][0]=True
        with self.assertRaisesRegex(ValueError,'identities'):src.unpack(f,i,self.dir/'bad.npy',b,'last',lambda:None)
    def test_clock(self):
        f,i,b=fixture(self.dir,'hns');b['offsets'][1]+=1
        with self.assertRaisesRegex(ValueError,'clock'):src.unpack(f,i,self.dir/'bad.npy',b,'hns',lambda:None)
    def test_tar(self):
        f,i,b=fixture(self.dir,'hns');i['member']='wrong.npz'
        with self.assertRaisesRegex(ValueError,'TAR'):src.unpack(f,i,self.dir/'bad.npy',b,'hns',lambda:None)
    def test_substitution(self):
        f,i,b=fixture(self.dir,'hns');i['arrays']['z.npy']['crc']='12345678'
        with self.assertRaisesRegex(ValueError,'metadata'):src.unpack(f,i,self.dir/'bad.npy',b,'hns',lambda:None)
if __name__=='__main__':main(verbosity=2)
