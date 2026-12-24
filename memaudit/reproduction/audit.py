"""Release cross-check only. Never feeds optimization or policy decisions."""

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from model import METHODS, VALID, B, check, cost


def pinned():
    root = Path("reference")
    pin = json.loads((root / "pin.json").read_text())
    for f, h in pin["blobs"].items():
        d = (root / f).read_bytes()
        assert hashlib.sha1(b"blob %d\0" % len(d) + d).hexdigest() == h, f
    from reference.oraclemem import evaluate

    return evaluate


def inspect_package(ref, pkg):
    instance = ref.generate_named_distribution("base", pkg["seed"])
    assert json.loads(json.dumps(asdict(instance))) == pkg
    return instance


def cross(ref, pkg, rows, w, ours):
    inst = inspect_package(ref, pkg)
    lookup = {x.candidate_id: x for x in rows}
    for r in ref.evaluate_instance(inst, B, methods=METHODS):
        a = ours[r.budget, r.method]
        xs = [lookup[k] for k in r.selected_candidate_ids]
        assert (
            r.group_feasible
            and r.budget_feasible
            and r.selected_cost == cost(xs) == a["cost"]
        )
        if r.method == "no_tombstone_opt":
            assert all(c.representation_type not in VALID for c in xs)
        metrics = check(xs, r.budget, w)
        result = [
            r.objective_value,
            *(
                r.update_metrics[k + "_units_covered"]
                for k in ("invalidation", "current", "stale_positive")
            ),
        ]
        for x, y, z in zip(
            metrics, result, [a[k] for k in ("value", "invalid", "current", "stale")]
        ):
            assert abs(x - y) < 1e-10 and abs(x - z) < 1e-10, (a, r)
        assert (
            abs(r.ratio_to_opt - a["ratio"]) < 1e-10
            and abs(r.optimum_value - a["opt"]) < 1e-10
        )
        if list(r.selected_candidate_ids) != a["ids"]:
            assert (
                r.method in ("opt", "no_tombstone_opt")
                and a["certificate"]["maximizers"] > 1
            ), (a, r)
            a["alternative_reference_witness"] = list(r.selected_candidate_ids)
        a["reference_ratio"] = r.ratio_to_opt
    assert all("reference_ratio" in v for (b, m), v in ours.items() if m in METHODS)
