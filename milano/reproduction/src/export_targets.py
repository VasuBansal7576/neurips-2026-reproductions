"""Export the exact float64 PMF used on the Linux workers.

On arm64, SciPy's compiled convolution produces a few last-bit differences.
Add the symmetric pairs in the same order, explicitly rounding each NumPy
multiply before accumulation. Bind the result to the *pre-training* digest.
This script never participates in training or the independent score.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def field(activity, *, mask):
    offsets = np.arange(-6, 7, dtype=np.float64)
    weights = np.exp((-0.5 / (1.5 ** 2)) * (offsets ** 2))
    weights /= weights.sum()
    array = np.asarray(activity, np.float64)
    for _ in range(2):
        line = np.pad(array, ((6, 6), (0, 0)), mode="symmetric")
        middle = line[6:-6] * weights[6]
        for j in range(6):
            middle += (line[j:100+j] + line[12-j:112-j]) * weights[j]
        array = middle.T
    sites = np.linspace(-1, 1, 100)
    z = np.maximum(np.ascontiguousarray(array), 1e-12)
    if mask:
        z[(sites[:,None] - .03)**2 + (sites[None,:] - .19)**2 < .10**2] = 0
    return z / z.sum()


def hexd(x):
    return hashlib.sha256(x.astype("<f8", copy=False).tobytes()).hexdigest()


def export(destination):
    from milano import make_target, read_grid
    from score import reconstruct
    grid = read_grid(ROOT / "data/milano_grid_corrected.npy")
    observed = json.loads((ROOT / "provenance/pilot-observations.json").read_text())
    expected = {trial["summary"]["target"]["pmf_sha256_float64_le"] for trial in observed.values()}
    target = field(grid, mask=True)
    released = make_target(grid)
    independent = reconstruct(grid)
    if {hexd(target)} != expected:
        if {hexd(released)} != expected:
            raise RuntimeError("Cannot recreate the exact worker PMF here. Use the shipped target.")
        target = released
    for key, alternate in (("native SciPy",released),("independent",independent)):
        np.testing.assert_allclose(target, alternate, rtol=0, atol=1.e-17)
        print(key, "maximum |PMF difference|", float(np.max(np.abs(target - alternate))))
    unmasked = field(grid, mask=False)
    np.testing.assert_allclose(unmasked, make_target(grid, None), rtol=0, atol=1.e-17)
    destination.mkdir(parents=True, exist_ok=True)
    for name, data in (("target",target),("unmasked",unmasked)):
        print(name, "float64 little endian payload SHA-256", hexd(data), "sum",data.sum(),
              "zero cells", int((data==0).sum()))
        np.save(destination/(name+".npy"),data,allow_pickle=False)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("directory",type=Path)
    export(parser.parse_args().directory)
