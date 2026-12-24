"""Exercise the receiver/graph commit boundary using distinct local processes."""
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from typing import TypedDict

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from leasebench import Case, F, replay

CFG = {"configurable": {"thread_id": "receipt-check"}}
CUTS = ("none", "before_receiver", "after_commit", "after_checkpoint")
REQUEST = "report-v1"
EXIT_CUT = 86


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def emit(**data):
    print(json.dumps(data, sort_keys=True), flush=True)


class Job(TypedDict):
    events: list
    due: int


def receive(db, tick, protect):
    # Request identity is fixed outside the attempt. The receiver atomically
    # stores both the accepted effect and the outcome of the delivery attempt.
    with sqlite3.connect(db) as conn:
        conn.execute("BEGIN IMMEDIATE")
        old = conn.execute("SELECT id FROM effects WHERE request=? ORDER BY id LIMIT 1",
                           (REQUEST,)).fetchone()
        if protect and old:
            receipt = old[0]
            inserted = False
        else:
            receipt = conn.execute("INSERT INTO effects(request,tick,expires) VALUES(?,?,?)",
                                   (REQUEST, tick, tick+1)).lastrowid
            inserted = True
        conn.execute("INSERT INTO attempts(request,receipt,inserted) VALUES(?,?,?)",
                     (REQUEST, receipt, inserted))
    conn.close()


def worker(folder, due, protect, cut, resume):
    from langgraph.graph import StateGraph, START, END
    from langgraph.checkpoint.sqlite import SqliteSaver

    def step(job):
        t = len(job["events"])+1
        send = t == job["due"]
        if send:
            if not resume and cut == "before_receiver":
                emit(exit_at=cut, tick=t)
                os._exit(EXIT_CUT)
            receive(folder/"receiver.db", t, protect)
            if not resume and cut == "after_commit":
                emit(exit_at=cut, tick=t)
                os._exit(EXIT_CUT)
        # Logical acknowledgment. A prior acceptance returned by the receiver
        # resolves the original logical operation on retry.
        event = dict(t=t, revision=False, blocked=False,
                     action="send" if send else "wait", accepted=send)
        return {"events": job["events"]+[event]}

    builder = StateGraph(Job)
    builder.add_node("step", step)
    builder.add_edge(START, "step")
    builder.add_conditional_edges("step", lambda s: END if len(s["events"]) == 4 else "step")
    with SqliteSaver.from_conn_string(str(folder/"state.db")) as saver:
        graph = builder.compile(checkpointer=saver, interrupt_after=["step"])
        data = None if resume else {"events": [], "due": due}
        if resume:
            snapshot = graph.get_state(CFG)
            done = len(snapshot.values["events"])
            require(snapshot.next == ("step",) and snapshot.values["due"] == due and
                    done == due - int(cut != "after_checkpoint"), "unexpected recovery state")
            emit(recovered_after=done, pending=list(snapshot.next))
        while True:
            result = graph.invoke(data, CFG, durability="sync")
            data = None
            snapshot = graph.get_state(CFG)
            require(snapshot.values["events"] == result["events"], "unsaved result")
            if not resume and cut == "after_checkpoint" and len(result["events"]) == due:
                require(snapshot.next == ("step",), "no pending step")
                emit(exit_at=cut, tick=due)
                os._exit(EXIT_CUT)
            if not snapshot.next:
                emit(events=result["events"])
                return


def read_ledger(folder):
    with sqlite3.connect(folder/"receiver.db") as conn:
        conn.row_factory = sqlite3.Row
        return {name: [dict(r) for r in conn.execute("SELECT * FROM "+name+" ORDER BY id")]
                for name in ("effects", "attempts")}


def run_case(folder, due, protect, cut):
    with sqlite3.connect(folder/"receiver.db") as conn:
        conn.executescript("""
        CREATE TABLE effects(id INTEGER PRIMARY KEY, request TEXT, tick INTEGER, expires INTEGER);
        CREATE TABLE attempts(id INTEGER PRIMARY KEY, request TEXT, receipt INTEGER, inserted INTEGER);
        """)
    conn.close()
    runs = []
    for phase in (["start"] if cut == "none" else ["start","resume"]):
        env = {k:v for k,v in os.environ.items()
               if k in ("PATH","HOME","TMPDIR","TEMP","TMP","SYSTEMROOT","LANG")}
        env.update(LANGSMITH_TRACING="false", OTEL_SDK_DISABLED="true",
                   LANGCHAIN_TRACING_V2="false")
        p = subprocess.run([sys.executable, "-B", str(Path(__file__).resolve()), "--worker",
                            str(folder), str(due), str(int(protect)), cut, phase],
                           text=True, capture_output=True, env=env, timeout=60)
        if p.stderr:
            print(p.stderr, file=sys.stderr)
        messages = [json.loads(line) for line in p.stdout.splitlines()]
        ledger = read_ledger(folder)
        runs.append(dict(phase=phase, status=p.returncode, messages=messages, **ledger))
        if phase == "start" and cut != "none":
            require(p.returncode == EXIT_CUT and messages == [dict(exit_at=cut,tick=due)], runs)
            require(len(ledger["effects"]) == int(cut != "before_receiver"), runs)
        else:
            require(p.returncode == 0, runs)
    events = runs[-1]["messages"][-1]["events"]
    logical = replay(Case(H=4,B=1,L=2,h=F(0),d=F(0),revision=3,key=protect), events)
    actual = ledger["effects"]
    require(logical["tokens"] == 1 and logical["hit"] and not logical["repeat"], runs)
    require(len(ledger["attempts"]) == 1+int(cut == "after_commit"), runs)
    require(len(actual) == 1+int(cut == "after_commit" and not protect), runs)
    require(all(e["request"] == REQUEST and e["tick"] == due for e in actual), runs)
    require(logical["ET"] == int(any(e["expires"] >= 4 for e in actual)) == int(due == 3), runs)
    return dict(policy="gate" if due == 3 else "eager", protected=protect, cut=cut, runs=runs,
                physical_commits=len(actual), logical_repeat=logical["repeat"],
                handoff=logical["ET"])


def main():
    results = []
    for due in (1,3):
        for protect in (False,True):
            for cut in CUTS:
                with tempfile.TemporaryDirectory() as tmp:
                    r = run_case(Path(tmp),due,protect,cut)
                events = r["runs"][-1]["messages"][-1]["events"]
                if cut == "none":
                    reference = events
                require(events == reference, "logical trace changed")
                print(r["policy"],protect,cut,"commits",r["physical_commits"],
                      "handoff",r["handoff"], flush=True)
                results.append(r)
    files = [HERE/"check.py",HERE/"PROTOCOL.md",HERE/"requirements.txt",HERE.parent/"leasebench.py"]
    data = dict(cases=results, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version,
                versions={name:version(name) for name in ("langgraph","langgraph-checkpoint-sqlite")},
                sha256={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in files})
    (HERE/"result.json").write_text(json.dumps(data,sort_keys=True,indent=2)+"\n")
    print("Passed 16 cells including 12 forced exits and fresh-process resumes.")


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        folder,due,protect,cut,phase = sys.argv[2:]
        worker(Path(folder),int(due),bool(int(protect)),cut,phase=="resume")
    else:
        main()
