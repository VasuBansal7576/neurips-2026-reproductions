"""Exact schedule census. Factor storage by selection mask, never by presumed probability."""

from collections import Counter
from dataclasses import replace
from itertools import permutations

from model import B, groups, score, select


def schedules():
    for p in permutations(range(7)):
        if p.index(3) < p.index(4) and p.index(5) < p.index(6):
            yield p


def pilot(p):
    return sorted(p, key=lambda i: i >= 3) == list(range(7))


def masks():
    out = {}
    for p in schedules():
        masks = []
        for b in B:
            room = b
            m = 0
            for j in p:
                price = 1 if j in (4, 6) else 2
                if room >= price:
                    room -= price
                    m |= 1 << j
            masks.append(m)
        out["".join(map(str, p))] = [int(pilot(p)), *masks]
    assert len(out) == 1260 and sum(v[0] for v in out.values()) == 35
    for j, b in enumerate(B):
        # Positions a < d of corrections, 1 indexed. Earlier matched olds
        # have a-1 and d-3 options. Label A/B and permute the three facts.
        analytic = 12 * sum(
            (a - 1) * (d - 3) for a in range(b // 2 + 1, 7) for d in range(a + 1, 8)
        )
        assert sum(v[j + 1] & 80 == 0 for v in out.values()) == analytic
        assert all((v[j + 1] & 80) in (0, 80) for v in out.values())
    return out


def census(rows, w, s, results, choices, counts, write):
    batch = groups(rows)
    preferred = [
        next(
            x
            for x in g
            if x.representation_type == ("tombstone" if j in (4, 6) else "atomic_fact")
        )
        for j, g in enumerate(batch)
    ]
    # Independent general replay on every order for seed zero and rotating checks thereafter.
    for i, (order, flags) in enumerate(choices.items()):
        if s and i % 500 != s:
            continue
        perm = [
            replace(x, time_index=j) for j, h in enumerate(order) for x in batch[int(h)]
        ]
        for b, m in zip(B, flags[1:]):
            got = select(perm, b, w, "density_only")
            assert sorted(c.candidate_id for c in got) == sorted(
                c.candidate_id for j, c in enumerate(preferred) if m >> j & 1
            )
    for b in B:
        vals = {}
        for mask in counts[b, 0]:
            xs = [c for j, c in enumerate(preferred) if mask >> j & 1]
            v, i, n, _ = score(xs, w)
            assert n == 0
            ratio = v / results[b, "opt"]["opt"]
            vals[mask] = (ratio, int(i))
            write(mask, b, ratio, int(i))
        yield b, vals


def frequencies(choices):
    return {
        (b, p): Counter(v[j + 1] for v in choices.values() if not p or v[0])
        for j, b in enumerate(B)
        for p in (0, 1)
    }
