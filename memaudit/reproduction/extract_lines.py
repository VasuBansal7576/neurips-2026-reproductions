"""Optional PDF geometry provenance. Needs original v1 and PyMuPDF 2.2."""

import hashlib
import json
import sys
from pathlib import Path

import pymupdf

p = Path(sys.argv[1])
targets = json.loads(Path("paper.json").read_text())
assert hashlib.sha256(p.read_bytes()).hexdigest() == targets["pdf_sha256"]
page = pymupdf.open(p)[5]
paths = [
    d
    for d in page.get_drawings()
    if d["rect"].y1 < 240 and d["rect"].width > 120 and d["color"]
]
ys = [d["rect"].y0 for d in paths if d["rect"].height == 0]
for t in targets["axis_y"]:
    assert any(abs(y - t) < 1e-6 for y in ys)
curves = [d for d in paths if d["rect"].height > 0]
for d, (m, a) in zip(curves, targets["page6_y"].items(), strict=True):
    lines = d["items"]
    y = [lines[0][1].y] + [segment[2].y for segment in lines]
    assert all(abs(x - z) < 1e-6 for x, z in zip(a, y, strict=True))
    print(m, "page 6 y", y)
