"""Offline resource, execution, training and transfer checks. No provider client required."""
import argparse
from decimal import Decimal as D
import datetime as dt
import hashlib
import json
from pathlib import Path
import re
import sys
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE/'refit'))
from transport import bundle,PROVISION,HARD,STARTUP,sha,need
from audit import trials,RULES

SEAL='f630593bf1eec482e24829263a3d657092a839ad0eaa1cccaf5c53dd3488c903'

def load(path):
    return json.loads(path.read_bytes())

def source(root):
    z=HERE/'contract.json'
    need(sha(z.read_bytes())==SEAL,'pre-outcome source lock')
    k=load(z)
    _,payload,files=bundle(root)
    need(payload==k['payload'] and files==k['sources'],'serialized worker')
    for n,d in k['local'].items():
        if n=='private/submit.py':continue # private allocation client. Its preflight digest is preserved.
        need(sha((HERE/n).read_bytes())==d,'locked local file '+n)
    for name in ('CLOCK','REFIT'):
        digest,filename=(HERE/(name+'.sha256')).read_text().strip().split('  ')
        need(filename==name+'.md' and sha((HERE/filename).read_bytes())==digest,'design')
    return payload,files

def check_times(worker,r,history):
    """The worker log uses a transport clock around a separate training clock."""
    status=history['status']
    names=trials(RULES if status=='complete' else RULES[:1])
    need(set(names)==set(history['fits']),'fit coverage')
    log=iter(worker.decode('ascii').splitlines())
    def pull(label,n):
        row=next(log,'').split()
        need(len(row)==n and row[0]==label,'clock entry '+label)
        return row[1:]
    ingress=float(pull('source_ready',2)[0])
    val,dim=pull('input_verified',3)
    prev=float(val)
    need(0<ingress<r['elapsed'] and 0<prev<history['elapsed_s'] and dim=='4096','data clock')
    def gate():
        t,threshold,choice=pull('timing_gate',4)
        m=history['timing_gate']
        need(choice==str(m['allow']) and float(threshold)==round(m['required_s'],2)
             and prev<=float(t)<=history['elapsed_s']+.001,'timing gate')
        return float(t)
    for j,n in enumerate(names):
        if j==6:prev=gate()
        for epoch in [5,100,200,300]:
            t,k,u=pull('train_progress',4)
            need(float(t)>prev and k==n and int(u)==epoch,'order of updates')
            prev=float(t)
        t,k,d=pull('fit_finished',4)
        need(float(t)>prev and k==n and float(d)==round(history['fits'][n]['elapsed_s'],2),'fit timing')
        prev=float(t)
    if len(names)==6:prev=gate()
    mark,total=pull('transport',3)
    need(mark==status and next(log,None)==None and 0<=r['elapsed']-float(total)+.00051<3,'transport clock')
    need(prev<=history['elapsed_s']+.001 and 0<=float(total)-history['elapsed_s']-ingress+.002<3,'nested clocks')
    need(0<sum(q['elapsed_s'] for q in history['fits'].values())<history['elapsed_s']<r['elapsed'],'runtime')
    return len(names)

def dispatch(root,allocation,results):
    r=load(allocation/'receipt.json')
    info=load(results/'run.json')
    payload,members=source(root)
    need(r['payload']==payload and r['source']==members,'payload identity')
    need(r['provider']=='Modal' and r['device']=='L4' and r['sdk']=='1.7.0' and
         r['cpus']==2 and r['memory_gib']==16 and r['max_workers']==1 and r['retries']==0 and
         not r['app_overlap'] and r['prepaid'] and not r['hf'] and r['billed_before']==0,'placement')
    need(r['hard_s']==HARD and r['setup_s']==STARTUP and D(r['ceiling'])==D(PROVISION)
         and 0<r['creation_s']<150 and 0<r['elapsed']<HARD,'runtime guard')
    need(r['status']==info['status'] and info['status'] in ('complete','complete_cycle'),'completion')
    need(all(re.fullmatch('[a-f0-9]{64}',r[k]) for k in ('app_sha256','call_sha256')),'identifier digests')
    start,end=(dt.datetime.fromisoformat(r[k]) for k in ['begin','end'])
    need(start.tzinfo and end.tzinfo and (end-start).total_seconds()>=r['elapsed'],'wall clock')
    prices={k:D(x) for k,x in r['prices'].items()}
    bound={'gpu_hour_cost_l4':D('.74'),'cpu_hour_cost':D('.0473'),'mem_gib_hour_cost':D('.008'),
           'egress_gib_cost':D('.04')}
    need(set(prices)==set(bound) and all(0<prices[k]<=v for k,v in bound.items()),'rates')
    hourly=prices['gpu_hour_cost_l4']+2*prices['cpu_hour_cost']+16*prices['mem_gib_hour_cost']
    rounded=60*((STARTUP+HARD+30+59)//60)
    need(rounded==1980 and hourly*rounded/3600+D('.11')<=D(r['ceiling']),'provision')
    worker=(allocation/'worker.log').read_bytes()
    files={'run.json':sha((results/'run.json').read_bytes()),'worker.log':sha(worker)}
    for k,t in info['fits'].items():
        files[k+'/epochs.jsonl.gz']=t['epoch_log']
        files[k+'/scores.jsonl.gz']=t['predictions']
    need(files==r['returned'],'returned evidence commitments')
    fits=check_times(worker,r,info)
    print('Receipt, 26 source files,',len(files),'returned file commitments and',fits,'fit clocks verified.')
    return r

def account(r,m,prior):
    need(m['app_sha256']==r['app_sha256'] and m['status']=='stopped' and m['tasks']==m['tasks_at_receipt']==0
         and m['experiment']=='monitor' and m['items']>=1 and m['hf_jobs']==0,'stopped application')
    end=dt.datetime.fromisoformat(r['end']).replace(minute=0,second=0,microsecond=0)
    stamp=dt.datetime.fromisoformat(m['utc'])
    need(stamp>=end+dt.timedelta(hours=1),'incomplete meter hour')
    need(m['credits_applied'] and D(m['workspace_billed'])==0 and
         D(m['prior'])==D(r['prior_usd']) and D(m['maximum'])==D(PROVISION),'credits')
    gross=D(m['gross'])
    need(0<gross<=D(PROVISION) and gross==sum(D(x) for x in m['resources'].values()) and
         D(m['resources']['L4'])>0 and abs(D(m['resources'].get('Resource rounding','0')))<=D('.0000001'),'usage')
    need(prior['platform']=='Modal' and prior['billing']=='credits' and D(prior['cash_billed_usd'])==0,'prior study')
    previous=D(prior['gross_credit_usd'])
    print('Follow-up credits',gross,'earlier study',previous,'combined',previous+gross,'cash billed at check 0.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE.parent)
    p.add_argument('--dispatch',type=Path,default=HERE)
    p.add_argument('--results',type=Path,default=HERE/'refit/results')
    p.add_argument('--source-only',action='store_true')
    p.add_argument('--before-meter',action='store_true')
    a=p.parse_args()
    if a.source_only:
        print('Source files checked.',source(a.root)[0])
    else:
        r=dispatch(a.root,a.dispatch,a.results)
        if not a.before_meter:account(r,load(HERE/'meter.json'),load(a.root/'controls/compute/receipt.json'))
