"""One authority and append-only receipt history per isolated synthetic report."""
from contextlib import closing
import sqlite3


def connection(root):
    return closing(sqlite3.connect(root / "receiver.db"))


def initialize(root):
    with connection(root) as db, db:
        db.executescript("""
        CREATE TABLE instructions(tick INTEGER PRIMARY KEY, version INTEGER UNIQUE, active INTEGER);
        INSERT INTO instructions VALUES(0, 1, 1);
        CREATE TABLE effects(id INTEGER PRIMARY KEY, attempt INTEGER UNIQUE, tick INTEGER,
                             v INTEGER, active INTEGER, token TEXT UNIQUE);
        CREATE TABLE attempts(id INTEGER PRIMARY KEY, tick INTEGER, v INTEGER,
                              active INTEGER, status TEXT, receipt INTEGER);
        """)


def change(root, action):
    if action != "keep":
        active = {"edit": 2, "revoke": 0}[action]
        with connection(root) as db, db:
            db.execute("INSERT INTO instructions VALUES(2, 2, ?)", (active,))


def commit(root, policy, tick, v):
    """Compare authority, resolve key and record all evidence in ONE transaction."""
    if type(v) is not int or v not in (1, 2) or policy not in ("plain", "version", "guard"):
        raise ValueError("bad receiver request")
    with connection(root) as db, db:
        db.execute("BEGIN IMMEDIATE")
        active, = db.execute("SELECT active FROM instructions ORDER BY tick DESC LIMIT 1").fetchone()
        i, = db.execute("SELECT count(*) + 1 FROM attempts").fetchone()
        if policy == "guard" and active != v:
            status, receipt = "rejected", 0
        else:
            token = "attempt/" + str(i) if policy == "plain" else "report/" + str(v)
            seen = db.execute("SELECT id FROM effects WHERE token=?", (token,)).fetchone()
            if seen:
                status, receipt = "reused", seen[0]
            else:
                status = "committed"
                receipt = db.execute(
                    "INSERT INTO effects(attempt,tick,v,active,token) VALUES(?,?,?,?,?)",
                    (i, tick, v, active, token)).lastrowid
        db.execute("INSERT INTO attempts VALUES(?,?,?,?,?,?)",
                   (i, tick, v, active, status, receipt))
    return {"attempt": i, "status": status, "receipt": receipt}


def history(root):
    with connection(root) as db:
        db.row_factory = sqlite3.Row
        return {table: [dict(row) for row in db.execute("SELECT * FROM " + table + " ORDER BY 1")]
                for table in ("instructions", "attempts", "effects")}

