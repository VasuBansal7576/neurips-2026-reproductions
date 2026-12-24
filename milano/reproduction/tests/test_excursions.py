"""Small tests for signs and sample definitions. No benchmark estimates."""
import unittest
from excursions import differences
from analysis import matched
import numpy as np


class DrawControl(unittest.TestCase):
    def test_advantage_signs(self):
        def trial(corr,rate):
            return dict(angle_seed=1001,rho=corr,inside_pct=rate)
        d=differences(trial(.7,.1),trial(.6,.4),trial(.5,1.2),trial(.55,1.0))
        keys=["native","learned_minus_prefix","equal_count","warp_even_minus_full"]
        np.testing.assert_allclose([d["rho_gain"][k] for k in keys],[.15,.10,.10,-.05])
        np.testing.assert_allclose([d["reduction_pp"][k] for k in keys],[.9,.3,.8,-.2])

    def test_reject_other_draw(self):
        r=dict(angle_seed=1001,rho=.1,inside_pct=2.)
        with self.assertRaisesRegex(ValueError,"Misaligned draw"):
            differences(r,r,r,{**r,"angle_seed":1002})

    def test_keep_whole_excursions(self):
        for kind,cycles,size,stride in (("cfm",127,200,1),("warp",64,400,2)):
            sample=np.column_stack((np.repeat(np.arange(cycles),size),np.tile(np.arange(size),cycles)))
            selected=matched(sample,kind).reshape(64,200,2)
            np.testing.assert_array_equal(selected[:,:,0],np.broadcast_to(np.arange(64)[:,None],(64,200)))
            np.testing.assert_array_equal(selected[:,:,1],np.tile(np.arange(0,size,stride),(64,1)))


if __name__=="__main__":unittest.main()
