"""Use the paired grader on real checkpoint receipts from the separate restart benchmark.
Identical memory views and engines are crossed conditions, never independent trials.
"""
from itertools import product
from pathlib import Path
import csv,gzip,io,sys,json,hashlib
from pairs import HERE,actual

LAB=HERE.parent/'resume-lab'
sys.path.insert(0,str(LAB))
import grade


def records(engine):
    data=json.loads(gzip.decompress((LAB/'evidence'/(engine+'.json.gz')).read_bytes()))
    grade.check(data['cases'],grade.cases(),engine+' fixture identity')
    if len(data['arms'])!=6912:raise ValueError('wrong arm count')
    def read(job,mode,view,policy):
        key='/'.join((job['id'],mode,view,policy))
        record=data['arms'][key]
        grade.check(record,grade.reproduce(job,mode,view,policy),'action and effect replay '+key)
        return record,grade.grade(job,mode,record)['exact']
    rows=[]
    for job,mode,view in product(data['cases'],grade.MODES,grade.VIEWS):
        # Only the contract is available to the selector. It is set before the run.
        choice='a' if mode=='once' else 'b'
        receipt_a,a=read(job,mode,view,'guardJob')
        receipt_b,b=read(job,mode,view,'guardVersion')
        picked,score=read(job,mode,view,'guardContract')
        grade.check(picked,receipt_a if choice=='a' else receipt_b,'measured agreement branch')
        grade.check(score,a if choice=='a' else b,'selected score')
        rows.append(('/'.join((job['id'],mode,view)),a,b,choice))
    return rows


def run():
    result={}
    for engine in ('mastra','langgraph'):
        rows=records(engine)
        first=[r for r in rows if r[0].endswith('/register')]
        for k in ('journal','window','register'):
            fold=[(r[0].rsplit('/',1)[0],*r[1:]) for r in rows if r[0].endswith('/'+k)]
            grade.check(fold,[(r[0].rsplit('/',1)[0],*r[1:]) for r in first],engine+' view equivalence')
        def panel(dataset,invert=False):
            f=io.StringIO()
            writer=csv.writer(f)
            writer.writerow(('case','a','b','pick'))
            for key,a,b,p in dataset:
                writer.writerow((key,a,b,('b' if p=='a' else 'a') if invert else p))
            d=actual(io.StringIO(f.getvalue()))
            # This designed finite factorial is descriptive. Its rows are dependent.
            d.pop('exact_sign_a_vs_b')
            return d
        result[engine]=dict(all_views=panel(rows),one_view=panel(first),
                            one_view_swapped_contract=panel(first,True),
                            one_off=panel([r for r in first if '/once/' in r[0]]),
                            revisions=panel([r for r in first if '/subscription/' in r[0]]),
                            evidence_sha256=hashlib.sha256((LAB/'evidence'/(engine+'.json.gz')).read_bytes()).hexdigest())
    for k,v in result['mastra'].items():
        if k!='evidence_sha256':grade.check(v,result['langgraph'][k],'engine comparison '+k)
    return result

if __name__=='__main__':
    result=run()
    out=json.dumps(result,sort_keys=True,indent=2)+'\n'
    if sys.argv[1:]==['--emit']:print(out,end='')
    elif sys.argv[1:]:raise SystemExit('Run unflagged to verify or use --emit')
    else:
        grade.check(out,(HERE/'application.json').read_text(),'published output')
        print('Both engines match. One-view panel per engine',result['mastra']['one_view'])
        print('Contract-swapped control',result['mastra']['one_view_swapped_contract'])
