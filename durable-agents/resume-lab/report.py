"""Build fully self-contained HTML from the matching measured receipts."""
from pathlib import Path
import gzip
import json
import sys
from grade import BASE, MODES, POLICIES, VIEWS, packed, oracle, grade, verify, check, digest
from follow_up import analyze

ROOT=BASE/'evidence'


def report_data():
    summary=verify(ROOT)
    check(summary,json.loads((ROOT/'summary.json').read_bytes()),'report summary')
    follow=analyze()
    check(follow,json.loads((ROOT/'follow-up.json').read_bytes()),'follow-up')
    evidence=json.loads(gzip.decompress((ROOT/'mastra.json.gz').read_bytes()))
    rows=evidence['cases']
    pool=[]
    keys={}
    for j in rows:
        j['expected']={}
        j['arms']={}
        j['byteSize']={v:len(packed(j['views'][v])) for v in VIEWS}
        for mode in MODES:
            j['expected'][mode]=oracle(j,mode)
            j['arms'][mode]={}
            for view in VIEWS:
                refs=[]
                for p in POLICIES:
                    observed=evidence['arms']['/'.join([j['id'],mode,view,p])]
                    stats=grade(j,mode,observed)
                    combined=dict(obs=observed,stats={k:stats[k] for k in
                        ['exact','stale','duplicates','missing','reads','requests','correct']})
                    key=packed(combined)
                    if key not in keys:
                        keys[key]=len(pool)
                        pool.append(combined)
                    refs.append(keys[key])
                j['arms'][mode][view]=refs
    return dict(jobs=rows,pool=pool,policies=POLICIES,counts=summary['counts'],
                digest=digest(gzip.decompress((ROOT/'mastra.json.gz').read_bytes())),
                follow=follow['stats'])


def write(name,body):
    path=BASE/name
    if '--check' in sys.argv:
        check(body==path.read_text(),True,name+' stale')
    else:
        path.write_text(body)
    print(name,len(body.encode()),'bytes')


def render():
    data=report_data()
    sheet=(BASE/'report.css').read_text()
    for src,output in [('viewer.html.in','index.html'),('brief.html.in','comparison.html')]:
        content=(BASE/src).read_text()
        if src.startswith('brief'):
            data={'once':data['jobs'][91]['expected']['once'],'subscription':data['jobs'][91]['expected']['subscription'],
                  'pair':{p:{k:data['counts'][k+'/'+p]['exact'] for k in MODES} for p in ['guardJob','guardVersion']},
                  'effects':{k:[data['pool'][ref]['obs']['effects'] for ref in data['jobs'][91]['arms'][k]['register'][4:6]] for k in MODES}}
        serialized=packed(data).decode().replace('<','\\u003c')
        write(output,content.replace('/*style*/',sheet).replace('/*data*/',serialized))


if __name__=='__main__':
    render()
