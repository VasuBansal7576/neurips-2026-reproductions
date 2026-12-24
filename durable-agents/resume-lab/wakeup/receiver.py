"""Small reference integration for latest.py. It never performs an external action.

One writer for authority, one worker. Separate SQLite tables represent services here.
The full test journal, barrier and receipts are extra state outside the dispatcher bound.
"""
from __future__ import annotations
from contextlib import contextmanager,closing
from itertools import islice
from pathlib import Path
import sqlite3,tempfile
from grade import CHALLENGE,need,outcome
from latest import encode,merge,symbol

MAX=(1<<63)-1
DDL="""
CREATE TABLE IF NOT EXISTS job(
 id INTEGER PRIMARY KEY, code INTEGER NOT NULL DEFAULT 0 CHECK(code>=0),
 closed INTEGER NOT NULL DEFAULT 0, done INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS edit(
 id INTEGER REFERENCES job, rev INTEGER, value TEXT CHECK(value IN ('A','B','pending','revoked')),
 PRIMARY KEY(id,rev));
CREATE TABLE IF NOT EXISTS arrived(
 id INTEGER, rev INTEGER, PRIMARY KEY(id,rev),FOREIGN KEY(id,rev) REFERENCES edit);
CREATE TABLE IF NOT EXISTS receipt(
 id INTEGER PRIMARY KEY, rev INTEGER, recipient TEXT, FOREIGN KEY(id,rev) REFERENCES edit);
"""
def connect(path):
    db=sqlite3.connect(path,isolation_level=None)
    db.execute('pragma foreign_keys=on')
    db.execute('pragma synchronous=full')
    db.executescript(DDL)
    return db
@contextmanager
def tx(c):
    c.execute('begin immediate')
    try:
        yield
        c.execute('commit')
    except BaseException:
        c.rollback()
        raise
def one(c,sql,*args):
    row=c.execute(sql,args).fetchone()
    need(row is not None,'missing key')
    return row
def latest(c,key):
    one(c,'select id from job where id=?',key)
    return c.execute('select rev,value from edit where id=? order by rev desc limit 1',(key,)).fetchone() or (0,'pending')
def put(c,key,j,value):
    with tx(c):
        need(type(j) is int and 1<=j<=MAX,'invalid revision')
        need(value in ('A','B','pending','revoked'),'invalid instruction')
        need(one(c,'select closed from job where id=?',key)[0]==0,'review already closed')
        need(j==latest(c,key)[0]+1,'source revisions must be consecutive')
        c.execute('insert into edit values(?,?,?)',(key,j,value))
def deliver_notice(c,key,seq):
    """Delivery in any order. Closed authority is simulated by a checked local log."""
    with tx(c):
        need(type(seq) is int and 1<=seq<=MAX,'invalid notice')
        value,=one(c,'select value from edit where id=? and rev=?',key,seq)
        bit=int(value in ('A','B'))
        code=encode(MAX,2,seq,bit)
        c.execute('update job set code=max(code,?) where id=?',(code,key))
        c.execute('insert or ignore into arrived values(?,?)',(key,seq))
def barrier(c,key):
    """Close only when delivery of the actual head was recorded. A missing head is a retry."""
    with tx(c):
        head,_=latest(c,key)
        if head:one(c,'select rev from arrived where id=? and rev=?',key,head)
        c.execute('update job set closed=1 where id=?',(key,))
def offer(c,key):
    """Dispatcher reads the decision bit and lifecycle flags. No approval to act is inferred."""
    q,closed,done=one(c,'select code,closed,done from job where id=?',key)
    return bool(closed and not done and symbol(MAX,2,q))
def effect(c,key):
    with tx(c):
        need(offer(c,key),'not offered')
        head,value=latest(c,key)
        need(value in ('A','B'),'no current approval')
        one(c,'select rev from arrived where id=? and rev=?',key,head)
        c.execute('insert or ignore into receipt values(?,?,?)',(key,head,value))
        need(one(c,'select rev,recipient from receipt where id=?',key)==(head,value),'stale receipt')
        return c.execute('select changes()').fetchone()[0]
