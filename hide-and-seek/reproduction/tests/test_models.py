import copy
from dataclasses import replace
import unittest
import torch
from hns.spec import spec
from hns.models import Detector, optimizer, detector_loss, contrastive, score_logits
from tests.oracle import slow_loss, slow_scores, oracle_step


def controls():
    torch.manual_seed(7)
    x=torch.randn((4,20,6),dtype=torch.float64)
    # Time-varying drift, intermittent peak, padding extremes, shorter-than-context prefix.
    x[0,10:,2]+=1.7
    x[0,16:,1]-=3.1
    x[1,4,4]+=6.
    lens=torch.tensor([20,7,18,3])
    for row,n in zip(x,lens): row[n:]=200.
    y=torch.tensor([True,True,False,False])
    return x,lens,y


class DetectorChecks(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(1)
        torch.use_deterministic_algorithms(True)
        self.x,self.n,self.y=controls()

    def test_forward_gradient_update(self):
        for method,arm,epoch in [("hide_seek","primary",50),("hide_seek","primary",51),
                                 ("safe_mlp","primary",1),("safe_lstm","primary",1),
                                 ("hide_seek","full-context",51),("hide_seek","uniform",51)]:
            with self.subTest(method=method,arm=arm,epoch=epoch):
                cfg=replace(spec(method,arm),hidden=5)
                model=Detector(6,cfg).double()
                other=copy.deepcopy(model)
                fast=optimizer(model,cfg)
                slow=oracle_step(other,cfg)
                a=self.x.clone().requires_grad_()
                b=self.x.clone().requires_grad_()
                logits=model(a)
                predictions=score_logits(logits,cfg)
                for row,s,n in zip(a,predictions,self.n.tolist()):
                    torch.testing.assert_close(s[:n],slow_scores(other,row[:n],cfg),atol=1e-12,rtol=1e-11)
                result,stats=detector_loss(model,logits,self.n,self.y,cfg,epoch,(16,7))
                target=slow_loss(other,b,self.n.tolist(),self.y.tolist(),cfg,epoch,(16,7))
                torch.testing.assert_close(result,target,rtol=1e-11,atol=1e-12)
                self.assertFalse(stats.requires_grad)
                result.backward()
                target.backward()
                torch.testing.assert_close(a.grad,b.grad,rtol=1e-10,atol=1e-12)
                for grad,n in zip(a.grad,self.n): self.assertTrue(torch.all(grad[n:]==0))
                for p,q in zip(model.parameters(),other.parameters()):
                    torch.testing.assert_close(p.grad,q.grad,rtol=1e-10,atol=1e-12)
                fast.step()
                slow.step()
                for p,q in zip(model.parameters(),other.parameters()):
                    torch.testing.assert_close(p,q,rtol=1e-9,atol=1e-11)

    def test_no_future_or_forgotten_prefix(self):
        for name in ("hide_seek","safe_lstm","safe_mlp"):
            cfg=replace(spec(name),hidden=4)
            m=Detector(6,cfg).double()
            baseline=score_logits(m(self.x),cfg)
            alt=self.x.clone()
            alt[:,11:]=-(alt[:,11:]+20.)
            perturbed=score_logits(m(alt),cfg)
            torch.testing.assert_close(baseline[:,:11],perturbed[:,:11],rtol=0,atol=0)
            if name=="hide_seek":
                alt=self.x.clone()
                alt[:,:4]=-4.
                after=score_logits(m(alt),cfg)
                self.assertTrue(torch.equal(baseline[:,19],after[:,19]))
                self.assertFalse(torch.equal(baseline[:,18],after[:,18]))

    def test_exact_hinges_and_ties(self):
        # Exact binary fractions. Largest increase tied at steps 2 and 3 for failure 0.
        s=torch.tensor([[.375,.5,.625,.5],[.625,.5,.125,1.],[.25,.25,.75,.5],[.125,1.,1.,1.]],
                       dtype=torch.float64,requires_grad=True)
        lens=torch.tensor([4,3,4,1])
        outer,inner,j=contrastive(s,lens,spec("hide_seek"))
        self.assertAlmostEqual(outer.item(),1-.625+(.75+.125)/2)
        self.assertAlmostEqual(inner.item(),(.2-(.5+.625+.5)/3+.375+.2-(.5+.125)/2+.625)/2)
        self.assertEqual(j.tolist(),[2,2])
        self.assertFalse(j.requires_grad)
        (outer+inner).backward()
        self.assertTrue(torch.all(s.grad[3,1:]==0))
        self.assertEqual(s.grad[1,3].item(),0.)

    def test_logit_stability_and_cumulative_bounds(self):
        cfg=replace(spec("safe_lstm"),hidden=4,l2=0)
        model=Detector(6,cfg)
        predictions=torch.tensor([[-400.,-400.],[400.,400.]],requires_grad=True)
        loss,_=detector_loss(model,predictions,torch.tensor([2,2]),torch.tensor([True,False]),cfg,1,(1,1))
        self.assertEqual(loss.item(),400.)
        loss.backward()
        self.assertTrue(torch.isfinite(predictions.grad).all())
        z=torch.tensor([[-99.,0.,99.]])
        self.assertEqual(score_logits(z,spec("safe_mlp")).tolist(),[[0.,.5,1.5]])
