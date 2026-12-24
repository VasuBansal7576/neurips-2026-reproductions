"""Generate the all-schedule figure and accessible replay table from checked records."""
from __future__ import annotations

import argparse
import html
from pathlib import Path

from audit import ROOT, ENGINES, POLICIES, WORDS, exact, read_all, verify

LABELS = {
    "clean": "No interruption",
    "before_keep": "No edit",
    "before_old": "Retry A before B",
    "before_new": "B before retry A",
    "before_restore": "B then restore older state",
    "before_revoke": "Revoke A",
    "after_keep": "No edit",
    "after_old": "Retry A before B",
    "after_new": "B before retry A",
    "after_restore": "B then restore older state",
    "after_revoke": "Revoke A",
    "scarce_retry": "Spend last slot on A",
    "scarce_current": "Spend last slot on B",
}
GROUPS = {"clean": "Control", "before_keep": "Crash before A commits",
          "after_keep": "Crash after A commits, before its reply",
          "scarce_retry": "One remaining slot after an edit"}
HEADERS = ("Unconditional", "Version key", "Key + guard")
COLORS = {"pass": ("#e2f5ec", "#124d3c"), "fail": ("#ffede3", "#862610"),
          "pending": ("#fff4ce", "#694b0b"), "cache": ("#e8f1fe", "#21496c")}


def classification(record):
    result = verify(record)
    codes = {code for tick, code in result["findings"]}
    if "stale_overwrite" in codes:
        return "fail", "Overwrite + repeat" if "repeat_version" in codes else "Overwrote B"
    if "after_revocation" in codes:
        return "fail", "Revoked + repeat" if "repeat_version" in codes else "Wrote revoked A"
    if "missing_current" in codes:
        return "fail", "Stale A, B missed" if "stale_commit" in codes else "B missed"
    if "stale_commit" in codes:
        return "fail", "Stale + repeat" if "repeat_version" in codes else "Stale A, ends B"
    if "repeat_version" in codes:
        return "fail", "Repeated A"
    if not result["safe"]:
        raise ValueError("unclassified failure")
    if record["calls"][-1]["after"]["1"]["reply"] is None:
        return "pending", "B saved, A pending"
    if result["historical_reuse_ticks"]:
        return "cache", "Old receipt reused"
    return "pass", {0: "No new effect", 1: "A saved", 2: "B saved"}[result["active"]]


def matrix():
    rows = read_all(ROOT / "records")
    output = {}
    for s in WORDS:
        cells = {}
        for engine in ENGINES:
            cells[engine] = [classification(rows[engine, policy, s]) for policy in POLICIES]
        for other in ENGINES[1:]:
            exact(cells[ENGINES[0]], cells[other], "different matrix rows")
        output[s] = cells[ENGINES[0]]
    return output


def make_table(data):
    lines = ['<details id="match-matrix"><summary>Explore all 13 schedules · replay any row</summary>',
             '<p>A is the original destination and B is the edit. All three executors agreed. Choose a row to replay it. '
             'An old receipt records a past effect. A pending job can act later.</p>',
             '<div class="table-scroll" tabindex="0" role="region" aria-label="Receiver outcomes by schedule">',
             '<table><caption>Physical outcomes of every matched schedule</caption>',
             '<thead><tr><th scope="col">Schedule</th>']
    lines.extend('<th scope="col">' + name + '</th>' for name in HEADERS)
    lines.append('</tr></thead>')
    for key, cells in data.items():
        if key in GROUPS:
            if key != "clean":
                lines.append('</tbody>')
            lines.append('<tbody><tr><th class="group-name" scope="rowgroup" colspan="4">' +
                         GROUPS[key] + '</th></tr>')
        policy = "plain" if key.startswith("after_") else "version"
        lines.append(f'<tr><th scope="row"><button type="button" data-replay="{key}" '
                     f'data-policy="{policy}">{html.escape(LABELS[key])} →</button></th>')
        for short, (style, label) in zip(("Plain", "Version key", "Guard"), cells):
            lines.append(f'<td class="out-{style}" data-short="{short}">{html.escape(label)}</td>')
        lines.append('</tr>')
    lines.append('</tbody></table></div><a href="comparison/matrix.svg" download>Save figure ↓</a></details>')
    return "\n".join(lines)


def make_svg(data):
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="800" '
             'viewBox="0 0 1000 800" role="img" aria-labelledby="title desc">',
             '<title id="title">Which retries still satisfy the instruction?</title>',
             '<desc id="desc">A version key stops repeats, but allows four stale cases in the core. '
             'A transactional guard passes all eleven core schedules. Retrying A first with one slot '
             'left misses B under every receiver policy.</desc>',
             '<rect width="1000" height="800" fill="#ffffff"/>',
             '<g font-family="system-ui,sans-serif" fill="#14323b">']

    def text(x, y, message, size=16, weight=500, color="#14323b"):
        lines.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                     f'fill="{color}">{html.escape(message)}</text>')

    text(26, 42, "Which retries still satisfy the instruction?", 29, 720)
    text(26, 73, "A is the original destination, B the edit. LangGraph, Mastra and the SQLite loop agreed.", 17)
    text(26, 116, "Schedule", 17, 680)
    for i, name in enumerate(HEADERS):
        text(338 + 216*i, 116, name, 17, 680)
    y = 130
    for key, cells in data.items():
        if key in GROUPS:
            lines.append(f'<rect x="24" y="{y}" width="952" height="27" fill="#eef3f4" rx="4"/>')
            text(34, y+19, GROUPS[key], 14, 690)
            y += 32
        text(34, y+22, LABELS[key], 16, 550)
        for i, (kind, label) in enumerate(cells):
            back, front = COLORS[kind]
            lines.append(f'<rect x="{326 + i*216}" y="{y}" width="210" height="32" rx="5" fill="{back}"/>')
            text(338 + 216*i, y+22, label, 15, 640, front)
        y += 36
    text(26, 753, "Orange marks a violation. A cached receipt is historical. Pending A is unresolved at the deadline.", 15)
    text(26, 779, "LeaseBench  /  18 killed prefixes, 9 clean starts, 117 dependent continuations  /  simulated effects", 14)
    lines.append("</g></svg>")
    return "\n".join(lines) + "\n"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true", help="regenerate figure and optional tool page")
    args = p.parse_args()
    data = matrix()
    fig = make_svg(data)
    path = ROOT / "matrix.svg"
    page = ROOT.parent / "index.html"
    if args.write:
        path.write_text(fig)
    exact(path.read_text(), fig, "matrix SVG")
    if page.exists():
        a, b = "<!-- matrix:start -->", "<!-- matrix:end -->"
        before, middle = page.read_text().split(a)
        body, after = middle.split(b)
        expected = "\n" + make_table(data) + "\n"
        if args.write:
            page.write_text(before + a + expected + b + after)
        else:
            exact(body, expected, "matrix controls")
    print("Verified 39 schedule-policy outcomes, identical across three executors")


if __name__ == "__main__":
    main()

