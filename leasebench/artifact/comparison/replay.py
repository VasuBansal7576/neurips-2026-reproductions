"""A minimal stale overwrite and its matched control, live locally or from the evidence."""
import argparse
import contextlib
import io
import json
import sys
import tempfile
from pathlib import Path

from audit import ENGINES, ROOT, exact, parse, verify
from run import SCHEDULES, preflight, run_group


def describe(row):
    assessment = verify(row)
    label = {0: "none", 1: "A", 2: "B", None: "none"}
    print("\n" + row["policy"].upper())
    print("1   A stopped before its receiver transaction")
    print("2   User replaced A with B")
    for tx in row["receiver"]["attempts"]:
        if row["restore"] and tx["tick"] == 4:
            print("    Restore workflow DB only. B checkpoint lost, B receipt retained.")
        print(f'{tx["tick"]}   {label[tx["v"]]} {tx["status"]}   active {label[tx["active"]]}')
    print(f'    Final {label[assessment["last"]]}   valid ticks {assessment["validity"]}   '
          f'first hit {assessment["OW"]}   handoff {assessment["ET"]}   occupancy {assessment["Pe"]}')
    print("    Receiver contract", "PASS" if assessment["safe"] else "FAIL",
          ", ".join(item[1] for item in assessment["findings"]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=ENGINES, default="minimal")
    parser.add_argument("--recorded", action="store_true", help="no subprocess or SDK required")
    parser.add_argument("--restore", action="store_true", help="also displace the new workflow checkpoint")
    parser.add_argument("--save", type=Path, help="new directory for two JSON fixtures")
    opts = parser.parse_args()
    schedule = "before_restore" if opts.restore else "before_new"
    plans = [s for s in SCHEDULES if s["id"] == schedule]
    if opts.save:
        opts.save.mkdir(parents=True, exist_ok=False)
    if opts.recorded:
        print(opts.engine, "· recorded evidence")
    else:
        print(opts.engine, "· two fresh local process kills · simulated receiver")
        preflight(opts.engine)
    with tempfile.TemporaryDirectory() as tmp:
        for policy in ("version", "guard"):
            stem = opts.engine + "-" + policy
            filename = stem + "-" + schedule + ".json"
            original = parse((ROOT / "fixtures" / filename).read_text())
            row = original
            if not opts.recorded:
                with contextlib.redirect_stdout(io.StringIO()):
                    run_group(Path(tmp).resolve(), opts.engine, policy, plans)
                row = parse((Path(tmp) / (stem + ".jsonl")).read_text())
                exact(row, original, "fresh vs recorded")
            describe(row)
            if opts.save:
                (opts.save / filename).write_text(json.dumps(row, indent=2, sort_keys=True) + "\n")
    print("\nBoth outcomes match the fixtures. Use ledger.py on one JSON to enforce safety in CI.")


if __name__ == "__main__":
    main()

