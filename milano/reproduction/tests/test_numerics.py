"""Small fixtures only. No scores here are Table 1 observations."""
import unittest
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

import milano
import score
from warp import TimeWarp, inverse


class Numerics(unittest.TestCase):
    def test_support(self):
        a = np.zeros((100,100))
        a[12,80] = 1.
        h = score.occupancy(np.array([[.61, -.75], [-1, -1], [1,1], [1.00001,1]]))
        self.assertEqual(h.sum(),3)
        self.assertEqual(h[12,80],1)
        self.assertEqual(h[0,0],1)
        self.assertEqual(h[-1,-1],1)
        self.assertAlmostEqual(score.score([[.61,-.75]], score.smooth(a))["rho"],1.)
        self.assertLess(score.score([[-.75,.61]], score.smooth(a))["rho"],0)

    def test_disc_and_denominator(self):
        # Exact vertical radius in binary64 after subtraction.
        positions = [[.19,.03],[.19,.13],[.19,.130001],[2,1],[.19,.03]]
        t = np.zeros((100,100))
        t[76,80] = 1
        z = score.score(positions, t)
        self.assertEqual([z[k] for k in ("inside","n","inside_pct","histogram_n","entries")],
                         [3,5,60.0,4,2])

    def test_kernel(self):
        arr = np.random.default_rng(682).random((100,100))
        np.testing.assert_allclose(gaussian_filter(arr, 1.5), score.smooth(arr), atol=1e-14,rtol=0)
        np.testing.assert_allclose(score.reconstruct(arr), milano.make_target(arr), atol=1e-17,rtol=0)
        self.assertEqual(int((milano.make_target(arr) == 0).sum()),73)

    def test_latent(self):
        x = milano.latent().reshape(127,200,2)
        np.testing.assert_array_equal(x, x[:,::-1])
        np.testing.assert_allclose((x[:,:100]**2).sum(-1)[0],
                                   .05**2+(1-.05**2)*(np.arange(100)+.5)/100, atol=1e-15)
        self.assertTrue(np.array_equal(x.reshape(-1,2), milano.latent(42)))
        self.assertFalse(np.array_equal(x.reshape(-1,2), milano.latent(21)))

    def test_inverse_and_warp(self):
        np.testing.assert_allclose(inverse(np.array([0,.5,.5,1.]), np.arange(4),
                                           np.array([0.,.25,.5,.75,1.])), [0,.5,2,2.5,3])
        v = TimeWarp(milano.make_target(np.ones((100,100)))).sample(52,2,20)
        self.assertEqual(v.shape,(80,2))
        self.assertTrue(np.max(np.linalg.norm(v,axis=-1)) < 1+1e-12)
        np.testing.assert_allclose(v[1:20],v[39:20:-1],atol=1e-12)
        np.testing.assert_allclose(v[[0,40]],0.)

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            milano.read_grid(b"bad")
        target = milano.make_target(np.ones((100,100)))
        for bad in ([], [[1,np.nan]], [[2,2]], [[0,0,0]]):
            with self.assertRaises(ValueError):
                score.score(bad, target)
        with self.assertRaises(ValueError):
            score.pearson(np.ones((3,3)),np.arange(9).reshape(3,3))


if __name__ == '__main__':
    unittest.main(verbosity=2)
