"""Independent vectorized implementation of the Table 1 time-warp adapter.

No learning step. The distribution fixes both the probability of a curved
excursion and the speed along it. The release uses a unit disc in a square.
"""
from __future__ import annotations

import numpy as np
from scipy.integrate import cumulative_trapezoid
from scipy.interpolate import RegularGridInterpolator

TAU = 2 * np.pi
BEND = np.pi / 5


def inverse(cdf, axis, quantiles):
    """Right-biased inverse with the released near-flat segment fallback."""
    hi = np.searchsorted(cdf, quantiles, side="right").clip(1, len(cdf)-1)
    lo = hi - 1
    mass = cdf[hi] - cdf[lo]
    t = np.divide(quantiles-cdf[lo], mass, out=np.ones_like(quantiles),
                  where=np.abs(mass) >= 1e-10)
    return np.where(np.abs(mass) < 1e-10, axis[hi], axis[lo] + t*(axis[hi]-axis[lo]))


class TimeWarp:
    def __init__(self, pmf, *, legacy=False):
        # Two interpolants are intentional. The released polar planner first
        # evaluates its rate map on a regular (radius, angle) lookup table.
        nodes = np.linspace(-1, 1, len(pmf))
        spacing = 2/(len(nodes)-1)
        interp = RegularGridInterpolator((nodes, nodes), pmf/spacing**2,
                                         fill_value=0, bounds_error=False)
        radius = np.linspace(0, 1, 100)
        theta = np.linspace(0, TAU, 200)
        r = radius[:, None]
        polar = interp((r*np.sin(theta), r*np.cos(theta)))
        polar /= np.sum(polar*r*radius[1]*theta[1])
        self.phase = np.linspace(0, 1, 100)
        self.starts = np.linspace(0 if legacy else -.1*np.pi, TAU, 200)
        self.legacy = legacy
        s = self.phase
        path_r = s if legacy else s*s
        path_t = (self.starts[:, None] + BEND*s) % TAU
        density = RegularGridInterpolator((radius, theta), polar)((path_r, path_t))
        jacobian = path_r if legacy else 2*s*path_r
        weighted = density * jacobian
        mass = np.trapezoid(weighted, dx=s[1], axis=1)
        cdf = cumulative_trapezoid(weighted, dx=s[1], axis=1, initial=0.)
        self.clocks = np.divide(cdf, mass[:, None], out=np.tile(s, (len(mass), 1)),
                                where=mass[:, None] > 1e-10)
        start_pdf = mass / np.trapezoid(mass, x=self.starts)
        self.prob = cumulative_trapezoid(start_pdf, dx=self.starts[1]-self.starts[0], initial=0.)
        self.prob /= self.prob[-1]

    def sample(self, key, cycles=64, per_leg=200):
        u = np.random.default_rng(key).random(cycles)
        starts = inverse(self.prob, self.starts, u)
        ids = np.floor((starts-self.starts[0])/np.ptp(self.starts) *
                       (len(self.starts)-1)).astype(int).clip(0, len(self.starts)-1)
        q = np.arange(per_leg) / per_leg
        quantiles = np.r_[q, 1-q]
        s = np.stack([inverse(self.clocks[j], self.phase, quantiles) for j in ids])
        r = s if self.legacy else s*s
        theta = (starts[:, None] + BEND*s) % TAU
        return np.stack([r*np.cos(theta), r*np.sin(theta)], axis=-1).reshape(-1, 2)
