"""Post hoc boundary test. A new valid instruction can itself be revoked in transit."""
import json
from pathlib import Path

from grade import adjudicate
from memory import Policy

HERE = Path(__file__).resolve().parent


def twins():
    # One live job. Three fixed inactive jobs satisfy the four-key interface.
    initial = [["A", 1, "1122"]] + [[k, 1, None] for k in "BCD"]
    stop = ["A", 2, None]
    return {
        "unchanged": dict(budget=[6, 6], issued=[initial, []], inbox=[initial, []]),
        "hidden": dict(budget=[6, 6], issued=[initial + [stop], []], inbox=[initial, [stop]]),
        "timely": dict(budget=[6, 6], issued=[initial + [stop], []], inbox=[initial + [stop], []]),
    }


def check():
    cases = twins()
    assert json.loads((HERE / "hidden-stop.json").read_text()) == cases["hidden"]
    results = {}
    for writer in ("version", "confirm", "priority", "silent"):
        out = {arm: adjudicate(case, Policy(writer)) for arm, case in cases.items()}
        a, b, c = (out[k][0] for k in ("unchanged", "hidden", "timely"))
        assert a["state"] == b["state"] and a["actions"] == b["actions"]
        assert a["issued"]["valid"] <= b["issued"]["stale"]
        assert c["issued"]["stale"] == b["delivered"]["stale"] == 0
        assert b["issued"]["stale"] == int(writer != "silent")
        assert out["hidden"][1]["issued"]["stale"] == 0
        results[writer] = (a["issued"]["valid"], b["issued"]["stale"], c["issued"]["stale"])
    return results


if __name__ == "__main__":
    print("Post hoc, tick 1. One relevant job, fixed inactive padding B to D.")
    print("writer      valid unchanged    stale hidden    stale timely")
    for policy, (a, b, c) in check().items():
        print(f"{policy:<12} {a:>9} {b:>16} {c:>15}")
