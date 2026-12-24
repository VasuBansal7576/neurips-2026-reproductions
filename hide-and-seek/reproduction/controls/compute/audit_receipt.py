"""No network. Check the run account, pins, training pairings, and prepaid-credit math."""
import argparse,datetime,hashlib,json,math,re
from decimal import Decimal as D,ROUND_CEILING
from pathlib import Path
from statistics import median
HERE=Path(__file__).resolve().parent
CONTROL=HERE.parent
STUDY=CONTROL/'locked' if (CONTROL/'locked/hns').is_dir() else CONTROL.parent
def get(p):return json.loads(p.read_bytes())
def sha(data):return hashlib.sha256(data).hexdigest()
def valid(x):return type(x)==str and bool(re.fullmatch('[a-f0-9]{64}',x))
def need(x,msg):
    if not x:raise ValueError(msg)
def check(r,partial=False):
    j=get(CONTROL/'schedules/source-hashes.json')
    need(len(j)==24,'execution bundle size')
    for name,d in j.items():
        p=Path(name)
        need(not p.is_absolute() and '..' not in p.parts and p.parts[0] in ('transport','protocol','hns'),'bundle path')
        path=HERE/p.name if p.parts[0]=='transport' else STUDY/p
        need(sha(path.read_bytes())==d,'altered input '+name)
    code=sha((json.dumps(j,sort_keys=True,indent=2)+'\n').encode())
    need(r['platform']=='Modal' and r['study_cap']=='5.00' and r['plan_limit']=='4.18','planned amounts')
    forecast=get(CONTROL/'schedules/forecast.json');src=get(HERE/'inputs.json')
    env=r['environment']
    need(env['accelerator']=='NVIDIA L4' and env['device']=='cuda' and env['deterministic'] is True and
         not env['tf32'] and env['workspace']==':4096:8' and env['threads']==env['interop']==1,'runtime settings')
    for k,m in r['pilot'].items():
        need(m['train_n']==210 and m['pilot_train_n']==90 and m['pilot_eval_n']==120 and m['updates_per_epoch']==4 and
             len(m['epoch_seconds'])==5 and 0<m['peak_reserved_bytes']<.75*env['memory_bytes'] and
             median(m['epoch_seconds'][1:])==forecast['steady_epoch_seconds'][k],'pilot summary')
    need(set(r['pilot'])=={'hide_seek','safe_lstm','safe_mlp'},'pilot coverage')
    names=('pilot','core','features')
    stages=r['stages']
    need(1<=len(stages)<=3 and (partial or len(stages)==3),'stage count')
    edge=0;total=D(0);gross=D(0);updates=0;models={};ids=set()
    for obj,name in zip(stages,names):
        need(obj['stage']==name and valid(obj['response_sha256']) and valid(obj['app_sha256']) and obj['app_sha256'] not in ids,'nonunique stage')
        ids.add(obj['app_sha256'])
        schedule=get(CONTROL/f'schedules/{name}.json')
        sec=schedule['runtime']
        need(schedule['name']==name and schedule['source_sha256']==obj['source_hash']==code and sec==obj['runtime_timeout_s'],'schedule')
        need(obj['modal_sdk']=='1.7.0' and obj['exit_required_s']==120 and obj['budget_s']==sec+540+240+120,'guard intervals')
        need(edge<obj['begin']<=obj['worker_start']+2<obj['worker_end']<=obj['end']+2
          and obj['end']-obj['begin']<=obj['budget_s'] and obj['worker_end']-obj['worker_start']<=sec,'wall clocks')
        edge=obj['end']
        rate=obj['rates'];per_hour=D(str(rate['gpu_hour_cost_l4']))+2*D(str(rate['cpu_hour_cost']))+16*D(str(rate['mem_gib_hour_cost']))
        need(D(0)<per_hour<=D('.9626') and 0<=rate['egress_gib_cost']<=.04,'provider rates')
        provision=(D('.9626')*math.ceil(obj['budget_s']/60)/60).quantize(D('.01'),rounding=ROUND_CEILING)+D('.12')
        need(D(obj['prior'])==total and D(obj['provision'])==provision and D(obj['quoted_total_limit'])==total+provision,'guard math')
        total+=provision
        if name=='pilot':
            need(forecast['source']==obj['response_sha256'] and sec==720,'pilot attribution')
            stages_expected=[('dry','primary',0),('smoke','primary',0)]
        else:
            f=forecast['stages'][name]
            need(schedule==f['plan'] and math.ceil(f['conservative_compute_s']/300)*300==sec and
                 D(f['provision_usd'])==provision and 0<f['estimated_compute_s']<sec,'forecast')
            stages_expected=[('run',slot['arm'],slot['partition']) for slot in schedule['slots']]
        comp={};last=obj['worker_start']
        need(len(obj['commands'])==len(obj['log_sha256'])==len(stages_expected) and all(valid(v) for v in obj['log_sha256'].values()),'command evidence')
        for c,key in zip(obj['commands'],stages_expected,strict=True):
            need((c['action'],c['arm'],c['partition'])==key and c['exit']==0 and valid(c['log_sha256']) and
                 c['seconds']>0 and c['start']>=last-.03 and c['start']+c['seconds']<=obj['worker_end']+.03,'unexpected command')
            last=c['start']+c['seconds']
        keys={'pilot':{'base'},'core':{'hns','base'},'features':{'last','base'}}[name]
        need(set(obj['inputs'])==keys,'input checks')
        for file,stamp in obj['inputs'].items():
            entry=src['files'][file]
            need(stamp['sha256']==entry['sha256'] and stamp['path']==entry['path'] and stamp['repo']==src['repo'] and
                 stamp['bytes']==entry['size'] and stamp['revision']==src['revision'] and stamp['seconds']>0,'source identity')
            if file=='base':continue
            k=stamp['index_check']
            need(k['keys_verified']==500 and k['step_count']==199409 and k['shape']==[49953 if file=='hns' else 199409,4096]
              and valid(k['npy_sha256']) and k['crc32']==entry['internal']['arrays']['z.npy']['crc'],'source alignment')
            if file=='hns':
                v=k['raw_to_window'];need(v['full_windows']+v['tail_windows']==49953 and 0<=v['exact_full_vectors']<=v['full_windows']
                   and 0<=v['exact_tail_vectors']<=v['tail_windows'] and math.isfinite(v['max_abs_error']),'window check')
            else:need(0<=k['equal_to_primary_rows']<199409,'alternative input')
        expected=set()
        for slot in schedule['slots']:
            arm=slot['arm'];need(slot['partition']=='all','partial study')
            methods=(['hide_seek'] if arm in ('primary','uniform') else [])+(['safe_mlp','safe_lstm'] if arm!='uniform' else [])
            expected.update((arm,p,m) for p in range(3) for m in methods)
        for m in obj['models']:
            key=(m['arm'],m['partition'],m['model'])
            need(key in expected and key not in models and all(valid(m[z]) for z in ('draw_schedule','initial','weights','scores')),'model identity')
            need(m['epochs']==(300 if m['model']=='hide_seek' else 1000) and m['updates']==4*m['epochs'],'training schedule')
            updates+=m['updates'];models[key]=m;expected.remove(key)
        need(not expected,'incomplete coverage')
        if not partial:
            bill=obj['attribution'];cost=D(bill['gross'])
            need(0<cost<=provision and bill['lines']>0 and bill['state']=='stopped' and bill['tasks']==0,'usage')
            need(edge<=datetime.datetime.fromisoformat(bill['state_asof_utc']).timestamp()
                 <=datetime.datetime.fromisoformat(r['asof_utc']).timestamp(),'state observation time')
            gross+=cost
    if len(stages)>=2:
        for p in range(3):
            a,b=[models[k,p,'hide_seek'] for k in ('primary','uniform')]
            need(a['initial']==b['initial'] and a['draw_schedule']==b['draw_schedule'],'objective-control matching')
    need(updates==[0,31200,79200][len(stages)-1] and total<=D(r['study_cap']),'all fits and allocations')
    if not partial:
        need(r['status']=='hourly attribution after stop' and D(r['cash_billed_usd'])==0 and D(r['gross_credit_usd'])==gross and
             D(forecast['total_provision_including_pilot_usd'])==D(r['plan_limit'])==total and
             datetime.datetime.fromisoformat(r['asof_utc']).timestamp()//3600>edge//3600,'posted hourly reconciliation')
    return len(stages),len(models),updates,str(total),str(gross) if not partial else 'pending'
if __name__=='__main__':
    print('Verified stages, models, updates, provision USD, metered USD',check(get(HERE/'receipt.json')))
    print('The stage commitments support internal consistency. This is a local export, not a signed provider statement.')
