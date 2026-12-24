"""Constructed examples for the post-hoc exact-zero mask. No detector fitting."""
from pathlib import Path
import random
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
if (ROOT/"scripts/release/templates").is_dir():
    sys.path.insert(0,str(ROOT/"scripts/release/templates"))
from zero_spread import calibrate, crossing, UndefinedMask, compare_events, replacement, assess


class ZeroSpread(unittest.TestCase):
    def test_mask_refits_calibration_on_original_clock(self):
        a=[[0.,0.,1.],[0.,1.,1.]]
        b=[[1e-8,.5,1.]]
        ordinary=calibrate(a,b,"0.20")
        self.assertEqual(ordinary["zero"],[0,2])
        self.assertEqual(ordinary["h"],1.)
        reduced=calibrate(a,b,"0.20",ordinary["zero"])
        self.assertEqual(reduced["h"],0.)
        self.assertEqual(reduced["thresholds"],[None,.5,None])
        self.assertEqual(crossing([1e-8,.5,1.,1.],ordinary["thresholds"]),(1,True))
        self.assertEqual(crossing([1e-8,.5,1.,1.],reduced["thresholds"]),(2,True))
        self.assertEqual(crossing([0.,.2,1.,1.],reduced["thresholds"]),(None,False))
        self.assertEqual(crossing([0.,.5,.8],[None,.7]),(3,False))

    def test_no_columns_and_no_changes(self):
        with self.assertRaises(UndefinedMask):
            calibrate([[.1],[.1]],[[.2]],"0.15",[0])
        a=[[.1,.2],[.3,.4]]
        b=[[.5,.1,.1],[.4,.3]]
        ordinary=calibrate(a,b,"0.25")
        self.assertEqual(ordinary["zero"],[])
        self.assertEqual(calibrate(a,b,"0.25",[]),ordinary)
        self.assertEqual(len(ordinary["thresholds"]),3)
        # Nonzero spread stays eligible even if adding epsilon rounds to epsilon.
        almost=calibrate([[0.],[1e-30]],[[.2]],"0.15")
        self.assertEqual(almost["zero"],[])

    def test_first_alarm_counts(self):
        rows=[dict(T=11,width=4,success=y,scores=s) for y,s in [
            (False,[1.,.6,.1]),(False,[0.,.3,.7]),(False,[.6,.7,.9]),
            (True,[1.,.8,.7]),(True,[0.,.2,.2])]]
        old=assess(rows,[.8,.7,.8])
        new=assess(rows,[None,.65,.65])
        self.assertEqual([e.first_alarm for e in old["events"]],[4,None,8,4,None])
        self.assertEqual([e.first_alarm for e in new["events"]],[None,11,8,8,None])
        self.assertEqual(new["events"][1].failure_credit(),0)
        counts=compare_events(old["events"],new["events"])
        self.assertEqual((counts["gained_TP"],counts["lost_TP"],counts["later_both"]),(1,1,1))
        self.assertEqual((counts["decision_changed"],counts["endpoint_changed"]),(2,3))
        self.assertEqual(old["tied"],1)

    def test_independent_arithmetic_on_short_and_unequal_panels(self):
        rng=random.Random(27)
        for _ in range(16):
            a=[[.3]+[rng.random() for _ in range(rng.randint(2,10))] for _ in range(12)]
            b=[[rng.random() for _ in range(rng.randint(2,11))] for _ in range(19)]
            for level in ("0.15","0.20","0.25"):
                regular=calibrate(a,b,level)
                self.assertIn(0,regular["zero"])
                masked=calibrate(a,b,level,regular["zero"])
                self.assertIsNone(masked["thresholds"][0])

    def test_replacement_bound(self):
        stats=replacement([.12,-.01,.08],.3,.5)
        self.assertAlmostEqual(stats["gap"],.19/3)
        self.assertAlmostEqual(stats["masked_gap"],-.01/3)
        self.assertAlmostEqual(stats["minimum"],(.19+.3-1)/3)
        self.assertAlmostEqual(stats["maximum"],(.19+.3)/3)
        with self.assertRaises(ValueError):
            replacement([.12,-.01,.08],1.5,.5)
