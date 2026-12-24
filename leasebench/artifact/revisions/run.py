"""Scripted LangGraph process recovery. Only local, per-case SQLite files are used."""
import hashlib
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
from typing import TypedDict

HERE = Path(__file__).resolve().parent
MODES = ("slot", "version", "guarded")
EXIT = 87


def require(ok, detail):
    if not ok:
        raise RuntimeError(detail)


def connect(root):
    return sqlite3.connect(root / "receiver.sqlite")


def receive(root, mode, request):
    with closing(connect(root)) as conn, conn:
        conn.execute("BEGIN IMMEDIATE")
        current, = conn.execute("SELECT MAX(v) FROM instructions").fetchone()
        key = "report" if mode == "slot" else "report/" + str(request)
        if mode == "guarded" and request != current:
            status, receipt, applied = "rejected", 0, 0
        else:
            prior = conn.execute("SELECT id, v FROM effects WHERE token=?", (key,)).fetchone()
            if prior:
                status, (receipt, applied) = "reused", prior
            else:
                receipt = conn.execute("INSERT INTO effects(token,v,active) VALUES(?,?,?)",
                                       (key, request, current)).lastrowid
                status, applied = "committed", request
        i = conn.execute("INSERT INTO attempts(v,active,status,receipt) VALUES(?,?,?,?)",
                         (request,current,status,receipt)).lastrowid
    return dict(attempt=i, request=request, status=status, receipt=receipt, applied=applied)


class State(TypedDict):
    request: int
    reply: dict


def worker(root, mode, action, cut):
    from langgraph.graph import StateGraph, START, END
    from langgraph.checkpoint.sqlite import SqliteSaver

    def stop(at):
        if action == "submit" and at == cut:
            print(json.dumps(dict(exit_at=at)), flush=True)
            os._exit(EXIT)

    def dispatch(state):
        stop("before")
        reply = receive(root, mode, state["request"])
        stop("after")
        return {"reply": reply}

    request = 2 if action == "replace" else 1
    cfg = {"configurable":{"thread_id":"instruction-"+str(request)}}
    graph = StateGraph(State)
    graph.add_node("dispatch", dispatch)
    graph.add_edge(START,"dispatch")
    graph.add_edge("dispatch",END)
    with SqliteSaver.from_conn_string(str(root/"state.sqlite")) as saver:
        app = graph.compile(checkpointer=saver)
        pending = []
        data = {"request":request}
        if action == "resume":
            snapshot = app.get_state(cfg)
            pending = list(snapshot.next)
            require(pending == ["dispatch"] and snapshot.values == {"request":1}, "lost checkpoint")
            data = None
        result = app.invoke(data, cfg, durability="sync")
        final = app.get_state(cfg)
        require(not final.next and final.values == result, "reply missing from checkpoint")
        print(json.dumps(dict(pending=pending, reply=result["reply"])),flush=True)


def trial(root, mode, cut, order):
    with closing(connect(root)) as db, db:
        db.executescript("""
        CREATE TABLE instructions(v INTEGER PRIMARY KEY, after_attempt INTEGER);
        INSERT INTO instructions VALUES(1,0);
        CREATE TABLE effects(id INTEGER PRIMARY KEY, token TEXT UNIQUE, v INTEGER, active INTEGER);
        CREATE TABLE attempts(id INTEGER PRIMARY KEY, v INTEGER, active INTEGER, status TEXT, receipt INTEGER);
        """)
    phases = ["submit"]
    if cut != "none":
        phases += {"unchanged":["resume"],"old_first":["resume","replace"],
                   "new_first":["replace","resume"]}[order]
    runs = []
    env = {k:v for k,v in os.environ.items() if k in ("HOME","LANG","PATH","TMPDIR","TEMP","TMP","SYSTEMROOT")}
    env.update(LANGSMITH_TRACING="false",LANGCHAIN_TRACING_V2="false",OTEL_SDK_DISABLED="true")
    for index, phase in enumerate(phases):
        if index == 1 and order != "unchanged":
            with closing(connect(root)) as db, db:
                db.execute("INSERT INTO instructions SELECT 2, COUNT(*) FROM attempts")
        p = subprocess.run([sys.executable,"-B",str(HERE/"run.py"),"--worker",str(root),mode,phase,cut],
                           capture_output=True,text=True,env=env,timeout=90)
        if p.stderr:
            print(p.stderr,file=sys.stderr)
        crashed = phase=="submit" and cut!="none"
        require(p.returncode == (EXIT if crashed else 0), (phase,p.returncode,p.stdout))
        message = json.loads(p.stdout)
        if crashed:
            require(message=={"exit_at":cut}, "wrong exit")
        with closing(connect(root)) as db:
            counts = db.execute("SELECT (SELECT COUNT(*) FROM attempts), COUNT(*) FROM effects").fetchone()
        runs.append(dict(phase=phase, code=p.returncode, attempts=counts[0], commits=counts[1], **message))
    with closing(connect(root)) as db:
        db.row_factory = sqlite3.Row
        ledger = {table:[dict(row) for row in db.execute("SELECT * FROM "+table+" ORDER BY 1")]
                  for table in ("instructions","attempts","effects")}
    return dict(mode=mode,cut=cut,order=order,logical=runs,receiver=ledger)


def main():
    cases=[]
    designs=[("none","unchanged")]+[(c,o) for c in ("before","after")
                                      for o in ("unchanged","old_first","new_first")]
    for cut,order in designs:
        for mode in MODES:
            with tempfile.TemporaryDirectory() as tmp:
                record = trial(Path(tmp),mode,cut,order)
            print(cut,order,mode,"physical versions",[r["v"] for r in record["receiver"]["effects"]],flush=True)
            cases.append(record)
    report=dict(python=sys.version.split()[0],sqlite=sqlite3.sqlite_version,
                packages={k:version(k) for k in ("langgraph","langgraph-checkpoint-sqlite")},
                hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in (HERE/"PROTOCOL.md", HERE/"run.py", HERE.parent/"restart/requirements.txt")},
                cases=cases)
    (HERE/"results.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")


if __name__=="__main__":
    if sys.argv[1:2]==["--worker"]:
        worker(Path(sys.argv[2]),*sys.argv[3:])
    else:
        main()
