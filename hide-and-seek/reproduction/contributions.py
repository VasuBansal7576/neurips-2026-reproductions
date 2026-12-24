"""Original paired decomposition of Table 1 differences, calculated after grading.

Export one row for each entire 105- or 150-episode comparison panel. Task-level
accounting stays in memory. No episode identifiers or source arrays are released.
"""
from __future__ import annotations

import csv
from collections import defaultdict
from fractions import Fraction
from itertools import product
from math import isclose
from pathlib import Path

from hns.grading import csv_bytes
from hns.persist import digest, put, read_json, save_json
from hns.report import layout

COUNTS = (
    "n_failure", "n_success",
    "both_detected", "both_missed", "positive_only_left", "positive_only_right",
    "both_left_earlier", "both_right_earlier", "both_simultaneous",
    "both_correct_silent", "both_false_alarm",
    "negative_only_left_correct", "negative_only_right_correct",
)
TERMS = (
    "bACC_detection", "specificity_half", "wACC_detection", "wACC_specificity",
    "TWA_left_only", "TWA_right_only", "TWA_common", "delta_bACC", "delta_wACC", "delta_TWA",
)
METRICS = ("bACC", "wACC", "TWA")


def decompose(rows, left, right, arm):
    """Split one paired panel into exactly additive per-task metric contributions."""
    index = defaultdict(dict)
    panel = set()
    if left == right:
        raise ValueError("distinct methods required")
    for row in rows:
        method = row["method"]
        if method not in (left, right):
            continue
        panel.add((row["partition"], row["role"], row["alpha"]))
        key = row["task"], row["episode"]
        if method in index[key]:
            raise ValueError("repeated episode")
        length, width, alarm = row["T"], row["width"], row["first_alarm"]
        if type(row["success"]) is not bool or length < 1 or width not in (1, 4):
            raise ValueError("invalid action clock")
        if alarm is not None and (not 1 <= alarm <= length or (alarm != length and alarm % width)):
            raise ValueError("alarm is not an action endpoint")
        index[key][method] = (row["success"], length, alarm)
    if len(panel) != 1 or any(set(pair) != {left, right} for pair in index.values()):
        raise ValueError("need a single completely paired evaluation panel")
    partition, role, alpha = panel.pop()
    successes = sum(pair[left][0] for pair in index.values())
    failures = len(index) - successes
    if not failures or not successes:
        raise ValueError("both classes required at panel level")

    by_task = {}
    common_left, common_right = Fraction(0), Fraction(0)
    for (task, _), pair in sorted(index.items()):
        if pair[left][:2] != pair[right][:2]:
            raise ValueError("mismatched outcomes or clocks")
        if task not in by_task:
            by_task[task] = dict(
                arm=arm, partition=partition, role=role, alpha=alpha,
                left=left, right=right, task=task,
                panel_failures=failures, panel_successes=successes,
                **dict.fromkeys(COUNTS, 0), **dict.fromkeys(TERMS, Fraction(0)),
            )
        r = by_task[task]
        success, length, a = pair[left]
        b = pair[right][2]
        if success:
            r["n_success"] += 1
            if a is None and b is None:
                r["both_correct_silent"] += 1
            elif a is not None and b is not None:
                r["both_false_alarm"] += 1
            else:
                r["negative_only_left_correct" if a is None else "negative_only_right_correct"] += 1
            continue
        r["n_failure"] += 1
        scale = 2 * length * failures
        if a is not None and b is not None:
            r["both_detected"] += 1
            field = "both_left_earlier" if a < b else "both_right_earlier" if b < a else "both_simultaneous"
            r[field] += 1
            r["TWA_common"] += Fraction(b - a, scale)
            common_left += Fraction(length-a, scale)
            common_right += Fraction(length-b, scale)
        elif a is not None:
            r["positive_only_left"] += 1
            r["TWA_left_only"] += Fraction(length - a, scale)
        elif b is not None:
            r["positive_only_right"] += 1
            r["TWA_right_only"] -= Fraction(length - b, scale)
        else:
            r["both_missed"] += 1

    for r in by_task.values():
        # These two common-hit credits are released at the whole-panel level
        # only. Together with the per-task changes they recover absolute TWA.
        r["panel_common_left"] = common_left
        r["panel_common_right"] = common_right
        f = r["positive_only_left"] - r["positive_only_right"]
        s = r["negative_only_left_correct"] - r["negative_only_right_correct"]
        r["bACC_detection"] = Fraction(f, 2 * failures)
        r["specificity_half"] = Fraction(s, 2 * successes)
        r["wACC_detection"] = Fraction(f, failures + successes)
        r["wACC_specificity"] = Fraction(s, failures + successes)
        r["delta_bACC"] = r["bACC_detection"] + r["specificity_half"]
        r["delta_wACC"] = r["wACC_detection"] + r["wACC_specificity"]
        r["delta_TWA"] = r["TWA_left_only"] + r["TWA_right_only"] + r["TWA_common"] + r["specificity_half"]
    return list(by_task.values())


