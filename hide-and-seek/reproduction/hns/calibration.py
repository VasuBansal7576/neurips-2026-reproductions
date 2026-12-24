"""Appendix B.2 reconstruction. Record choices the paper does not uniquely determine."""
from __future__ import annotations

from fractions import Fraction
from math import ceil, fsum, isfinite

from .metrics import ALPHAS, check_int, check_numbers


def empirical(values, q: Fraction) -> float:
    """Linear interpolation on order statistics at (n-1)*q."""
    xs = sorted(values)
    index = (len(xs)-1)*q
    lower = int(index)
    r = index-lower
    return float(Fraction(xs[lower]) * (1-r) + Fraction(xs[ceil(index)]) * r)


def fit_band(group_a, group_b, horizon: int, alpha: str, *,
             quantile: str, epsilon: float) -> dict:
    """Return all intermediate calibration quantities. Groups already contain successes only.

    linear uses interpolation for both cutoffs with the Appendix B.2 small-A exception.
    safe uses an adjusted order statistic for A and interpolation for B.
    rank uses the adjusted order statistic for both, rejecting an unattainable rank.
    None of these choices authenticates the unpublished implementation.
    """
    if alpha not in ALPHAS or quantile not in {"linear", "safe", "rank"}:
        raise ValueError("unsupported alpha or quantile convention")
    check_numbers([epsilon], "epsilon")
    if epsilon < 0:
        raise ValueError("epsilon must be nonnegative")
    check_int(horizon, "horizon", 1)
    if not group_a or not group_b:
        raise ValueError("need nonempty disjoint calibration groups A and B")

    def padded(row):
        check_numbers(row, "calibration scores")
        if len(row) > horizon:
            raise ValueError("calibration series exceeds the declared horizon")
        return list(row) + [row[-1]]*(horizon-len(row))

    a = [padded(s) for s in group_a]
    b = [padded(s) for s in group_b]
    q = 1 - Fraction(alpha)
    mean = [fsum(col)/len(a) for col in zip(*a)]
    residuals = [[abs(s-mu) for s, mu in zip(row, mean)] for row in a]
    maxima = [max(row) for row in residuals]
    k = ceil((len(a)+1)*q)
    if k > len(a):
        cutoff = max(maxima)
    elif quantile == "linear":
        cutoff = empirical(maxima, q)
    else:
        cutoff = sorted(maxima)[k-1]
    retained = [row for row, val in zip(residuals, maxima) if val <= cutoff]
    spread = [max(col) for col in zip(*retained)]
    sigma = [x + epsilon for x in spread]
    if min(sigma) <= 0:
        raise ValueError("zero spread, declare a justified positive epsilon or supply recorded bands")

    dev = [max((s-mu)/scale for s, mu, scale in zip(row, mean, sigma)) for row in b]
    if quantile == "rank":
        k = ceil((len(b)+1)*q)
        if k > len(b):
            raise ValueError("too few group B rollouts for this finite-sample rank")
        h = sorted(dev)[k-1]
    else:
        h = empirical(dev, q)
    thresholds = [mu+h*scale for mu, scale in zip(mean, sigma)]
    if not all(map(isfinite, [*mean, *maxima, *sigma, *dev, h, *thresholds])):
        raise ValueError("non-finite calibration calculation")
    return {
        "thresholds": thresholds, "mean": mean, "sigma": sigma, "max_abs": maxima,
        "cutoff": cutoff, "retained_A": len(retained), "zero_spread_positions": spread.count(0),
        "D": dev, "h": h, "quantile": quantile, "epsilon": epsilon,
    }
