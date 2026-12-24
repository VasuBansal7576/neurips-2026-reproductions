"""Full public entry point, on deterministic small-dimensional numerical controls only."""
from __future__ import annotations
import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

from hns.__main__ import main
from hns.persist import read_json, records,digest


class Runner(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)
        self.data=self.base/"sim.npz"
        self.out=self.base/"outputs"
        self.call("fixture","--data",self.data)

    def call(self,*args):
        f=io.StringIO()
        with contextlib.redirect_stdout(f):
            main(list(map(str,args)))
        text=f.getvalue()
        self.assertTrue(text)
        return text

    def start(self,cmd,*extras):
        return self.call(cmd,"--data",self.data,"--out",self.out,"--fixture","--unbilled",
                         "--device","cpu","--wall-seconds","100","--partition","0",*extras)

    def test_setup_and_train_only_smoke(self):
        text=self.start("dry")
        self.assertIn("dry_complete",text)
        self.assertFalse((self.out/"primary").exists())
        text=self.start("smoke","--smoke-epochs","3")
        self.assertIn("smoke_complete",text)
        timing=read_json(self.out/"_smoke"/"primary"/"p0"/"timing.json")
        self.assertEqual(set(timing["methods"]),{"hide_seek","safe_lstm","safe_mlp"})
        for result in timing["methods"].values():
            self.assertEqual(result["train_n"],210)
            self.assertEqual(len(result["epoch_seconds"]),3)
            self.assertEqual(result["updates_per_epoch"],4)
            self.assertGreater(result["conservative_seconds_per_partition"],result["projected_seconds_per_partition"])
            self.assertEqual(result["pilot_panels"],6)
        self.assertFalse((self.out/"primary").exists())
        self.assertFalse((self.out/"_checkpoints").exists())
        self.assertIn("TRAIN ONLY",timing["scope"])

    def test_separate_fit_predict_and_resume(self):
        args=("--method","hide_seek")
        folder=self.out/"primary"/"p0"/"hide_seek"
        self.start("fit",*args,"--until-epoch","1")
        self.assertFalse((folder/"fit.json").exists())
        with self.assertRaises(ValueError): self.start("predict",*args)
        with self.assertRaises(ValueError): self.start("fit",*args)
        self.start("fit",*args,"--resume")
        self.assertTrue((folder/"fit.json").exists())
        self.assertFalse((folder/"predict.json").exists())
        self.start("predict",*args)
        scores=folder/"scores.jsonl.gz"
        before=digest(scores)
        rows=list(records(scores))
        self.assertEqual(len(rows),290)
        self.assertEqual({r["role"] for r in rows},{"cal","seen","unseen"})
        self.assertEqual({r["width"] for r in rows},{4})
        self.start("run",*args,"--resume")
        self.assertEqual(digest(scores),before)
        with scores.open("ab") as f: f.write(b"tamper")
        with self.assertRaises(ValueError): self.start("run",*args,"--resume")

    def test_no_silent_substitutions(self):
        with self.assertRaises(ValueError): self.start("smoke","--arm","safe-last")
        with self.assertRaises(ValueError): self.start("smoke","--arm","shared4","--method","hide_seek")
        with self.assertRaises(ValueError): self.start("run","--arm","primary","--safe-alt",self.data)
        with self.assertRaises(ValueError): self.start("run","--arm","primary","--until-epoch","1")
        with self.assertRaises(ValueError): self.start("smoke","--smoke-epochs","1")
        with self.assertRaises(ValueError): self.start("run","--resume","--arm","primary","--micro-batch","8")
