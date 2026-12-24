"""Independent base package and writers. No imports from the release."""

from dataclasses import asdict, dataclass
from itertools import groupby
from random import Random

B = (2, 4, 8, 16)
METHODS = (
    "opt",
    "oracle_gvt",
    "density_only",
    "no_tombstone_opt",
    "fact_only",
    "summary_only",
    "recency_raw",
)
VALID = ("tombstone", "compound_update")


@dataclass(frozen=True)
class Item:
    candidate_id: str
    experience_id: str
    representation_type: str
    serialized: str
    cost: int
    coverage: dict
    time_index: int
    generator: str = "oracle"
    confidence: float = 1.0
    estimated_value: float | None = None
    estimated_coverage: tuple = ()
    estimator_model: str = ""


def build(seed):
    r = Random(seed)
    rows, weights = [], {}

    def experience(t, name, units, specs):
        prefix = f"s{seed}_{name}"
        for tag, cost, label, fractions in specs:
            hits = {u: float(f) for u, f in zip(units, fractions, strict=True) if f}
            rows.append(Item(prefix + "_" + tag, prefix, tag, label, cost, hits, t))

    for i in range(3):
        f, c = f"fact:{seed}:{i}", f"context:{seed}:{i // 2}"
        weights[f], weights[c] = (10 + 2 * r.randrange(3)) / 10, 0.35
        experience(
            i,
            f"fact_{i}",
            (f, c),
            [
                ("raw_span", 5 + r.randrange(2), "raw " + f, (1, 0.4)),
                ("atomic_fact", 2, "FACT " + f, (1, 0)),
                ("summary", 3, "summary " + f, (0.7, 0.5)),
            ],
        )
    for i in range(2):
        name = f"pref:{seed}:{i}"
        o, n, v = (
            "stale:" + name + ":old",
            "current:" + name + ":new",
            "invalid:" + name + ":old_after_update",
        )
        weights[o], weights[n], weights[v] = (
            0.15,
            2 + r.randrange(3) / 4,
            2 + r.randrange(3) / 4,
        )
        tail = f" preference {i}"
        experience(
            3 + 2 * i,
            f"pref_{i}_old",
            (o,),
            [
                (tag, cost, label + " old" + tail, (a,))
                for tag, cost, label, a in [
                    ("raw_span", 4, "raw", 1),
                    ("atomic_fact", 2, "FACT", 1),
                    ("summary", 3, "summary", 0.75),
                ]
            ],
        )
        experience(
            4 + 2 * i,
            f"pref_{i}_update",
            (n, v, o),
            [
                ("raw_span", 6, f"raw correction {i}", (1, 0.45, 0.2)),
                ("atomic_fact", 2, "FACT current" + tail, (1, 0, 0)),
                ("tombstone", 1, "TOMBSTONE old" + tail, (0, 1, 0)),
                ("compound_update", 3, "UPDATE old to current" + tail, (1, 1, 0)),
                ("summary", 4, f"summary correction {i}", (0.75, 0.75, 0.1)),
            ],
        )
    return rows, weights


def package(s, rows, w):
    return dict(
        instance_id=f"synthetic_seed_{s}",
        seed=s,
        unit_weights=w,
        candidates=[dict(asdict(c), estimated_coverage={}) for c in rows],
        current_units=[u for u in w if u.startswith("current:")],
        invalidation_units=[u for u in w if u.startswith("invalid:")],
        stale_units=[u for u in w if u.startswith("stale:")],
    )


def groups(rows):
    return [list(g) for _, g in groupby(rows, key=lambda x: x.time_index)]


def score(chosen, w):
    mass = dict.fromkeys(w, 0.0)
    for c in chosen:
        for u, x in c.coverage.items():
            mass[u] = min(1.0, mass[u] + x)
    return (
        sum(w[u] * mass[u] for u in w),
        *(
            sum(mass[u] for u in w if u.startswith(k))
            for k in ("invalid", "current", "stale")
        ),
    )


def cost(xs):
    return sum(c.cost for c in xs)


