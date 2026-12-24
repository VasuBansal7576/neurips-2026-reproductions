"""Offline entry point for Afterwrite."""

import os
import subprocess
import sys
import time
from pathlib import Path

os.chdir(Path(__file__).resolve().parent)
t = time.monotonic()
for args in (
    ["-m", "unittest", "-v"],
    ["benchmark.py", "--dev"],
    ["benchmark.py"],
    ["longitudinal.py"],
    ["revisions/study.py"],
):
    print("Running", *args, flush=True)
    subprocess.run([sys.executable, "-B", *args], check=True)
for dest, cmd in [
    ("failure.json", "replay.py example.json --slots 2 --policy latest --minimize"),
    (
        "results/example-report.json",
        "replay.py example.json --slots 2 --plugin example_policy.py",
    ),
    (
        "results/snapshot-report.json",
        "score_export.py example.json snapshots.json --slots 2",
    ),
]:
    print("Running", cmd, flush=True)
    output = subprocess.check_output([sys.executable, "-B", *cmd.split()])
    Path(dest).write_bytes(output)
print("PASS, seconds", time.monotonic() - t)