def collapse(rows):
    return {name: sum(r[name] for r in rows) for name in COUNTS + TERMS}


def panel_record(rows):
    """Keep one paired panel only, including both common-hit timing totals."""
    keys = ("arm","partition","role","alpha","left","right","panel_common_left","panel_common_right")
    fixed = {k:rows[0][k] for k in keys}
    if any(r[k] != v for r in rows for k,v in fixed.items()):
        raise ValueError("task accounting does not match comparison")
    out = dict(**fixed, **collapse(rows))
    expected = 105 if out["role"] == "seen" else 150
    if out["n_failure"] + out["n_success"] != expected or recover(rows) != recover([out]):
        raise ValueError("invalid whole-panel export")
    return out


def recover(rows):
    """Recover each detector's absolute bACC, wACC and TWA without episode data."""
    total = collapse(rows)
    p, n = total["n_failure"], total["n_success"]
    estimates = []
    for side in ("left", "right"):
        tp = total["both_detected"] + total["positive_only_" + side]
        tn = total["both_correct_silent"] + total["negative_only_" + side + "_correct"]
        common = rows[0]["panel_common_" + side]
        partial = abs(total["TWA_" + side + "_only"])
        estimates.append(dict(bACC=Fraction(tp,2*p)+Fraction(tn,2*n),
                              wACC=Fraction(tp+tn,p+n),
                              TWA=common + partial + Fraction(tn,2*n)))
    return tuple(estimates)


def audit_contributions(rows, expected):
    totals = collapse(rows)
    if (totals["n_failure"] != rows[0]["panel_failures"]
            or totals["n_success"] != rows[0]["panel_successes"]
            or totals["both_detected"] != sum(totals[k] for k in
                    ("both_left_earlier", "both_right_earlier", "both_simultaneous"))):
        raise ValueError("nonadditive counts")
    for name in METRICS:
        if not isclose(float(totals["delta_" + name]), expected[name], rel_tol=0, abs_tol=1e-12):
            raise ValueError("mismatch with independently graded " + name)


