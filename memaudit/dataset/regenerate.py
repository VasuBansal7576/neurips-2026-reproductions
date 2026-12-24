"""Regenerate all stream, origin, score and split-audit files. Standard library only."""

import shutil
import subprocess
import sys
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from build import build

root = Path(__file__).resolve().parent
if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without optimization")
    print(sys.version, flush=True)
    start = time.monotonic()
    with TemporaryDirectory(dir=root) as d:
        work = Path(d)
        for p in (root / "tools").glob("*.py"):
            shutil.copyfile(p, work / p.name)
        for cmd in (
            ["benchmark.py", "--dev"],
            ["benchmark.py"],
            ["longitudinal.py"],
            ["study.py"],
        ):
            print("Running", *cmd, flush=True)
            subprocess.run([sys.executable, "-B", *cmd], cwd=work, check=True)
        build(work / "results", work / "results")
        shutil.copyfile(work/"results"/"recovery_summary.json",root/"recovery_summary.json")
    for cmd in (["load.py", "--check"], ["-m", "unittest", "-v", "test_dataset"]):
        subprocess.run([sys.executable, "-B", *cmd], cwd=root, check=True)
    subprocess.run([sys.executable,"-B","make_inspector.py"],cwd=root,check=True)
    print("PASS, total seconds", time.monotonic() - start)
