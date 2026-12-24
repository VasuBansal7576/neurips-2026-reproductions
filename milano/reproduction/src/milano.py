"""The one pinned research input, on the paper's dimensionless square."""
from __future__ import annotations

from hashlib import sha256
from io import BytesIO
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter

SEEDS = (21, 42, 63)
FRESH = tuple(range(1001, 1017))
GRID_SHA = "e64a0de34ab0a1bb872564dbd3487904e65701464a5dcf2dfe204e1547fa1a71"
CX, CY, RADIUS = 0.19, 0.03, 0.10
SIGMA = 1.5


def digest(a: np.ndarray) -> str:
    return sha256(np.ascontiguousarray(a, dtype="<f8").tobytes()).hexdigest()


def read_grid(source: bytes | Path) -> np.ndarray:
    raw = source if isinstance(source, bytes) else Path(source).read_bytes()
    if sha256(raw).hexdigest() != GRID_SHA:
        raise ValueError("Wrong Milano input, see data/README.md")
    a = np.load(BytesIO(raw), allow_pickle=False)
    if a.shape != (100, 100) or a.dtype != np.float64 or not np.isfinite(a).all() or a.min() < 0:
        raise ValueError("Invalid activity array")
    return a


def make_target(activity: np.ndarray, disc=(CX, CY, RADIUS)):
    """Return the PMF, retaining the released inclusive-node convention."""
    a = np.maximum(1e-12, gaussian_filter(activity.astype("float64"), SIGMA, mode="reflect"))
    if disc is not None:
        cx, cy, r = disc
        nodes = np.linspace(-1.0, 1.0, len(a))
        a[(nodes[:, None] - cy)**2 + (nodes[None, :] - cx)**2 < r**2] = 0.0
    total = a.sum(dtype=np.float64)
    if not np.isfinite(total) or total <= 0:
        raise ValueError("Degenerate target")
    return a / total


def target_info(grid, pmf):
    full = make_target(grid, None)
    axis = np.linspace(-1.0, 1.0, 100)
    return dict(input_sha256=GRID_SHA, pmf_sha256_float64_le=digest(pmf),
                size=list(grid.shape), raw_total=float(grid.sum()), pmf_sum=float(pmf.sum()),
                zero_sites=int((pmf == 0).sum()), removed_mass=float(full[pmf == 0].sum()),
                mass_beyond_unit_disc=float(pmf[axis[:, None]**2 + axis**2 > 1].sum()),
                smoothing_sigma=SIGMA, floor=1e-12, disc=[CX, CY, RADIUS])


def sample_target(pmf, size, key):
    """Draw sites then jitter. The published sampler does not reject near-edge spill."""
    rng = np.random.default_rng(key)
    n = len(pmf)
    cdf = pmf.ravel().cumsum()
    cdf[-1] = 1.0
    ids = np.searchsorted(cdf, rng.random(size), side="right")
    y, x = np.divmod(ids, n)
    axis = np.linspace(-1, 1, n)
    vals = axis[np.stack((x, y))] + rng.uniform(-.5, .5, (2, size)) * (2.0 / (n-1))
    return np.ascontiguousarray(np.clip(vals, -1.0, 1.0).T, dtype=np.float32)


def annulus(size, key):
    rng = np.random.default_rng(key)
    radii = np.sqrt(.05**2 + (1 - .05**2)*rng.random(size))
    angles = rng.uniform(0, np.pi*2, size)
    return np.stack([radii*np.cos(angles), radii*np.sin(angles)], axis=-1)


def latent(key=42, cycles=128, per_leg=100):
    """Equation (2), matched discrete midpoint convention, one cycle discarded."""
    angles = np.random.default_rng(key).uniform(0, np.pi*2, cycles)[1:]
    s = np.linspace(0.0, 1.0, per_leg+1)[:-1] + .5/per_leg
    r = np.sqrt(.05**2 + (1-.05**2)*s)
    rays = np.stack([np.cos(angles), np.sin(angles)], axis=-1)
    return (rays[:, None, :] * np.r_[r, r[::-1]][None, :, None]).reshape(-1, 2)