def csv_dicts(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def collect(report, arm):
    """Accept only a fully verified main-clock report for one arm."""
    receipt = read_json(report / "audit.json")
    if (receipt["verified"] is not True or receipt["manifest_sha256"] != digest(report / "digests.json")
            or receipt["replay"] != "main" or receipt["arm"] != arm):
        raise ValueError("need a completed independent audit")
    for name, checksum in read_json(report / "digests.json").items():
        if digest(report / name) != checksum:
            raise ValueError("graded evidence changed")
    by_panel = defaultdict(list)
    for r in csv_dicts(report / "alarms.csv"):
        row = dict(
            task=int(r["task"]), episode=int(r["episode"]), partition=int(r["partition"]),
            role=r["role"], alpha=r["alpha"], T=int(r["T"]), width=int(r["width"]),
            success={"True": True, "False": False}[r["success"]], method=r["method"],
            first_alarm=int(r["first_alarm"]) if r["first_alarm"] else None,
        )
        by_panel[row["partition"], row["role"], row["alpha"]].append(row)
    expected = set(product(range(3), ("seen", "unseen"), ("0.15", "0.20", "0.25")))
    if set(by_panel) != expected:
        raise ValueError("incomplete evaluation grid")
    panels = {
        (int(r["partition"]), r["role"], r["alpha"], r["method"]): r
        for r in csv_dicts(report / "panels.csv")
    }
    out = []
    for key, panel in sorted(by_panel.items()):
        left, *others = layout(arm)
        for right in others:
            rows = decompose(panel, left, right, arm)
            if len(rows) != (7 if key[1] == "seen" else 3):
                raise ValueError("incomplete task coverage")
            target = {m: float(panels[key + (left,)][m]) - float(panels[key + (right,)][m]) for m in METRICS}
            audit_contributions(rows, target)
            for side, value in zip((left,right),recover(rows)):
                for metric in METRICS:
                    if not isclose(float(value[metric]),float(panels[key+(side,)][metric]),abs_tol=1e-12,rel_tol=0):
                        raise ValueError("individual detector reconstruction error")
            out.append(panel_record(rows))
    return out, receipt


def write_dataset(root, arms, destination, *, synthetic):
    rows, origin, references = [], {}, []
    for arm in arms:
        report = Path(root) / "reports" / arm / "main"
        data, receipt = collect(report, arm)
        if (receipt["status"] == "SYNTHETIC SOFTWARE CONTROL") != synthetic:
            raise ValueError("cohort cannot be promoted from synthetic controls")
        rows.extend(data)
        origin[arm] = receipt["manifest_sha256"]
        summary = read_json(report / "summary.json")
        estimates = {(r["role"],r["metric"],r["method"]):r for r in summary["estimates"]}
        for r in summary["paired"]:
            values = r["per_partition"]
            left = estimates[r["role"],r["metric"],r["left"]]
            right = estimates[r["role"],r["metric"],r["right"]]
            references.append(dict(arm=arm, left=r["left"], right=r["right"], role=r["role"],
                                   metric=r["metric"], partition_0=values[0], partition_1=values[1],
                                   partition_2=values[2], mean=r["mean"], sd_sample=r["sd_sample"],
                                   left_mean=left["mean"], left_sd=left["sd_sample"],
                                   right_mean=right["mean"], right_sd=right["sd_sample"]))
    if len(origin) != len(arms) or "primary" not in origin:
        raise ValueError("one primary and distinct optional arms required")
    if synthetic:
        for r in rows:
            r["synthetic_control_only"] = True
    values = [{k: float(v) if isinstance(v, Fraction) else v for k, v in r.items()} for r in rows]
    checksum = put(destination / "paired_alarm_contributions.csv", csv_bytes(values))
    reference = put(destination / "reference_deltas.csv", csv_bytes(references))
    manifest = dict(schema="paired-alarm-panels-2", synthetic=synthetic, rows=len(values),
                    source_report_manifests=origin, sha256=checksum, reference_sha256=reference)
    save_json(destination / "origin.json", manifest)
    return manifest


if __name__ == "__main__":
    import argparse
    import json
    from hns.grading import process
    from hns.spec import ARMS

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fresh", type=Path, required=True, help="your own complete graded result root")
    parser.add_argument("--out", type=Path, required=True, help="new private output directory")
    parser.add_argument("--arms", nargs="+", choices=ARMS, default=["primary"])
    parser.add_argument("--fixture", action="store_true", help="accept only software controls")
    args = parser.parse_args()
    if args.out.exists() or args.out.is_symlink():
        parser.error("use a new directory")
    if args.arms[0] != "primary" or len(set(args.arms)) != len(args.arms):
        parser.error("primary must be first and arms must be distinct")
    for name in args.arms:
        receipt = process(args.fresh, name, "main", audit_only=True)
        if read_json(args.fresh/"reports"/name/"main"/"audit.json") != receipt:
            raise ValueError("fresh private score audit does not match stored receipt")
    args.out.mkdir(mode=0o700, parents=True)
    print(json.dumps(write_dataset(args.fresh, args.arms, args.out, synthetic=args.fixture), sort_keys=True))