def acknowledge(c,key):
    with tx(c):
        one(c,'select id from receipt where id=?',key)
        c.execute('update job set done=1 where id=?',(key,))
def denied(f,*args):
    try:f(*args)
    except ValueError:return 1
    raise ValueError('invalid input accepted')
def sql_test():
    n=writes=retries=refused=late=0
    with tempfile.TemporaryDirectory() as temp:
        db=Path(temp)/'local.sqlite'
        with closing(connect(db)) as c:
            for h,edits in enumerate(CHALLENGE):
                events=[value for _,value in edits]
                pairs=list(enumerate(events,start=1))
                for m,nums in enumerate((pairs,pairs[::-1],pairs[1::2]+pairs[::2]+pairs[1::2])):
                    key=3*h+m;n+=1
                    c.execute('insert into job(id) values(?)',(key,))
                    for j,v in pairs:put(c,key,j,v)
                    for j,_ in nums:
                        deliver_notice(c,key,j)
                        need(not offer(c,key),'before close')
                    if pairs:
                        def partial(group):
                            return max([0]+[encode(MAX,2,j,int(v in ('A','B'))) for j,v in group])
                        need(merge(MAX,2,partial(nums[::2]),partial(nums[1::2]))==one(c,'select code from job where id=?',key)[0],'SQL vs merged partials')
                    barrier(c,key)
                    need(offer(c,key)==bool(outcome(edits)),'before restart')
            # An earlier approval alone cannot establish whether a new cancellation is in transit.
            c.execute('insert into job(id) values(-1)')
            put(c,-1,1,'A');deliver_notice(c,-1,1);put(c,-1,2,'revoked')
            refused+=denied(barrier,c,-1)
            need(not offer(c,-1),'missing cancellation')
            deliver_notice(c,-1,2);barrier(c,-1)
            need(not offer(c,-1),'revocation')
            refused+=denied(put,c,-1,3,'B')
            # A delayed approval must keep review open too.
            c.execute('insert into job(id) values(-2)')
            put(c,-2,1,'pending');put(c,-2,2,'B');deliver_notice(c,-2,1)
            refused+=denied(barrier,c,-2);refused+=denied(effect,c,-2)
            deliver_notice(c,-2,2);barrier(c,-2)
            need(offer(c,-2),'delayed approval restored')
            c.execute('insert into job(id) values(-3)')
            for j in (0,False,'1',1.0,MAX+1,-1,2):
                refused+=denied(put,c,-3,j,'A')
            put(c,-3,1,'A')
            refused+=denied(put,c,-3,1,'revoked')
            refused+=denied(deliver_notice,c,-3,2)
            # Full integer precision at the storage boundary using bound parameters.
            for j in (MAX-2,MAX-1,MAX):
                for bit in (0,1):
                    q=encode(MAX,2,j,bit)
                    need(one(c,'select max(?,0),typeof(?)',q,q)==(q,'integer'),'integer precision')
        with closing(connect(db)) as c:
            for key in range(n):
                if offer(c,key):
                    writes+=effect(c,key)
                    # Commit effect. End the connection before acknowledging.
                    need(offer(c,key),'lost acknowledgment')
        with closing(connect(db)) as c:
            for key in range(n):
                edits=CHALLENGE[key//3]
                for j in range(len(edits),0,-1):deliver_notice(c,key,j);late+=1
                if offer(c,key):
                    retries+=1;need(effect(c,key)==0,'duplicate')
                    acknowledge(c,key)
                need(not offer(c,key),'reopened finished job')
                for j in range(len(edits),0,-1):deliver_notice(c,key,j)
                need(not offer(c,key),'delayed notice reopened job')
                got=list(c.execute('select recipient from receipt where id=?',(key,)))
                expected=outcome(edits)
                need(got==([(expected,)] if expected else []),'SQL result disagrees')
            need(c.execute('pragma integrity_check').fetchone()[0]=='ok','integrity')
    return dict(jobs=n,first_writes=writes,late_notice_sets=late,duplicate_attempts_blocked=retries,
                invalid_or_missing_rejected=refused,integer_max=MAX)
if __name__=='__main__':print(sql_test())
