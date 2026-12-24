"""Golden controls for calibration roles, discrete alarms and paired uncertainty."""
import copy
import unittest
from hns.spec import partition, spec
from hns.report import panels, summarize, layout, validate_rows, calibration_groups
from hns.metrics import score,Outcome


def examples(seed,method):
    cfg=spec(method)
    rows=[]
    for r in partition(seed):
        if r.role=="train": continue
        good=r.episode%3!=0
        t=17
        n=(t+cfg.width-1)//cfg.width
        if method=="safe_mlp":
            # Identical trajectories make >= differ from > under zero spread.
            seq=[j*.25 for j in range(1,n+1)]
        elif method=="hide_seek":
            seq=[.5]*n if good else [.2]*(n-1)+[.6]
        else:
            seq=[.5]*n if good else [.9]+[.2]*(n-1)
        rows.append(dict(partition=seed,task=r.task,episode=r.episode,role=r.role,success=good,
                         T=t,width=cfg.width,method=method,arm="primary",scores=seq))
    return rows


class Report(unittest.TestCase):
    def test_uniform_identity(self):
        self.assertEqual(layout("uniform"),
                         {"hide_seek":("primary","hide_seek"),"uniform":("uniform","hide_seek")})
        self.assertEqual(layout("shared4")["safe_lstm"],("shared4","safe_lstm"))
        self.assertEqual(layout("shared4")["hide_seek"],("primary","hide_seek"))

    def test_seen_unseen_calibration_dependencies(self):
        eligible=examples(1,"hide_seek")
        for role,src in (("seen","cal"),("unseen","seen")):
            a,b=calibration_groups(eligible,role,partition(1))
            self.assertTrue(all(r["role"]==src and r["success"] for r in a+b))
            self.assertEqual(len(a),3*len(a+b)//10)
            self.assertEqual(len(a+b),sum(r["role"]==src and r["success"] for r in eligible))
            self.assertEqual((a,b),calibration_groups(eligible[::-1],role,partition(1)))
        main=panels({"hide_seek":eligible},partition(1))
        changed=copy.deepcopy(eligible)
        for r in changed:
            if r["role"]=="unseen":
                r["scores"]=[.015]*(len(r["scores"])+1)
                r["T"]+=4
        self.assertEqual(main["bands"],panels({"hide_seek":changed},partition(1))["bands"])

    def test_complete_crossings(self):
        cases=[]
        for seed in range(3):
            rows={m:examples(seed,m) for m in layout("primary")}
            out=panels(rows,partition(seed))
            cases.extend(out["panels"])
            self.assertEqual(len(out["bands"]),18)
            self.assertEqual(len(out["alarms"]),255*3*3)
            for r in out["alarms"]:
                if r["method"]=="hide_seek" and not r["success"]:
                    self.assertEqual((r["first_alarm"],r["native_window"],r["T"]),(17,5,17))
                    self.assertEqual(r["failure_credit"],0.)
                if r["method"]=="safe_mlp":
                    self.assertEqual(r["first_alarm"],1)
            strict=panels(rows,partition(seed),"strict_crossing")
            self.assertTrue(all(r["first_alarm"] is None for r in strict["alarms"]
                                if r["method"]=="safe_mlp"))
        result=summarize(cases,"primary",synthetic=True)
        self.assertEqual((len(result["estimates"]),len(result["paired"])),(18,12))
        self.assertIsNone(result["verdict"])
        self.assertTrue(all("paper" not in e for e in result["estimates"]))
        self.assertTrue(all(p["sd_sample"]==0 for p in result["paired"]))
        with self.assertRaises(ValueError): summarize(cases[:-1],"primary",synthetic=True)
        with self.assertRaises(ValueError): summarize(cases+[cases[0]],"primary",synthetic=True)

    def test_matched_metadata_and_bad_scores(self):
        a=examples(2,"hide_seek")
        b=examples(2,"safe_lstm")
        validate_rows(a,partition(2),spec("hide_seek"))
        for bad in (dict(scores=[]),dict(success=1),dict(role="train"),dict(width=1),dict(T=0),
                    dict(partition=0),dict(arm="uniform"),dict(task=True),dict(scores=[float("nan")]*5),
                    dict(scores=[1.01]*5)):
            with self.assertRaises(ValueError):
                validate_rows([a[0]|bad]+a[1:],partition(2),spec("hide_seek"))
        with self.assertRaises(ValueError): validate_rows(a+a[:1],partition(2),spec("hide_seek"))
        with self.assertRaises(ValueError): validate_rows(a[1:],partition(2),spec("hide_seek"))
        b[0]["success"]=not b[0]["success"]
        with self.assertRaises(ValueError): panels({"hide_seek":a,"safe_lstm":b},partition(2))

    def test_micro_accuracy_timing(self):
        d=score([Outcome(False,8,2),Outcome(False,9,None),Outcome(True,5,3),
                 Outcome(True,4,None),Outcome(True,5,None)])
        self.assertAlmostEqual(d["bACC"],(.5+2/3)/2)
        self.assertAlmostEqual(d["wACC"],.6)
        self.assertAlmostEqual(d["TWA"],(.75/2+2/3)/2)
