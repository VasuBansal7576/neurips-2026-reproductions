import audit
from model import (
    METHODS,
    B,
    build,
    check,
    cost,
    enumerate_stores,
    optimum,
    package,
    select,
)


def run(s, ref):
    rows, w = build(s)
    pkg = package(s, rows, w)
    table = enumerate_stores(rows, w)
    out = {}
    for b in B:
        opt = optimum(table, b, 0)[1]["upper_ticks"] / 10000
        for m in METHODS + (
            "drop_marker",
            "drop_joint",
            "global_density",
            "gated_density",
            "value",
        ):
            mask = {
                "opt": 0,
                "no_tombstone_opt": 3,
                "drop_marker": 1,
                "drop_joint": 2,
            }.get(m)
            if mask is None:
                xs, cert = select(rows, b, w, m), None
            else:
                xs, cert = optimum(table, b, mask)
            v, i, n, o = check(xs, b, w)
            if cert:
                assert abs(v - cert["upper_ticks"] / 10000) < 1e-10
            assert v <= opt + 1e-10
            out[b, m] = dict(
                seed=s,
                budget=b,
                method=m,
                value=v,
                invalid=i,
                current=n,
                stale=o,
                ids=[x.candidate_id for x in xs],
                cost=cost(xs),
                certificate=cert,
                opt=opt,
                ratio=v / opt,
            )
    audit.cross(ref, pkg, rows, w, out)
    return pkg, out


if __name__ == "__main__":
    import time

    tic = time.monotonic()
    ref = audit.pinned()
    for s in range(5):
        p, a = run(s, ref)
        print(s, a[8, "opt"])
    print("seconds", time.monotonic() - tic)
