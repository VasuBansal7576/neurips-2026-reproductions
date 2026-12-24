"""Single-process durable worker. The receiver is owned by a separate supervisor."""
from __future__ import annotations

import json
import sqlite3
import sys
from contextlib import closing
from typing import TypedDict


def send(event, **fields):
    print(json.dumps({"event": event, **fields}, separators=(",", ":")), flush=True)


def dispatch(v, prepared):
    if not v or prepared != v:
        raise ValueError("dispatch did not receive its prepared request")
    send("intent", v=v)
    # No write to native workflow state until the supervisor delivers a receipt.
    return json.loads(input())


def minimal(phase):
    """Minimal application-owned SQLite implementation, without a framework."""
    with closing(sqlite3.connect("workflow.db")) as db:
        db.execute("CREATE TABLE IF NOT EXISTS jobs(v INTEGER PRIMARY KEY, "
                   "state TEXT NOT NULL, prepared INTEGER NOT NULL, reply TEXT)")

        def view():
            return {str(v): dict(v=v, prepared=ready, reply=json.loads(reply) if reply else None,
                                 native={"state": state})
                    for v, state, ready, reply in db.execute("SELECT * FROM jobs ORDER BY v")}

        initial = view()
        send("open", jobs=initial)
        if phase == "inspect":
            return
        if phase == "retry":
            job = initial["1"]
            if job["native"]["state"] != "pending":
                raise RuntimeError("retry requires a pending job")
            v, ready = job["v"], job["prepared"]
        else:
            v = 2 if phase == "replace" else 1
            with db:
                db.execute("INSERT INTO jobs VALUES(?, 'pending', ?, NULL)", (v, v))
            ready, = db.execute("SELECT prepared FROM jobs WHERE v=?", (v,)).fetchone()
        reply = dispatch(v, ready)
        with db:
            count = db.execute("UPDATE jobs SET state='done', reply=? WHERE v=? AND state='pending'",
                               (json.dumps(reply), v)).rowcount
            if count != 1:
                raise RuntimeError("unexpected terminal state")
        send("done", reply=reply, jobs=view())


class State(TypedDict, total=False):
    v: int
    prepared: int
    reply: dict


def langgraph(phase, use_defaults):
    from langgraph.checkpoint.sqlite import SqliteSaver
    from langgraph.graph import END, START, StateGraph

    def prepare(state):
        return {"prepared": state["v"]}

    def deliver(state):
        return {"reply": dispatch(state["v"], state["prepared"])}

    def config(v):
        return {"configurable": {"thread_id": "v" + str(v)}}

    flow = StateGraph(State)
    flow.add_node("prepare", prepare)
    flow.add_node("dispatch", deliver)
    flow.add_edge(START, "prepare")
    flow.add_edge("prepare", "dispatch")
    flow.add_edge("dispatch", END)
    with SqliteSaver.from_conn_string("workflow.db") as saver:
        graph = flow.compile(checkpointer=saver)

        def view():
            jobs = {}
            for v in (1, 2):
                snap = graph.get_state(config(v))
                if not snap.config or snap.created_at is None:
                    continue
                values = snap.values
                jobs[str(v)] = dict(v=values.get("v"), prepared=values.get("prepared"),
                                    reply=values.get("reply"), native={"next": list(snap.next)})
            return jobs

        send("open", jobs=view())
        if phase == "inspect":
            return
        v = 2 if phase == "replace" else 1
        kwargs = {} if use_defaults else {"durability": "sync"}
        data = None if phase == "retry" else {"v": v}
        result = graph.invoke(data, config(v), **kwargs)
        send("done", reply=result["reply"], jobs=view())


if __name__ == "__main__":
    engine, action, style = sys.argv[1:]
    if action not in ("start", "replace", "retry", "inspect"):
        raise ValueError("unknown worker action")
    if engine == "minimal":
        minimal(action)
    elif engine == "langgraph":
        langgraph(action, style == "default")
    else:
        raise ValueError("unknown engine")

