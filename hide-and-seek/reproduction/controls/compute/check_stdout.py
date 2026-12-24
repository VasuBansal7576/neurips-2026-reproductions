"""Check original, line-oriented worker command output against the measured receipts."""
import json
from pathlib import Path
from collections import Counter
from audit_receipt import HERE, get, sha, need

def validate(content, cmd, stage, env):
    need(sha(content)==cmd['log_sha256'] and content.endswith(b'\n'),'unaltered stream')
    rows=[json.loads(b) for b in content.splitlines()]
    count=Counter(x['event'] for x in rows)
    first,last=rows[0],rows[-1]
    need(first['event']=='start' and last['event']=='complete' and
         all(count[k]==1 for k in ['runtime','source_verified','start','complete','framework_imported']),'incomplete logging')
    wanted=cmd['action'],cmd['arm'],str(cmd['partition'])
    need((first['command'],first['arm'],first['partition'])==wanted and
         first['device']=='cuda' and not first['fixture'] and not first['unbilled']
         and first['bound']['prepaid_only'] and last['command']==cmd['action'],'invocation')
    times=[x['elapsed_seconds'] for x in rows]
    need(times==sorted(times) and len({x['run_id'] for x in rows})==1,'continuity')
    runtime,=(x for x in rows if x['event']=='runtime')
    need(all(runtime[k]==v for k,v in env.items()),'stack')
    src,=(x for x in rows if x['event']=='source_verified')
    need(src['keys']==500 and src['dim']==4096 and src['source_sha256']==stage['inputs']['base']['sha256'],'source')
    if cmd['arm']=='safe-last':
        need(src['alt_sha256']==stage['inputs']['last']['index_check']['npy_sha256'],'alternative channel')
    else:need(src['alt_sha256'] is None,'unexpected input')
    models={(m['partition'],m['model']):m for m in stage['models'] if m['arm']==cmd['arm']}
    need(count['fit_start']==count['fit_complete']==count['predict_complete']==len(models),'model count')
    if cmd['action']=='dry':need(count['dry_complete']==1,'dry run')
    if cmd['action']=='smoke':need(count['smoke_method']==3 and count['smoke_complete']==1 and count['smoke_epoch']==15,'pilot')
    for (p,m),meta in models.items():
        match=[v for v in rows if v.get('partition')==p and v.get('method')==m]
        start,=(v for v in match if v['event']=='fit_start')
        fit,=(v for v in match if v['event']=='fit_complete')
        pred,=(v for v in match if v['event']=='predict_complete')
        need(start['train_n']==210 and start['completed']==fit['resumed_from']==0 and start['epochs']==meta['epochs'] and
             start['fit_id']==fit['fit_id'] and fit['updates']==meta['updates'],'fit data')
        need(fit['model_sha256']==meta['weights'] and pred['rows']==290 and pred['scores_sha256']==meta['scores'],'output identity')
        ck=[v['epoch'] for v in rows if v['event']=='checkpoint' and v['fit_id']==start['fit_id']]
        ps=[v['epoch'] for v in match if v['event']=='progress']
        need(ps==sorted([1,2]+([51] if m=='hide_seek' else [])+list(range(25,meta['epochs']+1,25))),'progress history')
        need(ck==list(range(50,meta['epochs']+1,50)),'checkpoints')
        need(start['elapsed_seconds']<fit['elapsed_seconds']<pred['elapsed_seconds'],'order')
    return len(rows),len(models)

def audit(record,source=None):
    expected=set()
    events=models=0
    for stage in record['stages']:
        for cmd in stage['commands']:
            file='{action}-{arm}-{partition}.log'.format(**cmd)
            need(Path(file).name==file and file not in expected,'log file name')
            expected.add(file)
            base=HERE/'logs' if source is None else source/stage['stage']/'outputs'/'transport'
            n,k=validate((base/file).read_bytes(),cmd,stage,record['environment'])
            events+=n;models+=k
    if source is None:
        need({p.name for p in (HERE/'logs').iterdir()}==expected and models==24 and len(expected)==6,'all runs')
    print('Matched',len(expected),'original command streams,',events,'events and',models,'fits.')
if __name__=='__main__':audit(get(HERE/'receipt.json'))
