from dataclasses import replace
import tempfile
from pathlib import Path
import unittest
import torch
import numpy as np
from hns.training import Engine, configure, infer
from hns.spec import spec, partition
from hns.fixture import fixture
from hns.data import Source,stage
from hns.persist import save_state,read_state,model_digest,read_json,save_json,write_records,records


class TrainingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        root=Path(cls.tmp.name)
        configure("cpu")
        np.savez(root/"x.npz",**fixture())
        cls.src=Source(root/"x.npz",synthetic=True)
        cls.rows=[r for r in partition(0) if r.role=="train"][:10]

    def test_resume_bit_exact_all_detectors(self):
        for method in ("hide_seek","safe_mlp","safe_lstm"):
            with self.subTest(method=method),tempfile.TemporaryDirectory() as d:
                cfg=replace(spec(method),batch=8,hidden=4,warmup=1,epochs=2)
                data=stage(self.src,self.rows,cfg,"cpu",phase="train")
                a=Engine(cfg,8,0,"cpu")
                first=a.epoch(data,1)
                self.assertEqual([s["batch"] for s in first["steps"]],[8,8] if cfg.balanced else [8,2])
                self.assertTrue(all(s["intra"]==0 for s in first["steps"]))
                save_state(Path(d),"test",a.state([first]))
                with self.assertRaises(ValueError): read_state(Path(d),"unrelated")
                second=a.epoch(data,2)
                b=Engine(cfg,8,0,"cpu")
                state=read_state(Path(d),"test")
                b.restore(state)
                resumed=b.epoch(data,2)
                self.assertEqual(model_digest(a.model),model_digest(b.model))
                self.assertEqual(second["draw_sha256"],resumed["draw_sha256"])
                self.assertEqual([s["loss"] for s in second["steps"]],[s["loss"] for s in resumed["steps"]])
                save_state(Path(d),"test",b.state([first,resumed]))
                self.assertEqual(len(read_state(Path(d),"test")["epochs"]),2)
                preds=infer(a.model,data,cfg)
                self.assertEqual(list(map(len,preds)),data.ns)
                self.assertEqual(preds,infer(b.model,data,cfg))
                head=read_json(Path(d)/"head.json")
                f=Path(d)/head["slot"]
                with f.open("ab") as corrupt: corrupt.write(b"changed")
                with self.assertRaises(ValueError): read_state(Path(d),"test")

    def test_safe_full_batch_gradient_accumulation(self):
        cfg=replace(spec("safe_lstm","safe512"),hidden=4)
        data=stage(self.src,self.rows,cfg,"cpu",phase="train")
        a=Engine(cfg,8,0,"cpu")
        b=Engine(cfg,8,0,"cpu")
        full=a.epoch(data,1,micro=64)
        split=b.epoch(data,1,micro=3)
        self.assertEqual(len(split["steps"]),1)
        self.assertEqual(split["steps"][0]["microbatches"],4)
        self.assertAlmostEqual(full["steps"][0]["loss"],split["steps"][0]["loss"],places=5)
        for p,q in zip(a.model.parameters(),b.model.parameters()):
            torch.testing.assert_close(p,q,rtol=1e-5,atol=1e-6)

    def test_stable_serialization(self):
        with tempfile.TemporaryDirectory() as d:
            file=Path(d)/"trace.jsonl.gz"
            data=[dict(measure=0.,case=1),dict(measure=1.,case=2)]
            a=write_records(file,data)
            b=write_records(file,data)
            self.assertEqual(a,b)
            self.assertEqual(list(records(file)),data)
            with self.assertRaises(ValueError): save_json(Path(d)/"bad.json",{"k":float("nan")})
