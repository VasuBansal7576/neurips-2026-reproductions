"""Lossless CPU/GPU partition at the data-only assignment boundary.

All draws are regenerated. A batch cannot be consumed unless the original
inputs, index, seed, target, and permutation have matching digests.
"""
from __future__ import annotations

from hashlib import sha256
import io
import json
import time
import numpy as np

from milano import annulus, sample_target, make_target, read_grid, digest
from learn import BATCH, EPOCHS, PILOT, pair, npz


def fingerprint(z, x, order):
    h=sha256()
    for a,dt in [(z,'<f8'),(x,'<f4'),(order,'<u2')]:
        h.update(np.ascontiguousarray(a,dtype=dt).tobytes())
    return h.hexdigest()


def compute(pmf,seed,start,stop,deadline=None,batch=BATCH):
    if not 0<=start<stop<=EPOCHS or not 1<batch<=BATCH:
        raise ValueError("Invalid interval")
    records=[]
    assignments=np.empty((stop-start,batch),dtype=np.uint16)
    for j,e in enumerate(range(start,stop)):
        if deadline and time.time()>deadline-15:
            raise TimeoutError("Assignment pass exceeded allowance")
        t0=time.perf_counter()
        k=1000*e+seed
        z=annulus(batch,k)
        x=sample_target(pmf,batch,k+1)
        order,it,err,seconds=pair(z,x)
        assignments[j]=order
        r=dict(seed=seed,step=e+1,sinkhorn_iters=it,sinkhorn_stop_error=err,
               assignment_s=seconds,inputs_order_sha256=fingerprint(z,x,order),
               cpu_prepare_s=time.perf_counter()-t0)
        records.append(r)
        if j==0 or (e+1)%50==0 or e+1==stop:
            print("PAIR",json.dumps(r,sort_keys=True,allow_nan=False),flush=True)
    meta={"target":digest(pmf),"batch":batch,"seed":seed,"start":start,"stop":stop}
    return npz(order=assignments,meta=json.dumps(meta),records=json.dumps(records,allow_nan=False))


class CheckedPairs:
    def __init__(self, pmf, seed, start, stop, blocks, batch=BATCH, recheck=False):
        self.start=start
        self.stop=stop
        self.seen=start
        self.rows=[]
        parts=[]
        offset=start
        self.recheck=recheck
        self.rechecked=False
        for data in blocks:
            with np.load(io.BytesIO(data),allow_pickle=False) as f:
                a=f['order']
                meta=json.loads(str(f['meta']))
                num=len(a)
                if meta!={"target":digest(pmf),"batch":batch,"seed":seed,
                          "start":offset,"stop":offset+num}:
                    raise ValueError("Inconsistent target, seed or interval")
                if a.shape!=(num,batch) or a.dtype!=np.uint16:
                    raise ValueError("Invalid permutation bank")
                rows=json.loads(str(f["records"]))
                if len(rows)!=num:
                    raise ValueError("Wrong assignment log length")
                for j,r in enumerate(rows):
                    if r["seed"]!=seed or r["step"]!=offset+j+1:
                        raise ValueError("Wrong update ID")
                self.rows.extend(rows)
                parts.append(a)
                offset+=num
        if offset!=stop:
            raise ValueError('Missing or surplus assignments')
        self.values=np.concatenate(parts)

    def __call__(self,z,x):
        if self.seen>=self.stop:
            raise ValueError("Assignment bank exhausted")
        i=self.seen-self.start
        order=self.values[i].astype(np.int64)
        r=self.rows[i]
        if not np.array_equal(np.sort(order),np.arange(len(z))):
            raise ValueError("Invalid permutation")
        if fingerprint(z,x,order)!=r['inputs_order_sha256']:
            raise ValueError(f"Batch digest mismatch at step {self.seen+1}")
        if self.recheck and not self.rechecked:
            if not np.array_equal(pair(z,x)[0],order):
                raise RuntimeError("Independent assignment recomputation disagrees")
            self.rechecked=True
            print("Exact recomputation passed",r["seed"],r["step"],flush=True)
        self.seen+=1
        return order,r["sinkhorn_iters"],r["sinkhorn_stop_error"],r["assignment_s"]

    def finish(self):
        if self.seen!=self.stop or (self.recheck and not self.rechecked):
            raise ValueError("Incomplete assignment consumption")
        return {"start_step":self.start+1,"end_step":self.stop,
                "verified_batches":len(self.rows),"first_recomputed":self.rechecked,
                "cpu_sampling_ot_s":sum(x["cpu_prepare_s"] for x in self.rows)}
