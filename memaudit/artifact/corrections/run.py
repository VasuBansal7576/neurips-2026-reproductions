"""Offline rerun for the independent correction suite only. No original study writes."""
import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

from cases import ROOT, verify
from showcase import display_bytes
from study import commit, run
from witness import check


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    args = ap.parse_args()
    if sys.version_info[:2] != (3, 12):
        print("Reference interpreter is CPython 3.12.12. Check gzip and RNG versions.")
    for line in (ROOT / "FROZEN.sha256").read_text().splitlines():
        sha, name = line.split("  ")
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != sha:
            raise ValueError("changed frozen source: " + name)
    verify()
    print("PASS frozen input generation, overlap and prespecified implementation", flush=True)
    subprocess.run([sys.executable, "-B", "-m", "unittest", "-v",
                    "test_corrections", "test_reuse"], cwd=ROOT, check=True)
    results = run("dev")
    results.update(run("heldout"))
    results["showcase.js"] = display_bytes(results["dev.jsonl.gz"])
    commit(results, args.out)
    print("Separate post hoc freshness witness, valid unchanged / stale hidden / stale timely")
    print(check())
    print("PASS. No paper, historical sweep or restart results modified.")


if __name__ == "__main__":
    main()
