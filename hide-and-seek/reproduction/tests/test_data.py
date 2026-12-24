import tempfile
import unittest
from hashlib import sha256
from pathlib import Path
import numpy as np
import torch
from hns.spec import spec, partition, pilot_roles
from hns.data import Source, stage, sha_file, pool_windows
from hns.fixture import fixture


class ReadFence:
    """Explode on even one attempted read of an out-of-scope label or vector."""
    def __init__(self,base,allowed):
        self.base=base
        self.allowed=allowed
        self.shape=base.shape
        self.dtype=base.dtype

    def __getitem__(self,k):
        first=k[0] if isinstance(k,tuple) else k
        ids=range(first.start,first.stop) if isinstance(first,slice) else [int(first)]
        if any(i not in self.allowed for i in ids):
            raise AssertionError("out-of-scope data access")
        return self.base[k]


class NumericTests(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.path=self.root/"tiny.npz"
        self.cols=fixture()
        np.savez(self.path,**self.cols)

    def test_open_reorder_tail_pool_no_spill(self):
        source=Source(self.path,synthetic=True)
        self.assertIsInstance(source.cols["hns"],np.memmap)
        self.assertEqual(sha_file(self.path),sha256(self.path.read_bytes()).hexdigest())
        rows=[r for r in partition(1) if r.role=="train"][:13]
        for method in ("hide_seek","safe_lstm"):
            cfg=spec(method)
            loaded=stage(source,rows,cfg,"cpu",phase="train",chunk=4)
            self.assertEqual(loaded.data.dtype,torch.float16 if cfg.width==1 else torch.float32)
            self.assertEqual(loaded.data.shape[:2],(13,max(loaded.ns)))
            for ix,r in enumerate(rows):
                i=source.idx[r.key]
                begin,end=self.cols["offsets"][i:i+2]
                cols=self.cols[cfg.stream][begin:end].astype("float32")
                want=np.stack([cols[i:i+cfg.width].mean(0) for i in range(0,len(cols),cfg.width)])
                self.assertEqual(loaded.steps[ix],end-begin)
                self.assertEqual(loaded.failure[ix],not self.cols["success"][i])
                got=loaded.data[ix].float().numpy()
                np.testing.assert_array_equal(got[:len(want)],want)
                self.assertFalse(np.any(got[len(want):]))

    def test_read_boundaries(self):
        source=Source(self.path,synthetic=True)
        rows=partition(0)
        allowed={source.idx[r.key] for r in rows if r.role=="train"}
        offset=self.cols["offsets"]
        locations={k for i in allowed for k in range(offset[i],offset[i+1])}
        for c,keys in [("hns",locations),("safe",locations),("success",allowed)]:
            source.cols[c]=ReadFence(source.cols[c],keys)
        hints=pilot_roles(rows)
        train=[r for r in rows if r.role=="train"]
        for cfg in (spec("hide_seek"),spec("safe_lstm")):
            stage(source,train,cfg,"cpu",phase="train")
            stage(source,hints,cfg,"cpu",phase="pilot")
            with self.assertRaises(ValueError): stage(source,rows,cfg,"cpu",phase="train")
            with self.assertRaises(ValueError): stage(source,rows,cfg,"cpu",phase="pilot")
            with self.assertRaises(ValueError): stage(source,train,cfg,"cpu",phase="evaluate")

    def test_alt_requires_digest_alignment_and_separate_arm(self):
        alt=self.root/"last.npy"
        np.save(alt,-self.cols["safe"])
        with self.assertRaises(ValueError): Source(self.path,synthetic=True,alt=alt)
        with self.assertRaises(ValueError): Source(self.path,synthetic=True,alt=alt,alt_sha="a"*64)
        s=Source(self.path,synthetic=True,alt=alt,alt_sha=sha_file(alt))
        rows=[r for r in partition(0) if r.role=="train"][:3]
        a=stage(s,rows,spec("safe_lstm","safe-last"),"cpu",phase="train")
        b=stage(s,rows,spec("safe_lstm"),"cpu",phase="train")
        self.assertTrue(torch.equal(a.data,-b.data))
        wrong=self.root/"wrong.npy"
        np.save(wrong,self.cols["safe"][:-1])
        with self.assertRaises(ValueError): Source(self.path,synthetic=True,alt=wrong,alt_sha=sha_file(wrong))

    def test_prepooled_is_not_pooled_again(self):
        c=self.cols.copy()
        offsets=c["offsets"]
        seqs=[c["hns"][a:b] for a,b in zip(offsets,offsets[1:])]
        pooled=[np.stack([s[i:i+4].astype("float32").mean(0) for i in range(0,len(s),4)]) for s in seqs]
        c["hns"]=np.concatenate(pooled).astype("<f2")
        c["hns_offsets"]=np.cumsum([0]+list(map(len,pooled)),dtype="<i8")
        np.savez(self.path,**c)
        s=Source(self.path,synthetic=True)
        rows=[r for r in partition(0) if r.role=="train"][:7]
        x=stage(s,rows,spec("hide_seek"),"cpu",phase="train")
        for i,r in enumerate(rows):
            want=pooled[s.idx[r.key]].astype("<f2")
            np.testing.assert_array_equal(x.data[i,:len(want)].numpy(),want)
        with self.assertRaises(ValueError):
            stage(s,rows,spec("safe_mlp","swap"),"cpu",phase="train")

    def test_reject_malformed(self):
        with self.assertRaises(ValueError): Source(self.path,synthetic=False)
        for bad in (dict(key=self.cols["key"]*0),dict(success=self.cols["success"].astype("<i8")),
                    dict(hns=self.cols["hns"].astype("float32")),dict(bonus=np.ones(3)),
                    dict(safe=self.cols["safe"][:-2]),dict(safe=np.array(["x"],dtype=object))):
            np.savez(self.path,**(self.cols|bad))
            with self.assertRaises(ValueError): Source(self.path,synthetic=True)
        np.savez_compressed(self.path,**self.cols)
        with self.assertRaises(ValueError): Source(self.path,synthetic=True)
        tr=[r for r in partition(0) if r.role=="train"]
        for key in ("offsets","hns"):
            source=Source(self._reset(),synthetic=True)
            i=source.idx[tr[0].key]
            damaged=self.cols[key].copy()
            if key=="offsets": damaged[i+1]=damaged[i]
            else: damaged[self.cols["offsets"][i],0]=np.nan
            source.cols[key]=damaged
            with self.assertRaises(ValueError): stage(source,tr,spec("hide_seek"),"cpu",phase="train")

    def _reset(self):
        np.savez(self.path,**self.cols)
        return self.path

    def test_partial_tail_mean_and_mask(self):
        raw=torch.arange(1,9,dtype=torch.float32).reshape(1,8,1)
        # Caller normally right-pads zeros. Pooling independently masks tails.
        x=pool_windows(raw,torch.tensor([5]),4)
        self.assertEqual(x[:,:,0].tolist(),[[2.5,5.]])
