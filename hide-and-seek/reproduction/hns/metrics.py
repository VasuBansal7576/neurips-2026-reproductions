"""Appendix B.3. One event per rollout. Input alarm positions always start at one."""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from math import isfinite
from typing import Iterable, Sequence

METRICS = ("bACC", "wACC", "TWA")
METHODS = ("hide_seek", "safe_mlp", "safe_lstm")
SPLITS = ("seen", "unseen")
ALPHAS = ("0.15", "0.20", "0.25")


def check_int(v, field: str, minimum: int = 0) -> int:
    if type(v) is not int or v < minimum:
        raise ValueError(f"{field} must be an integer >= {minimum}")
    return v


def check_numbers(values: Sequence[float], label: str) -> None:
    if not isinstance(values, (list, tuple)) or not values:
        raise ValueError(f"need nonempty {label}")
    for x in values:
        try:
            if type(x) in (int, float) and isfinite(x):
                continue
        except OverflowError:
            pass
        raise ValueError(f"{label} must contain finite numbers")


@dataclass(frozen=True)
class Outcome:
    success: bool
    length: int
    first_alarm: int | None

    def __post_init__(self):
        if type(self.success) is not bool:
            raise ValueError("success must be a boolean")
        check_int(self.length, "length", 1)
        if self.first_alarm is not None:
            check_int(self.first_alarm, "first_alarm", 1)
            if self.first_alarm > self.length:
                raise ValueError("alarm occurs beyond actual trajectory")

    @property
    def cell(self) -> str:
        if self.success:
            return "TN" if self.first_alarm is None else "FP"
        return "FN" if self.first_alarm is None else "TP"

    def exact_credit(self, origin: int = 1) -> Fraction:
        if self.success or self.first_alarm is None:
            return Fraction(0)
        return Fraction(self.length - self.first_alarm + 1 - origin, self.length)

    def failure_credit(self, origin: int = 1) -> float:
        return float(self.exact_credit(origin))


def first_crossing(scores: Sequence[float], band: Sequence[float], rule: str = ">=") -> int | None:
    """Equation 5. Check all values even after a crossing. Never pad the test trajectory."""
    check_numbers(scores, "scores")
    check_numbers(band, "band")
    if len(scores) > len(band):
        raise ValueError("band must cover every score")
    if rule not in (">=", ">"):
        raise ValueError("unknown threshold rule")
    for t, (s, b) in enumerate(zip(scores, band), start=1):
        if s > b or (rule == ">=" and s == b):
            return t
    return None


def to_event(success: bool, steps: int, crossing: int | None, width: int, unit: str) -> Outcome:
    """Assign a pooled score to the final available step of its window, including a short tail."""
    check_int(steps, "steps", 1)
    check_int(width, "width", 1)
    window_event = Outcome(success, (steps + width - 1) // width, crossing)
    if unit == "window":
        return window_event
    if unit != "step":
        raise ValueError("unit must be step or window")
    return Outcome(success, steps, None if crossing is None else min(crossing * width, steps))


def score(events: Iterable[Outcome], *, origin: int = 1, exact: bool = False) -> dict:
    """Trajectory micro-counts for a single partition, split, method and α."""
    if type(origin) is not int or origin not in (0, 1):
        raise ValueError("origin must be 1 (paper notation) or 0 (sensitivity)")
    cases = list(events)
    if not all(isinstance(x, Outcome) for x in cases):
        raise ValueError("one Outcome per rollout required")
    counts = dict.fromkeys(("TP", "FN", "TN", "FP"), 0)
    for item in cases:
        counts[item.cell] += 1
    p = counts["TP"] + counts["FN"]
    n = counts["TN"] + counts["FP"]
    if p == 0 or n == 0:
        raise ValueError("a panel needs both failure and success trajectories")
    tpr, tnr = Fraction(counts["TP"], p), Fraction(counts["TN"], n)
    beta = Fraction(n, n + p)
    credit = sum(x.exact_credit(origin) for x in cases) / p
    values = {
        **counts, "failures": p, "successes": n, "TPR": tpr, "TNR": tnr,
        "beta": beta, "mean_failure_credit": credit, "bACC": (tpr + tnr) / 2,
        "wACC": Fraction(counts["TP"] + counts["TN"], p + n),
        "TWA": (credit + tnr) / 2,
    }
    return values if exact else rounded(values)


def rounded(row: dict) -> dict:
    return {k: float(v) if isinstance(v, Fraction) else v for k, v in row.items()}
