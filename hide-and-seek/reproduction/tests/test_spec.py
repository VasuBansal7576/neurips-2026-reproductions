import unittest
from collections import Counter
from dataclasses import replace
from hns.splits import load
from hns.spec import spec, methods, pilot_roles, schedule, partition, lock


class Protocol(unittest.TestCase):
    def test_constants(self):
        self.assertEqual(lock()["partitions"],[0,1,2])
        self.assertEqual(methods("primary"),("hide_seek","safe_mlp","safe_lstm"))
        h,m,l=[spec(m) for m in methods("primary")]
        self.assertEqual((h.context,h.width,h.batch,h.epochs,h.warmup,h.lr,h.weight_decay),
                         (16,4,64,300,50,5e-4,.1))
        self.assertEqual((m.l2,l.l2,m.lr,l.lr,m.epochs,l.epochs),(.01,1.,.0001,.0001,1000,1000))
        for arm in ("shared4","safe-last","safe512"):
            self.assertEqual(methods(arm),("safe_mlp","safe_lstm"))
            with self.assertRaises(ValueError): spec("hide_seek",arm)
        self.assertEqual(spec("safe_mlp","shared4").width,4)
        self.assertEqual(spec("safe_mlp","shared4").stream,"hns")
        self.assertEqual(spec("safe_lstm","safe-last").stream,"last")
        self.assertEqual(spec("hide_seek","swap").stream,"safe")
        self.assertEqual(spec("safe_lstm","swap").stream,"hns")
        self.assertEqual(spec("safe_lstm","safe512").batch,512)
        self.assertIsNone(spec("hide_seek","full-context").context)
        self.assertEqual(spec("hide_seek","uniform"),replace(h,arm="uniform",objective="bce_logits"))
        with self.assertRaises(ValueError): spec("safe_lstm","untested")

    def test_realistic_train_only_pilot(self):
        for seed in (0,1,2):
            rows=partition(seed)
            train=[r for r in rows if r.role=="train"]
            pilot=pilot_roles(rows)
            self.assertEqual({r.key for r in train},{r.key for r in pilot})
            self.assertEqual(Counter(x.role for x in pilot),dict(train=90,cal=25,seen=35,unseen=60))
            self.assertFalse({r.task for r in pilot if r.role=="unseen"} &
                             {r.task for r in pilot if r.role!="unseen"})
            self.assertTrue(all(r.seed==seed for r in pilot))
        with self.assertRaises(ValueError): partition(-1)

    def test_exact_epoch_size_and_balance(self):
        train=[r for r in partition(1) if r.role=="train"]
        fail=[(i%11==0) for i in range(len(train))]
        for m in methods("primary"):
            cfg=spec(m)
            batches=schedule(train,fail,cfg,3)
            self.assertEqual(batches,schedule(train,fail,cfg,3))
            self.assertNotEqual(batches,schedule(train,fail,cfg,4))
            self.assertEqual(len(batches),4)
            if m=="hide_seek":
                for b in batches:
                    self.assertEqual([fail[i] for i in b],[True]*32+[False]*32)
                self.assertEqual(batches,schedule(train,fail,spec(m,"uniform"),3))
                # The first shuffled cycle never repeats an index.
                self.assertEqual(len(set(batches[0][:20])),20)
            else:
                self.assertEqual(list(map(len,batches)),[64,64,64,18])
                self.assertEqual(sorted(sum(batches,[])),list(range(210)))
                self.assertEqual(batches,schedule(train,fail,spec("safe_lstm"),3))
        with self.assertRaises(ValueError): schedule(train,[False]*210,spec("hide_seek"),1)
        with self.assertRaises(ValueError): schedule(load()[:210],fail,spec("safe_mlp"),1)
        with self.assertRaises(ValueError): schedule(train,fail,spec("safe_mlp"),0)
