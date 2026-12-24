"""Optional supplementary audit with Node.js, outside the Python-only pipeline."""

import json
import subprocess
from pathlib import Path

js = (
    Path("results/inputs.js").read_text()
    + Path("check.js").read_text()
    + "console.log(JSON.stringify(packages.map(certify)))"
)
data = json.loads(
    subprocess.run(
        ["node"], input=js, text=True, check=True, capture_output=True
    ).stdout
)
assert len(data) == 500
count = 0
for line in Path("results/outcomes.jsonl").read_text().splitlines():
    row = json.loads(line)
    if row["method"] == "no_tombstone_opt":
        cell = data[row["seed"]][[2, 4, 8, 16].index(row["budget"])]
        for x, y in zip(cell, [row["opt"], row["value"], row["ratio"]], strict=True):
            assert abs(x - y) < 1e-10
        count += 2
assert count == 4000
print("PASS", count, "exact values in the separate JavaScript enumerator")
