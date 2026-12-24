"""Run all local tests, or independently bind a fresh execution to the saved logical outcomes."""
from __future__ import annotations
import argparse,copy,sqlite3
from contextlib import closing
from pathlib import Path
from grade import grade,stream,evaluate,load,fetch,sha,require_equal,need,ROOT,ENGINES
from order import challenge
from multi import prove
from receiver import sql_test
from latest import encode,step,merge,symbol
import json

def sql_observations(root):
    receipt=load(fetch(root/'receipt.json'))
    counts={}
    for engine in ENGINES:
        source=stream(root,receipt,engine,'rescue')
        job_ids={row['id'] for row in source}
        counts[engine]={}
        for fname in ('workflow.db','application.db'):
            p=root/engine/fname
            expected=receipt['observations'][engine]['stages'][-1]['stores'][fname]
            need(expected['bytes']==p.stat().st_size and expected['sha256']==sha(fetch(p)),'post-run DB identity')
            need(not Path(str(p)+'-wal').exists(),'requires closed checkpointed store')
            with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)) as conn:
                need(conn.execute('pragma integrity_check').fetchone()[0]=='ok','database integrity')
                if fname=='application.db':
                    conn.row_factory=sqlite3.Row
                    n=0
                    for row in source:
                        key=(row['id'],)
                        logs=[dict(a) for a in conn.execute('select phase,action,rev,goal,dirty,detail from audit where id=? order by n',key)]
                        delivered=[dict(a) for a in conn.execute('select phase,rev,recipient from deliveries where id=?',key)]
                        require_equal(row['log'],logs,'actual DB vs audit log')
                        require_equal(row['effects'],delivered,'actual DB vs effects')
                        n+=len(logs)
                    need(n==conn.execute('select count(*) from audit').fetchone()[0],'unrepresented rows')
                    need(sum(len(row['effects']) for row in source)==conn.execute('select count(*) from deliveries').fetchone()[0],'unrepresented writes')
                    counts[engine]['observations']=n
                else:
                    sql=('select run_id,length(snapshot) from mastra_workflow_snapshot' if engine=='mastra' else
                         "select thread_id,length(checkpoint) from checkpoints where checkpoint_ns=''")
                    native=list(conn.execute(sql))
                    need({key for key,_ in native}==job_ids and all(n>0 for _,n in native),'native DB identities')
                    counts[engine].update(ids=len(job_ids),native_rows=len(native))
    return counts

def reject(f,*a):
    try:f(*a)
    except ValueError:return 1
    raise ValueError('bad input survived')
def tamper(d):
    receipt=load(fetch(d/'receipt.json'))
    x=stream(d,receipt,'mastra','drain');y=stream(d,receipt,'mastra','rescue')
    n=0
    for target in [x,y]:
        for bad in ('drop','order','dup','status','approval','bit','revision','effect','claim','phase','extra','details','native'):
            z=list(target)
            if bad=='drop':z.pop()
            elif bad=='order':z.reverse()
            elif bad=='dup':z[0]=z[1]
            else:
                z[18]=r=copy.deepcopy(target[18])
                if bad=='status':r['log'][-1]['detail']='unknown'
                if bad=='approval':r['log'][2]['goal']='revoked'
                if bad=='bit':r['log'][3]['dirty']=0
                if bad=='revision':r['log'][2]['rev']+=1
                if bad=='effect':r['effects'][0]['recipient']='B'
                if bad=='claim':r['log']=[a for a in r['log'] if a['action']!='claim']
                if bad=='phase':r['effects'][0]['phase']='admit'
                if bad=='extra':r['other']=1
                if bad=='details':r['log'][1]['detail']='unknown'
                if bad=='native':r['id']+='-unbound'
            # Test semantic grades directly. They still detect changes with fresh file hashes.
            n+=reject(evaluate,z if target is x else x,z if target is y else y)
    return n
def mistakes():
    # Version numbers do not authenticate instructions. Dropped, reset and conflicting
    # revisions violate the hypotheses of the compressed max construction.
    f=lambda pairs:max([0]+[encode(9,2,r,b) for r,b in pairs])
    seen=[(1,1)]; both=[(1,1),(2,0)]
    need(f(seen)==1 and f(both)==2,'lost cancellation witness')
    need(f([(1,1)])==f([(2,1)]),'cannot reconstruct exact revision')
    need(f([(1,1),(1,0)])%2==1,'inconsistent assignment')
    need(f([(3,1),(1,0)])%2==1,'reset witness')
    need(f([(1,1)])==f([(1,1),(1,1)]),'duplicate')
    # Two identical schedules with the same final status can require different effects.
    scenarios=[('A',False),('B',False),('A',True)]
    observations={f([(1,int(to in ('A','B')))]) for to,already_done in scenarios}
    required={None if already_done else to for to,already_done in scenarios}
    need(len(observations)==1 and len(required)==3,'recipient and effect history are outside the bit')
    n=0
    for j in (-1,0,True,2.0,4):n+=reject(encode,3,2,j,1)
    for s in (-1,False,2,1.0):n+=reject(encode,3,2,2,s)
    n+=reject(merge,3,2,-1,0);n+=reject(symbol,3,2,4);n+=reject(step,3,2,4,1,0)
    return n
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--new-run',type=Path,help='fresh local run folder, including native databases')
    parser.add_argument('--record',type=Path,help='write a new private report')
    args=parser.parse_args()
    saved=ROOT/'evidence'
    receipt=load(fetch(ROOT/'order.lock'))
    need(receipt['native_receipt']==sha(fetch(saved/'receipt.json')) and receipt['native_result']==sha(fetch(saved/'results.json')),'follow-up source')
    report=grade(saved)
    require_equal(report,load(fetch(saved/'results.json')),'measured report')
    results={'binary':challenge(),'multi':prove(),'receiver':sql_test(),'mutations':tamper(saved),'invalid':mistakes()}
    if args.record:
        with args.record.open('x') as f:json.dump(results,f,sort_keys=True,separators=(',',':'));f.write('\n')
    require_equal(results,load(fetch(saved/'supplement.json')),'supplement')
    if args.new_run:
        require_equal(grade(args.new_run),report,'logical replay')
        print('Read-only local database checks',sql_observations(args.new_run))
    print('Native workflows',2*len(report['jobs']),'finite cases',report['extended']['histories']*12,
          'ordered histories',results['binary']['total']['histories'],'SQL jobs',results['receiver']['jobs'])
    print('Semantic edits rejected',results['mutations'],'malformed inputs rejected',results['invalid'])
if __name__=='__main__':main()
