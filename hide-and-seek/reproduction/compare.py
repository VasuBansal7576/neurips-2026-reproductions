"""Compare a locally graded fresh run to the archived independent measurements."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys

from hns.grading import process
from hns.persist import read_json
from hns.spec import ARMS
from verify import verify


def compare(folder, fresh, arm, replay="main", *, fixture=False):
    verify(folder, fixture=fixture)
    study = read_json(folder / "results.json")
    report = process(fresh, arm, replay, audit_only=True)
    if (report["status"] == "SYNTHETIC SOFTWARE CONTROL") != fixture:
        raise ValueError("mixing data cohorts")
    location = fresh / "reports" / arm / replay
    newly = read_json(location / "summary.json")
    source = read_json(location / "inputs.json")
    if not fixture and study["cohort_sha256"] != source["cohort_sha256"]:
        raise ValueError("mismatched source")
    expected_alt = {r["alternate_sha256"] for r in study["fits"] if r["arm"] == arm}
    if expected_alt != {source["last_labelled_sha256"]}:
        raise ValueError("mismatched alternate stream")
    original = study["arms"][arm][replay]
    rows = []
    for table, column in (("estimates", "method"), ("paired", "right")):
        archived = {(r["role"], r["metric"], r[column]):r for r in original[table]}
        for now in newly[table]:
            key = now["role"], now["metric"], now[column]
            prev = archived[key]
            rows.append({
                "analysis": table, "role": key[0], "metric": key[1], "method_or_comparator": key[2],
                "archived_mean": prev["mean"], "fresh_mean": now["mean"],
                "fresh_minus_archived": now["mean"] - prev["mean"],
                "archived_sd": prev["sd_sample"], "fresh_sd": now["sd_sample"],
            })
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--fresh", required=True, type=Path)
    p.add_argument("--arm", choices=ARMS, default="primary")
    p.add_argument("--replay", default="main")
    args = p.parse_args()
    data = compare(Path(__file__).resolve().parent, args.fresh, args.arm, args.replay)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(data[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(data)
