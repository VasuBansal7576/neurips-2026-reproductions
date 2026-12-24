"""Constrained forward-only checks at the study's feature and hidden dimensions."""
import unittest
from dataclasses import replace
import torch
from hns.models import Detector,score_logits
from hns.spec import METHODS,spec
from hns.training import configure
from hns.report import validate_rows
from hns.splits import Assignment


class RealisticDimensions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configure("cpu")

    @torch.inference_mode()
    def test_fp32_endpoints_at_4096_by_256(self):
        torch.manual_seed(19)
        x=torch.randn(2,19,4096).half().float()/3
        x[0,10:,23]+=1.8
        x[1,16,55]-=1.7
        for method in METHODS:
            cfg=spec(method)
            model=Detector(4096,cfg).eval()
            want=1049089 if method=="safe_mlp" else 4458753
            self.assertEqual(sum(p.numel() for p in model.parameters()),want)
            scores=score_logits(model(x),cfg)
            self.assertEqual(tuple(scores.shape),(2,19))
            for t in (1,15,16,17,19):
                if method=="safe_mlp":
                    vals=model.head(torch.relu(model.backbone(x[:,:t]))).squeeze(-1).sigmoid()
                    oracle=vals.sum(1)
                else:
                    begin=0 if method=="safe_lstm" else max(0,t-16)
                    _,(h,_)=model.backbone(x[:,begin:t])
                    oracle=model.head(h[0]).squeeze(-1).sigmoid()
                torch.testing.assert_close(scores[:,t-1],oracle,atol=2e-6,rtol=1e-5)

    @torch.inference_mode()
    def test_fp32_raw_520_clock_cumulative_prefix(self):
        torch.manual_seed(22)
        cfg=spec("safe_mlp")
        logits=torch.stack((torch.full((520,),25.),torch.randn(520)*9,torch.linspace(-70,40,520)))
        actual=score_logits(logits,cfg)
        reference=logits.sigmoid().double().cumsum(1)
        torch.testing.assert_close(actual.double(),reference,rtol=1.5e-6,atol=2e-5)
        roles=[Assignment(0,0,i,"unseen",i,i) for i in range(3)]
        rows=[dict(task=0,episode=i,partition=0,role="unseen",arm="primary",method="safe_mlp",
                   success=True,T=520,width=1,scores=v.tolist()) for i,v in enumerate(actual)]
        validate_rows(rows,roles,cfg)
        rows[2]["scores"][4]=1.5
        with self.assertRaises(ValueError): validate_rows(rows,roles,cfg)