def check(xs, b, w):
    if len({x.experience_id for x in xs}) != len(xs) or cost(xs) > b:
        raise ValueError("infeasible selection")
    return score(xs, w)


def select(rows, b, w, method):
    """Budget filtering precedes the gate. Preserve native float ordering for ties."""
    if method not in (
        "recency_raw",
        "summary_only",
        "fact_only",
        "global_density",
        "density_only",
        "gated_density",
        "oracle_gvt",
        "value",
    ):
        raise ValueError(method)
    if method == "recency_raw":
        take = []
        for c in reversed(rows):
            if c.representation_type == "raw_span" and cost(take) + c.cost <= b:
                take.append(c)
        return take
    pooled = method in ("summary_only", "fact_only", "global_density")
    kind = {"fact_only": "atomic_fact", "summary_only": "summary"}.get(method)
    pool = [c for c in rows if not kind or c.representation_type == kind]
    steps = [pool] * 7 if pooled else groups(pool)
    grid = {0.0}
    if method in ("oracle_gvt", "gated_density"):
        grid.update(score([c], w)[0] / c.cost for c in pool if c.cost <= b)
    best, top = [], -1
    for threshold in sorted(grid, reverse=True):
        pick, used, room = [], set(), b
        for batch in steps:
            before = score(pick, w)[0]
            choices = []
            for c in batch:
                if c.cost > room or c.time_index in used:
                    continue
                gain = score(pick + [c], w)[0] - before
                rate = gain / c.cost
                if gain > 1e-12 and rate + 1e-12 >= threshold:
                    choices.append(
                        (
                            0 if method in ("oracle_gvt", "value") else rate,
                            gain,
                            -c.cost,
                            c.candidate_id,
                            c,
                        )
                    )
            if choices:
                win = max(choices)[-1]
                pick.append(win)
                room -= win.cost
                used.add(win.time_index)
        value = score(pick, w)[0]
        if value > top + 1e-12 or (
            abs(value - top) <= 1e-12 and cost(pick) < cost(best)
        ):
            best, top = pick, value
    return best


def enumerate_stores(rows, w):
    """One DFS covers all four frontiers. Integer hundredths x hundredths."""
    units = {k: i for i, k in enumerate(w)}

    def fixed(x):
        a = round(100 * x)
        if a / 100 != x or x < 0:
            raise ValueError("outside fixed point domain")
        return a

    weights = list(map(fixed, w.values()))
    choices = [
        [
            (
                c,
                [(units[k], fixed(v)) for k, v in c.coverage.items()],
                1 << VALID.index(c.representation_type)
                if c.representation_type in VALID
                else 0,
            )
            for c in g
        ]
        for g in groups(rows)
    ]
    # table[m][c] records exact mask m present and exact spend c.
    table = [[[-1, 0, 0, ()] for _ in range(17)] for _ in range(4)]

    def dfs(i, spend, mass, total, mask, path):
        if i == len(choices):
            cell = table[mask][spend]
            cell[1] += 1
            if total > cell[0]:
                cell[0], cell[2], cell[3] = total, 1, path
            elif total == cell[0]:
                cell[2] += 1
            return
        dfs(i + 1, spend, mass, total, mask, path)
        for c, delta, bit in choices[i]:
            if spend + c.cost > 16:
                continue
            new = mass.copy()
            value = total
            for k, x in delta:
                y = min(100, new[k] + x)
                value += weights[k] * (y - new[k])
                new[k] = y
            dfs(i + 1, spend + c.cost, new, value, mask | bit, path + (c,))

    dfs(0, 0, [0] * len(w), 0, 0, ())
    return table


def optimum(table, b, forbid):
    cells = [
        (v, -j, n, t, p)
        for m, row in enumerate(table)
        if not m & forbid
        for j, (v, n, t, p) in enumerate(row[: b + 1])
        if n
    ]
    v, _, _, _, path = max(cells, key=lambda x: x[:2])
    return path, dict(
        upper_ticks=v,
        feasible=sum(c[2] for c in cells),
        maximizers=sum(c[3] for c in cells if c[0] == v),
    )
