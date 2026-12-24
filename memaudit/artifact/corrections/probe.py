"""Grade one local case against both clocks, or print a development case."""
import argparse
import importlib.util
import json
from pathlib import Path

from cases import ARMS, materialize, read
from grade import adjudicate, validate
from memory import POLICIES, Policy


def unique_object(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON key")
    return obj


def load_policy(path):
    """Only import code you trust. This local extension point is not a sandbox."""
    spec = importlib.util.spec_from_file_location("local_afterwrite_policy", path)
    if spec is None or spec.loader is None:
        raise ValueError("expected a Python source file")
    plugin = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(plugin)
    if not all(callable(getattr(plugin, name, None)) for name in ("write", "read")):
        raise ValueError("provide write and read functions")
    return plugin


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--case", type=Path, help="local synthetic case JSON")
    src.add_argument("--arm", choices=ARMS, help="development example, default late")
    engine = ap.add_mutually_exclusive_group()
    engine.add_argument("--policy", choices=POLICIES, default="version")
    engine.add_argument("--plugin", type=Path, help="trusted local Python source")
    ap.add_argument("--print-case", action="store_true", help="emit input without scoring")
    ap.add_argument("--json", action="store_true", help="all byte snapshots and outcomes")
    ap.add_argument("--fail-stale", choices=["issued", "delivered"],
                    help="exit 2 on any stale action by this reference")
    ap.add_argument("--min-valid", type=int, help="exit 2 below total issued valid completions")
    args = ap.parse_args()
    if args.min_valid is not None and args.min_valid < 0:
        ap.error("use a nonnegative floor")
    if args.print_case and (args.fail_stale or args.min_valid is not None or args.json):
        ap.error("print-case cannot run evaluation gates")
    case = (json.loads(args.case.read_text(), object_pairs_hook=unique_object) if args.case
            else materialize(read("dev")[0], args.arm or "late"))
    validate(case)
    if args.print_case:
        print(json.dumps(case, indent=2))
        return
    policy = load_policy(args.plugin) if args.plugin else Policy(args.policy)
    rows = adjudicate(case, policy, snapshots=True)
    if args.json:
        print(json.dumps(rows, indent=2))
    else:
        print("tick  bytes    issued valid / stale / hold    stale by inbox   simulated sends")
        for row in rows:
            y = row["issued"]
            sends = " ".join(k + "=" + v for k, v in sorted(row["actions"].items()))
            print(f"{row['tick']:>4}  {row['used']:>2}/{row['cap']:<2}         "
                  f"{y['valid']:>2}      {y['stale']:>2}      {y['abstain']:>2}           "
                  f"{row['delivered']['stale']:>2}           {sends or 'none'}")
    if args.fail_stale and any(x[args.fail_stale]["stale"] for x in rows):
        raise SystemExit(2)
    if args.min_valid is not None and sum(x["issued"]["valid"] for x in rows) < args.min_valid:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
