"""Confirm a successful measured TRAIN-only pilot before scheduling the two full passes."""
from pathlib import Path
from decimal import Decimal
from statistics import median
import json,math
from submit import sha,encode,require,provision,validate,sources,CAP,HOURLY
BASE=Path(__file__).resolve().parent.parent
def forecast():
    root=BASE/'jobs/pilot'
    private=json.loads((root/'private.json').read_text());folder=root/'outputs'
    receipt=(folder/'transport/run.json').read_bytes()
    require(private.get('completed') and sha(receipt)==private['response_sha256'],'pilot receipt')
    report=json.loads(receipt)
    require(report['completed'] and [(e['action'],e['exit']) for e in report['commands']]==[('dry',0),('smoke',0)],'pilot incomplete')
    for p,v in report['files'].items():
        raw=(folder/p).read_bytes()
        require(sha(raw)==v['sha256'] and len(raw)==v['bytes'],'changed '+p)
    perf=json.loads((folder/'_smoke/primary/p0/timing.json').read_text());env=perf['environment']
    require(not perf['synthetic'] and env['device']=='cuda' and env['deterministic'] and not env['tf32'] and
            perf['source_sha256']==report['inputs']['base']['sha256']==
            '2af7c762de10adcaed8684836e521f3ab4801a68e8afc77494c88e0545b0b6c1','input or hardware')
    files,code=sources(BASE/'locked')
    require(report['code']==code and report['schedule']['source_sha256']==sha(encode(code)),'review new code')
    v=perf['methods'];est={};upper={}
    for k,m in v.items():
        require(m['train_n']==210 and m['pilot_train_n']==90 and m['pilot_eval_n']==120 and
                m['updates_per_epoch']==4 and m['padded_length']==(130 if k=='hide_seek' else 520) and
                len(m['epoch_seconds'])==5 and m['peak_reserved_bytes']<.75*env['memory_bytes'],'pilot guard')
        est[k]=3*m['projected_seconds_per_partition']
        upper[k]=3*m['conservative_seconds_per_partition']
    data=report['inputs']['base']['seconds']
    require(0<data<220,'slow public input')
    main=('primary','uniform');variants=('shared4','safe-last')
    # HnS and its uniform control share the same sequence and context. For
    # the shared4 SAFEs budget half the raw time centrally, and full at max.
    base=sum(est.values());safes=base-est['hide_seek']
    u=sum(upper.values());su=u-upper['hide_seek']
    desired=[('core',main,base+est['hide_seek']+data*1.13+90,
              u+upper['hide_seek']+max(3*data*1.13,450)+360,True),
             ('features',variants,1.5*safes+data*1.5+100,
              2*su+max(3*data*1.5,600)+420,False)]
    results={};total=Decimal(str(private['provision']));expected=report['end']-report['start']
    for stage,arms,exp,maxsec,pool in desired:
        limit=math.ceil(maxsec/300)*300
        plan=dict(name=stage,slots=[dict(arm=a,partition='all') for a in arms],
                  runtime=limit,pool_audit=pool,source_sha256=sha(encode(code)))
        validate(plan)
        total+=provision(limit);expected+=exp
        results[stage]=dict(plan=plan,estimated_compute_s=exp,conservative_compute_s=maxsec,
                            provision_usd=str(provision(limit)))
    require(total<=CAP,'prepaid cap')
    return dict(stages=results,estimated_runtime_usd_at_limit_rate=expected*float(HOURLY)/3600,
         total_provision_including_pilot_usd=str(total),source=sha(receipt),steady_epoch_seconds={k:median(x['epoch_seconds'][1:]) for k,x in v.items()})
if __name__=='__main__':
    record=forecast()
    plans=BASE/'schedules'
    for name,info in record['stages'].items():
        target=plans/(name+'.json')
        blob=encode(info['plan'])
        if not target.exists():target.write_bytes(blob)
        require(target.read_bytes()==blob,'changed plan')
    lock=plans/'forecast.json'
    if not lock.exists():lock.write_bytes(encode(record))
    require(lock.read_bytes()==encode(record),'changed forecast')
    print(json.dumps(record,indent=2))
