"""Run POSIX recovery fixtures serially. Never writes to the shipped records."""
from __future__ import annotations

import argparse
import json
import os
import platform
import sqlite3
import subprocess
import sys
import tempfile
import time
from importlib.metadata import version
from pathlib import Path

import receiver
from supervisor import (ENGINES, HERE, POLICIES, branch, digest, invoke, require,
                        restore, stable, stored)

SCHEDULES = json.loads((HERE / "schedules.json").read_text())
MASTRA_WAIT = 16.0  # Default 15 s ownership interval plus one second of margin.


def preflight(engine):
    require(os.name == "posix", "process kill and select require a POSIX host")
    details = dict(engine=engine, python=platform.python_version(), sqlite=sqlite3.sqlite_version)
    if engine == "langgraph":
        for name in ("langgraph", "langgraph-checkpoint-sqlite", "langgraph-checkpoint"):
            details[name] = version(name)
            require(name + "==" + details[name] in (HERE / "requirements.txt").read_text().splitlines(),
                    name + " version does not match requirements.txt")
    if engine == "mastra":
        details["node"] = subprocess.check_output(["node", "--version"], text=True).strip()
        require(int(details["node"].split(".")[0][1:]) >= 26, "use Node 26 with network permissions")
        lock = json.loads((HERE / "package-lock.json").read_text())["packages"]
        for name in ("@mastra/core", "@mastra/libsql", "@libsql/client", "libsql", "zod"):
            module = "node_modules/" + name
            details[name] = json.loads((HERE / module / "package.json").read_text())["version"]
            require(details[name] == lock[module]["version"], name + " version does not match lock")
    return details


def prefix(base, engine, policy, cut, probe=False):
    seed = base / cut
    seed.mkdir()
    receiver.initialize(seed)
    event = invoke(seed, engine, policy, "start", 1, cut, probe)
    if cut != "none":
        require(event["attempts"] == event["effects"] == int(cut == "after"), "wrong crash boundary")
    return seed, event, time.monotonic()


def continue_case(base, engine, policy, plan, seed, event, died):
    calls, rollback = [event], None
    root = seed
    if plan["cut"] != "none":
        if engine == "mastra":
            time.sleep(max(0.0, died + MASTRA_WAIT - time.monotonic()))
        root = base / plan["id"]
        branch(seed, root)
        receiver.change(root, plan["change"])
        tick = 2
        for action in plan["actions"]:
            if action == "restore":
                rollback = restore(root, seed, engine)
                continue
            tick += 1
            require(tick <= 2 + plan["slots"] and tick <= 4, "slot budget exceeded")
            calls.append(invoke(root, engine, policy, action, tick))
    return dict(engine=engine, policy=policy, schedule=plan["id"], calls=calls,
                restore=rollback, receiver=receiver.history(root))


def run_group(out, engine, policy, schedules):
    filename = out / (engine + "-" + policy + ".jsonl")
    cuts = {p["cut"] for p in schedules}
    with filename.open("x") as fp, tempfile.TemporaryDirectory(prefix="lease-") as temp:
        base = Path(temp).resolve()
        seeds = {}
        # Start the two independent cuts first. Clocks are read only to respect native leases.
        for cut in ("before", "after", "none"):
            if cut not in cuts:
                continue
            seeds[cut] = prefix(base, engine, policy, cut)
            print(engine, policy, "prefix", cut, stable(seeds[cut][1]), flush=True)
        for s in schedules:
            row = continue_case(base, engine, policy, s, *seeds[s["cut"]])
            fp.write(stable(row) + "\n")
            fp.flush()
            print(engine, policy, s["id"], "effects", [e["v"] for e in row["receiver"]["effects"]],
                  digest(row), flush=True)


def capability(out, engine):
    """Separate observations of defaults. No matched policy ranking uses these."""
    file = out / (engine + "-capabilities.jsonl")
    with file.open("x") as fp:
        for cut in (("before", "after") if engine == "langgraph" else ("before",)):
            with tempfile.TemporaryDirectory(prefix="capability-") as tmp:
                seed, start, _ = prefix(Path(tmp).resolve(), engine, "plain", cut, True)
                details = dict(engine=engine, cut=cut, start=start, ids=stored(seed, engine))
                if engine == "langgraph":
                    details["observed"] = invoke(seed, engine, "plain", "inspect", 2, probe=True)
                else:
                    details["immediate"] = invoke(seed, engine, "plain", "retry", 3, probe=True)
                details["receiver"] = receiver.history(seed)
                fp.write(stable(details) + "\n")
                fp.flush()
                print(stable(details), flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path, help="new output folder or a folder without these files")
    p.add_argument("--engine", choices=ENGINES)
    p.add_argument("--policy", choices=POLICIES)
    p.add_argument("--schedule", choices=[s["id"] for s in SCHEDULES])
    p.add_argument("--capabilities", action="store_true", help="separate timing-dependent default probes only")
    args = p.parse_args()
    if args.capabilities and (args.policy or args.schedule or args.engine == "minimal"):
        p.error("capability probes apply to unmodified framework defaults only")
    engines = [args.engine] if args.engine else [e for e in ENGINES if e != "minimal" or not args.capabilities]
    policies = [args.policy] if args.policy else POLICIES
    schedules = [s for s in SCHEDULES if args.schedule in (None, s["id"])]
    out = args.out.resolve()
    require(out != HERE / "records", "use a separate results directory")
    out.mkdir(parents=True, exist_ok=True)
    for engine in engines:
        print("runtime", stable(preflight(engine)), flush=True)
        if args.capabilities:
            capability(out, engine)
        else:
            for policy in policies:
                run_group(out, engine, policy, schedules)


if __name__ == "__main__":
    main()

