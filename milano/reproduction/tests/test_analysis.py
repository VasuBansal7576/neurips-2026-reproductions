"""Engineering fixtures, never treated as benchmark observations."""
import unittest
import json
import numpy as np

import analysis as a
from diagnostics import geometry
from score import score


def fake():
    return {m:[dict(seed=s, rho=v["rho"][0], inside_pct=v["inside_pct"][0]) for s in a.SEEDS]
            for m,v in a.REPORTED.items()}


class Analysis(unittest.TestCase):
    def test_compatibility_and_direction_are_separate(self):
        z=fake()
        result=a.assess(z)
        self.assertEqual(result["verdict"],"verified")
        self.assertTrue(result["direction_supported"])
        for r in z["warp"]: r["rho"]=.80
        d=a.assess(z)
        self.assertTrue(d["direction_supported"])
        self.assertFalse(d["four_compatible_means"])
        self.assertEqual(d["verdict"],"inconclusive")
        for r in z["cfm"]: r["inside_pct"]=1.
        self.assertFalse(a.assess(z)["direction_supported"])

    def test_missing_label_never_passes(self):
        z=fake()
        z["cfm"].pop()
        with self.assertRaises(ValueError):
            a.assess(z)
        z=fake()
        z["warp"].reverse()
        with self.assertRaises(ValueError): a.assess(z)

    def test_paired_interval_and_spread(self):
        z=fake()
        for r,delta in zip(z["cfm"],[.02,.04,.06],strict=True): r["rho"]=.69+delta
        v=a.contrast(z)["rho_gain"]
        self.assertAlmostEqual(v["mean"],.04)
        self.assertAlmostEqual(v["sample_sd"],.02)
        self.assertAlmostEqual(v["sd"],np.sqrt(2/3)*.02)
        self.assertAlmostEqual(v["descriptive_95_t_df2"][0],.04-4.302652729749462*.02/np.sqrt(3))
        self.assertEqual(v["positive_pairs"],3)
        self.assertFalse(a.assess(z)["four_compatible_means"])

    def test_cycle_cuts(self):
        latent=np.column_stack([np.arange(25400),np.zeros(25400)])
        baseline=np.column_stack([np.arange(25600),np.zeros(25600)])
        np.testing.assert_array_equal(a.matched(latent,"cfm")[:,0],np.arange(12800))
        np.testing.assert_array_equal(a.matched(baseline,"warp")[:,0],np.arange(0,25600,2))

    def test_interpolation_keeps_boundaries_separate(self):
        pos=np.array([[-.01,.03],[.39,.03],[-.01,.03],[-.01,.03]])
        answer=geometry(pos,2)
        for label in ("within_cycle","between_cycles"):
            self.assertEqual(answer[label]["hidden_crossings"],1)
            self.assertAlmostEqual(answer[label]["strictly_inside_length"],.20)
        tangent=np.array([[-.01,.13],[.39,.13]])
        self.assertEqual(geometry(tangent,2)["within_cycle"]["hidden_crossings"],0)

    def test_target_and_all_native_pilot_records(self):
        expected=json.loads((a.ROOT/"provenance/pilot-observations.json").read_text())
        t=np.load(a.ROOT/"data/target.npy",allow_pickle=False)
        for record in expected.values():
            self.assertEqual(a.digest(t),record["summary"]["target"]["pmf_sha256_float64_le"])
            self.assertEqual([r["step"] for r in record["steps"]],list(range(1,33)))
        self.assertEqual(int((t==0).sum()),73)

    def test_cross_platform_roundoff_is_not_an_integer_tolerance(self):
        a.compare_json({"rho":.4},{"rho":.4000000000001})
        for measured in (4.,5,True):
            with self.assertRaises(ValueError): a.compare_json({"hits":4},{"hits":measured})


if __name__=="__main__":
    unittest.main(verbosity=2)
