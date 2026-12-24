"""Independent, NumPy-only replay. Never imports the training or reference code."""
from __future__ import annotations

import numpy as np


def smooth(array, sigma=1.5):
    """Explicit separable convolution, half-sample symmetric, like ndimage reflect."""
    rad = int(4*sigma + .5)
    v = np.arange(-rad, rad + 1, dtype="float64")
    w = np.exp(-.5 * (v / sigma)**2)
    w /= w.sum()
    a = np.asarray(array, dtype="float64")
    for _ in range(2):
        buf = np.pad(a, ((rad, rad), (0, 0)), mode="symmetric")
        a = sum(g * buf[j:j+len(a)] for j, g in enumerate(w)).T
    return a


def reconstruct(grid):
    """Separate implementation of the smoothed, site-masked target."""
    a = smooth(grid)
    a[a < 1e-12] = 1e-12
    y, x = np.indices(a.shape)
    a[((x*2/99 - 1 - 0.19)**2 + (y*2/99 - 1 - 0.03)**2) < 0.10**2] = 0
    return a / a.sum()


def occupancy(xy, n=100):
    """Use explicit edges so an internal boundary belongs to the next bin."""
    unit = (xy+1.0) * .5
    valid = np.all((unit >= 0) & (unit <= 1), axis=1)
    edges = np.linspace(0, 1, n+1)
    x, y = np.searchsorted(edges[1:-1], unit[valid], side="right").T
    return np.bincount(y*n+x, minlength=n*n).reshape(n, n)


def pearson(a, b):
    if a.shape != b.shape:
        raise ValueError("Target and occupancy shapes differ")
    x, y = a - a.mean(), b - b.mean()
    denominator = np.sqrt(np.sum(x*x) * np.sum(y*y))
    if denominator == 0 or not np.isfinite(denominator):
        raise ValueError("Undefined Pearson score")
    return float((x*y).sum() / denominator)


def in_disc(xy):
    d = xy - np.array([.19, .03])
    return np.sqrt(np.sum(d*d, axis=1)) <= .10


def score(xy, target, *, return_grid=False):
    xy = np.asarray(xy, dtype=np.float64)
    if xy.ndim != 2 or xy.shape[1] != 2 or len(xy) == 0 or not np.isfinite(xy).all():
        raise ValueError("Expected a finite, nonempty N by 2 trajectory")
    if target.shape not in ((100, 100), (50, 50)) or not np.isfinite(target).all() or \
            target.min() < 0 or not np.isclose(target.sum(), 1, rtol=0, atol=2e-12):
        raise ValueError("Invalid target PMF")
    h = occupancy(xy, len(target))
    nbin = int(h.sum())
    if nbin == 0:
        raise ValueError("No in-square histogram points")
    achieved = smooth(h)
    achieved /= achieved.sum()
    hits = in_disc(xy)
    inside = int(np.count_nonzero(hits))
    runs = int(hits[0]) + int((~hits[:-1] & hits[1:]).sum())
    values = dict(n=len(xy), histogram_n=nbin, outside_square=len(xy)-nbin, inside=inside,
                  entries=runs, inside_pct=100 * inside/len(xy), rho=pearson(achieved, target))
    return (values, achieved) if return_grid else values
