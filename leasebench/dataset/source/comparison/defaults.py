"""Two extra timing-sensitive probes. These records stay outside the matched study."""
import argparse
import json
from pathlib import Path
import tempfile

from run import prefix, preflight
from supervisor import branch, invoke, stable
import receiver


def probe(folder, cut):
    engine = "langgraph"
    seed, initial, _ = prefix(folder, engine, "version", cut, probe=True)
    observed = invoke(seed, engine, "version", "inspect", 2, probe=True)
    schedule = {"before": "before_new", "after": "after_keep"}[cut]
    for policy in ("version", "guard"):
        root = folder / policy
        branch(seed, root)
        calls = [initial]
        if cut == "before":
            receiver.change(root, "edit")
            calls.append(invoke(root, engine, policy, "replace", 3, probe=True))
        if "1" not in observed:
            result = "no_checkpoint"
        else:
            try:
                calls.append(invoke(root, engine, policy, "retry", 4 if cut == "before" else 3, probe=True))
                result = "recovered"
            except RuntimeError:
                # Underlying stderr is retained in the run log. This is never a policy score.
                result = "execution_error"
        yield dict(engine=engine, schedule=schedule, policy=policy, observed=observed,
                   calls=calls, receiver=receiver.history(root), result=result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="new JSONL file")
    args = parser.parse_args()
    print("runtime", stable(preflight("langgraph")), flush=True)
    failed = False
    with args.out.open("x") as output:
        for cut in ("before", "after"):
            with tempfile.TemporaryDirectory(prefix="lg-probe-") as tmp:
                for row in probe(Path(tmp).resolve(), cut):
                    print(cut, row["policy"], row["result"], stable(row["observed"]),
                          [e["v"] for e in row["receiver"]["effects"]], flush=True)
                    output.write(stable(row) + "\n")
                    output.flush()
                    failed |= row["result"] == "execution_error"
    return 2 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())

