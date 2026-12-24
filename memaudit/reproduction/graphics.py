import json
from pathlib import Path


def render(r):
    web_inputs()
    series = [
        "oracle_gvt",
        "density_only",
        "no_tombstone_opt",
        "fact_only",
        "summary_only",
        "recency_raw",
        "opt",
    ]
    labels = [
        "MemAudit-GVT",
        "Density-only",
        "No-tombstone OPT",
        "Fact-only",
        "Summary-only",
        "Recency raw",
        "Exact OPT",
    ]
    colors = [
        "#0f766e",
        "#ef4444",
        "#e11d48",
        "#10b981",
        "#7c3aed",
        "#64748b",
        "#111827",
    ]
    X = lambda b: 112 + (b - 2) * 55
    Y = lambda v: 474 - v * 420
    svg = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 560" role="img" aria-labelledby="title desc"><title id="title">Exact-small budget sweep</title><desc id="desc">500 seeds, bootstrap 95% bands. GVT is near one. Density starts at .264, rising to .652. Table in README.</desc><path fill="#fff8f0" d="M0 0h960v560H0z"/><g font-family="Helvetica,Arial,sans-serif" fill="#111827" font-size="18">'
    ]
    for j in range(6):
        y = Y(j / 5)
        svg.append(
            f'<path stroke="#dbcbb8" d="M74 {y}h846"/><text x="62" y="{y + 6}" text-anchor="end">{j / 5:.1f}</text>'
        )
    for b in [2, 4, 8, 16]:
        svg.append(f'<text x="{X(b)}" y="509" text-anchor="middle">{b}</text>')
    svg.append(
        '<text x="495" y="543" text-anchor="middle">Storage budget B</text><text transform="translate(22 260) rotate(-90)" text-anchor="middle">Ratio to exact OPT</text>'
    )
    for i, (m, c, name) in enumerate(zip(series, colors, labels)):
        rows = [x for x in r["comparisons"] if x["method"] == m]
        points = " ".join(f"{X(x['budget'])},{Y(x['ratio']):.4f}" for x in rows)
        band = " ".join(
            f"{X(x['budget'])},{Y(x['ci'][k]):.4f}"
            for k in range(2)
            for x in rows[:: 1 - 2 * k]
        )
        svg.append(f'<polygon fill="{c}" opacity=".16" points="{band}"/>')
        style = (
            'stroke-width="2" stroke-dasharray="8 5"' if i == 6 else 'stroke-width="4"'
        )
        svg.append(f'<polyline fill="none" stroke="{c}" {style} points="{points}"/>')
        x = 450 + i // 4 * 260
        y = 366 + i % 4 * 29
        svg.append(
            f'<path d="M{x} {y}h42" stroke="{c}" {style}/><text x="{x + 52}" y="{y + 6}">{name}</text>'
        )
        if i != 6:
            for px, py in [(X(a["budget"]), Y(a["ratio"])) for a in rows] + [
                (x + 21, y)
            ]:
                svg.append(f'<circle cx="{px}" cy="{py:.4f}" r="6" fill="{c}"/>')
    Path("results/figure2.svg").write_text("\n".join(svg + ["</g></svg>"]))
    Path("results/view.js").write_text("const results=" + json.dumps(r) + ";\n")


def web_inputs():
    # Preserve every numeric input including sparse coverage in stable candidate order.
    compact = []
    for line in Path("results/packages.jsonl").read_text().splitlines():
        p = json.loads(line)
        units = list(p["unit_weights"])
        compact.append(
            [
                list(p["unit_weights"].values()),
                [
                    [
                        c["time_index"],
                        c["cost"],
                        int(
                            c["representation_type"] in ("compound_update", "tombstone")
                        ),
                        [[units.index(u), f] for u, f in c["coverage"].items()],
                    ]
                    for c in p["candidates"]
                ],
            ]
        )
    Path("results/inputs.js").write_text(
        "const packages=" + json.dumps(compact, separators=(",", ":")) + ";\n"
    )


if __name__ == "__main__":
    render(json.loads(Path("results.json").read_text()))
