"""Cross-runtime IPC barrier and strictly local checkpoint restore operations."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import selectors
import signal
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing

import receiver

HERE = Path(__file__).resolve().parent
ENGINES = ("minimal", "langgraph", "mastra")
POLICIES = ("plain", "version", "guard")
OWNED = "WORKFLOW_RESTART_RUN_OWNED"


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def stable(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(data):
    return hashlib.sha256(stable(data).encode()).hexdigest()


def backup(src, dst):
    """SQLite backup folds committed WAL pages into a new closed file."""
    require(src.is_file() and not dst.exists(), "invalid backup source or destination")
    with closing(sqlite3.connect(src)) as old, closing(sqlite3.connect(dst)) as new:
        old.backup(new)
        require(new.execute("PRAGMA quick_check").fetchone() == ("ok",), "corrupt backup")


def branch(seed, root):
    root.mkdir()
    for file in ("workflow.db", "receiver.db"):
        backup(seed / file, root / file)


def stored(root, engine):
    """Direct storage check, separate from the SDK state read."""
    key, table = {"minimal": ("v", "jobs"),
                  "langgraph": ("thread_id", "checkpoints"),
                  "mastra": ("run_id", "mastra_workflow_snapshot")}[engine]
    file = root / "workflow.db"
    if not file.exists():
        return []
    with closing(sqlite3.connect(file)) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
            return []
        ids = [v for (v,) in db.execute(f"SELECT DISTINCT {key} FROM {table} ORDER BY 1")]
    return [str(v).removeprefix("v") for v in ids]


def restore(root, seed, engine):
    """Discard only this branch's workflow DB, never its current receiver."""
    before = stored(root, engine)
    ledger = receiver.history(root)
    require(before == ["1", "2"], "the newer job was not durable before restore")
    # All workers are already closed. Keep the displaced database until temporary cleanup.
    for suffix in ("", "-wal", "-shm", "-journal"):
        path = root / ("workflow.db" + suffix)
        if path.exists():
            path.rename(root / ("displaced.db" + suffix))
    backup(seed / "workflow.db", root / "workflow.db")
    after = stored(root, engine)
    later = receiver.history(root)
    require(after == ["1"] and ledger == later, "wrong restore boundary")
    return dict(before=before, after=after, ledger_before=digest(ledger), ledger_after=digest(later))


def line(proc):
    # Unbuffered stdout prevents reading ahead of the next protocol boundary.
    with selectors.DefaultSelector() as wait:
        wait.register(proc.stdout, selectors.EVENT_READ)
        require(wait.select(45), "worker did not reach next boundary")
    value = proc.stdout.readline(32769)
    require(0 < len(value) <= 32768 and value.endswith(b"\n"), "missing or malformed worker record")
    return json.loads(value)


def worker_env(root):
    env = {k: v for k, v in os.environ.items() if k in ("PATH", "LANG", "LC_ALL")}
    env.update(HOME=str(root), TMPDIR=str(root), TMP=str(root), TEMP=str(root),
               LANGSMITH_TRACING="false", LANGCHAIN_TRACING_V2="false",
               OTEL_SDK_DISABLED="true", DO_NOT_TRACK="1", MASTRA_TELEMETRY_DISABLED="1",
               PYTHONDONTWRITEBYTECODE="1", UV_THREADPOOL_SIZE="1", RAYON_NUM_THREADS="1",
               TOKIO_WORKER_THREADS="1", OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1",
               MKL_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
    return env


def invoke(root, engine, policy, phase, tick, cut="none", probe=False):
    """Only the parent commits, sends replies, injects kills and counts effects."""
    if engine == "mastra":
        cmd = ["node", "--permission", "--allow-fs-read=*", "--allow-fs-write=" + str(root),
               "--allow-addons", "--allow-worker", "--no-warnings", str(HERE / "mastra.mjs"), phase]
    else:
        cmd = [sys.executable, "-B", str(HERE / "worker.py"), engine, phase,
               "default" if probe else "matched"]
    with tempfile.TemporaryFile(dir=root) as errors:
        proc = subprocess.Popen(cmd, cwd=root, env=worker_env(root), stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=errors, bufsize=0)
        with proc:
            try:
                opened = line(proc)
                require(opened.get("event") == "open", "missing native view")
                before = opened["jobs"]
                if phase == "inspect":
                    require(proc.wait(timeout=45) == 0 and not proc.stdout.read(), "bad inspection")
                    return before
                if phase == "retry" and not probe:
                    job = before.get("1", {})
                    require(job.get("prepared") == job.get("v") == 1 and job.get("reply") is None,
                            "no pending prepared v1 at restart")
                message = line(proc)
                if probe and message.get("event") == "refused":
                    require(message["reason"] == OWNED and proc.wait(timeout=45) == 75
                            and not proc.stdout.read(), "unknown reason for refusal")
                    return dict(reason=OWNED, before=before, code=75)
                v = message.get("v")
                require(message.get("event") == "intent" and v == (2 if phase == "replace" else 1),
                        "unexpected intent")
                reply = after = None
                if cut != "before":
                    receipt = receiver.commit(root, policy, tick, v)
                if cut == "none":
                    proc.stdin.write((stable(receipt) + "\n").encode())
                    proc.stdin.flush()
                    done = line(proc)
                    require(done.get("event") == "done" and done.get("reply") == receipt, "reply mismatch")
                    after, reply = done["jobs"], done["reply"]
                    require(after[str(v)]["reply"] == reply, "reply was not checkpointed")
                    expected_exit = 0
                else:
                    require(phase == "start" and cut in ("before", "after"), "bad kill")
                    proc.kill()
                    expected_exit = -signal.SIGKILL
                code = proc.wait(timeout=45)
                require(code == expected_exit and not proc.stdout.read(), "unexpected worker exit or extra event")
                ledger = receiver.history(root)
                jobs = stored(root, engine)
                if not probe:
                    require(jobs == sorted(after if after is not None else {"1": None}),
                            "native workflow storage lost a job")
                return dict(tick=tick, phase=phase, before=before, intent=v, exit=code, cut=cut,
                            reply=reply, after=after, stored=jobs, attempts=len(ledger["attempts"]),
                            effects=len(ledger["effects"]))
            finally:
                if proc.poll() is None:
                    proc.kill()
                    proc.wait(timeout=10)
                errors.seek(0)
                err = errors.read().decode("utf8", "replace")
                if err:
                    print(err.replace(str(root), "[case]").replace(str(HERE), "[source]"), file=sys.stderr)

