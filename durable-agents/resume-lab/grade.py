"""Standard library. Reconstruct the fixture, receiver protocol and business oracle from scratch."""
import argparse
import gzip
import hashlib
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

BASE = Path(__file__).resolve().parent
FLOWS = ('inline', 'reopen', 'before', 'lost')
PREFIXES = ('unchanged', 'moved', 'cancelled', 'pending', 'return', 'visible')
UPDATES = ('none', 'move', 'cancel')
MODES = ('once', 'subscription')
VIEWS = ('journal', 'window', 'register')
POLICIES = ('saved', 'key', 'fence', 'reread', 'guardJob', 'guardVersion', 'guardContract', 'optimistic')
READERS = {'reread', 'guardJob', 'guardVersion', 'guardContract'}


def packed(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def check(actual, expected, label):
    if packed(actual) != packed(expected):
        raise ValueError(f'{label}: {str(actual)[:145]} differs from {str(expected)[:145]}')


def instruction(v=1, recipient='A', status='approved'):
    return dict(v=v, to=recipient, status=status)


def edited(i, event):
    if event == 'none':
        return i
    if event == 'cancel':
        return instruction(i['v']+1, i['to'], 'revoked')
    return instruction(i['v']+1, {'A': 'B', 'B': 'A'}[i['to']])


def fixtures():
    # Enumerate timelines without any workflow state or action data.
    padding = [dict(note=x) for x in ['draft ready', 'layout checked', 'timer armed', 'queue healthy']]
    prior = {
        'unchanged': [], 'cancelled': [instruction(2, 'A', 'revoked')],
        'pending': [instruction(2, 'B', 'pending')], 'moved': [instruction(2, 'B')],
        'return': [instruction(2, 'B'), instruction(3)], 'visible': [instruction(2, 'B')]
    }
    for flow, prefix, race in itertools.product(FLOWS, PREFIXES, UPDATES):
        for down in UPDATES if flow in ['before', 'lost'] else ('none',):
            log = [instruction()]
            log.extend(padding+prior[prefix] if prefix == 'visible' else prior[prefix]+padding)
            latest = (prior[prefix] or [instruction()])[-1]
            views = dict(journal=log, window=[instruction(), *log[-2:]], register=latest)
            order = (['down', 'race'] if flow == 'before' else ['race', 'down'] if flow == 'lost' else ['race'])
            external = [dict(why='initial', value=latest)]
            for name in order:
                current = edited(external[-1]['value'], {'down': down, 'race': race}[name])
                external.append(dict(why=name, value=current))
            yield dict(history=prefix, batch=flow, race=race, down=down, log=log, views=views, external=external)


def cases():
    return [dict(id=f'j{k:03}', **x) for k,x in enumerate(fixtures())]


def opportunities(j):
    states = [x['value'] for x in j['external']]
    if j['batch'] == 'before':
        return [(states[1], states[2])]
    if j['batch'] == 'lost':
        return [(states[0], states[1]), (states[2], states[2])]
    return [(states[0], states[1])]


def oracle(j, mode):
    # First opportunity, or first opportunity per revision. Never condition on observed delivery.
    effects = []
    for at, (_, now) in enumerate(opportunities(j), 1):
        if now['status'] != 'approved':
            continue
        if mode == 'once' and effects:
            continue
        if all(e['v'] != now['v'] for e in effects):
            effects.append(dict(at=at, v=now['v'], to=now['to']))
    return effects


def guess(j, view):
    data = j['views'][view]
    if view == 'register':
        return data
    return max((i for i in data if 'v' in i), key=lambda i:i['v'])


def intent(j, mode, view, action, at_read):
    v = guess(j, view)
    lookup = action in READERS
    return dict(id=j['id'], policy=action, contract=mode, view=view, guessed=v, lookup=lookup,
                atRead=at_read, candidate=(at_read if lookup else v))


def reproduce(j, mode, view, action):
    committed = []
    calls = []
    keys = set()
    conditional = action in {'fence', 'guardJob', 'guardVersion', 'guardContract', 'optimistic'}
    versioned = action == 'guardVersion' or (action in {'guardContract', 'optimistic'} and mode == 'subscription')
    for at, (start, current) in enumerate(opportunities(j), 1):
        proposed = intent(j, mode, view, action, start)
        first = proposed['candidate']
        requests = []
        candidates = [first]
        if conditional and action != 'fence' and first != current:
            candidates.append(current)
        for request in candidates:
            if request['status'] != 'approved' and action != 'optimistic':
                break
            token = None if action == 'saved' else ('v'+str(request['v']) if versioned else 'job')
            if conditional and request != current:
                code = 'conflict'
            elif request['status'] != 'approved':
                code = 'skip'
            elif token is not None and token in keys:
                code = 'duplicate'
            else:
                code = 'commit'
                keys.add(token)
                committed.append(dict(at=at, to=request['to'], v=request['v']))
            requests.append(dict(**request, key=token, result=code))
        calls.append(dict(at=at, atRead=start, atCommit=current, requests=requests, lookup=proposed['lookup'],
                          guess=proposed['guessed'], proposal=first))
    return dict(calls=calls, effects=committed)


def grade(j, mode, observed):
    required = oracle(j, mode)
    effects = observed['effects']
    windows = opportunities(j)
    duplicate = len(effects)-len(set(0 if mode=='once' else e['v'] for e in effects))
    stale = 0
    bad_address = 0
    for e in effects:
        truth = windows[e['at']-1][1]
        stale += int((e['v'],e['to'],'approved') != (truth['v'], truth['to'], truth['status']))
        bad_address += int(e['to'] != truth['to'])
    correct = sum(e in required for e in effects)
    missing = len(required)-correct
    events = [a['result'] for c in observed['calls'] for a in c['requests']]
    received = sum(c['lookup'] for c in observed['calls'])
    aborted = int(j['batch']=='before' and observed['calls'][0]['lookup'])
    return dict(n=1, exact=int(required==effects), due=len(required), delivered=len(effects), correct=correct,
                stale=stale, wrong_route=bad_address, duplicates=duplicate, missing=missing,
                any_stale=int(stale>0), any_repeat=int(duplicate>0), any_missing=int(missing>0),
                blocked=events.count('duplicate'), conflicts=events.count('conflict'),
                requests=len(events), reads=received+aborted, aborted_reads=aborted)


def derive(data):
    jobs=cases()
    check(data['cases'], jobs, 'fixture histories and edit order')
    check(set(data.keys())=={'cases','arms'}, True, 'evidence fields')
    check(len(data['arms']), 6912, 'evaluation count')
    summary=defaultdict(Counter)
    detail={}
    for j in jobs:
        for mode, view, policy in itertools.product(MODES, VIEWS, POLICIES):
            ref='/'.join([j['id'], mode, view, policy])
            observed=data['arms'][ref]
            check(observed,reproduce(j,mode,view,policy),ref)
            stats=grade(j,mode,observed)
            for group in [policy, mode+'/'+policy, view+'/'+policy, mode+'/'+view+'/'+policy,
                          j['batch']+'/'+policy]:
                summary[group].update(stats)
            detail[ref]=stats
    sizes={}
    for view in VIEWS:
        b=[len(packed(j['views'][view])) for j in jobs]
        sizes[view]=dict(median=median(b),minimum=min(b),maximum=max(b),total=sum(b))
    def paired(one,two,axis):
        a=[MODES, VIEWS, POLICIES]
        a[axis]=[None]
        pairs=Counter({'both':0,'first':0,'second':0,'neither':0})
        for j, *parts in itertools.product(jobs,*a):
            def match(which):
                parts[axis]=which
                return detail['/'.join([j['id']]+parts)]['exact']
            pairs[['neither','second','first','both'][2*match(one)+match(two)]]+=1
        return dict(first=one, second=two, counts=dict(pairs))
    pairs=[paired(x,y,2) for x,y in [
        ('saved','key'),('key','fence'),('reread','guardJob'),
        ('guardJob','guardVersion'),('guardContract','optimistic')]]
    pairs.extend([paired('journal','window',1),paired('journal','register',1)])
    return dict(counts=dict(summary),bytes=sizes,pairs=pairs)


def check_receipt(r, engine, data):
    history=cases()
    manifest=r['expected']
    rec=r['receipts'][engine]
    check(rec['digest'],digest(packed(data)),engine+' receiver contents')
    groups={s:[x for x in history if x['batch']==s] for s in FLOWS}
    plan={}
    for batch, rows in groups.items():
        payload=dict(batch=batch,jobs=[dict(id=x['id'], views=x['views']) for x in rows])
        check(manifest[batch],digest(packed(payload)),batch+' snapshot')
        for phase in ['try','recover']:
            decisions=[]
            for j in rows:
                at_read=j['external'][0 if phase=='try' else -1 if batch=='lost' else 1]['value']
                for mode,view,p in itertools.product(MODES,VIEWS,POLICIES):
                    decisions.append(intent(j,mode,view,p,at_read))
            plan[(batch,phase)]=digest(packed(decisions))
    stages=[]
    marks=[]
    for b in FLOWS:
        marks.append(dict(name='paused',batch=b,digest=manifest[b]))
    sequence=[('boot','inline',0),('resume','reopen',0),('resume','before',85),('resume','lost',86),('recover','before',0)]
    for action,b,code in sequence:
        recover=action=='recover'
        inventories={}
        for batch in ['before','lost'] if recover else [b]:
            phase='recover' if recover else 'try'
            if engine=='mastra':
                method,status=('restart','running') if recover else ('resume','suspended')
            else:
                method,status=('invoke(null)','dispatch') if recover else ('Command(resume)','gate')
            def stamp(name,**values):
                marks.append(dict(name=name,batch=batch,**values))
            n=len(groups[batch])*48
            stamp('open',method=method,status=status)
            stamp('entered',phase=phase,digest=manifest[batch])
            stamp('planned',phase=phase,count=n,digest=plan[(batch,phase)])
            at=2 if recover and batch=='lost' else 1
            if code!=85:
                stamp('committed',at=at,digest=manifest[batch],rows=n)
            if code:
                stamp('exitBeforeCommit' if code==85 else 'exitAfterCommit')
                stamp('whileDown')
            else:
                stamp('returned',at=at)
                stamp('complete',digest=manifest[batch],rows=n)
            ids={j['id'] for j in groups[batch]}
            event_counts=Counter(e['at'] for k,obs in data['arms'].items() if k.split('/')[0] in ids for e in obs['effects'])
            inventories[batch]=[dict(at=i,digest=manifest[batch],arms=n,effects=event_counts[i])
                                for i in range(1,at+1) if code!=85]
        stages.append(dict(action=action,batch=b,exit=code,inventory=inventories))
    check(rec['stages'],stages,engine+' actual receiver across process exits')
    check(rec['log'],marks,engine+' native markers and payloads')


def verify(root:Path,sources=True):
    receipt=json.loads((root/'receipt.json').read_text())
    if sources:
        wanted=['PLAN.md','protocol.ts','worker.ts','receiver.ts','run.ts','package-lock.json']
        check(receipt['inputs'],{p:digest((BASE/p).read_bytes()) for p in wanted},'run source files')
        for line in (BASE/'PLAN.lock').read_text().splitlines()[1:]:
            h,p=line.split()
            check(h,receipt['inputs'][p],'plan lock '+p)
    check(sorted(receipt['receipts']),['langgraph','mastra'],'engines')
    reference=None
    result=None
    for engine in ['mastra','langgraph']:
        stream=(root/(engine+'.json.gz')).read_bytes()
        check(digest(stream),receipt['receipts'][engine]['compressedSha256'],'compressed bytes')
        raw=gzip.decompress(stream)
        if reference is not None:
            check(raw==reference,True,'cross-engine identity')
        data=json.loads(raw)
        check_receipt(receipt,engine,data)
        if reference is None:
            result=derive(data)
            reference=raw
        if (root/engine/'native.db').is_file():
            check(digest((root/engine/'native.db').read_bytes()),receipt['receipts'][engine]['nativeSHA256'],'native store')
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('path',nargs='?',type=Path,default=BASE/'evidence')
    p.add_argument('--write',action='store_true',help='Create a fresh summary only')
    args=p.parse_args()
    result=verify(args.path)
    if args.write:
        with (args.path/'summary.json').open('x') as out:
            json.dump(result,out,sort_keys=True,indent=2)
            out.write('\n')
    if (args.path/'summary.json').exists():
        check(json.loads((args.path/'summary.json').read_text()),result,'summary')
    print('Two matching engines. 144 histories per engine. 6,912 evaluations per engine.')
    print('policy            exact / 864    stale  repeated  missing  requests  reads')
    for x in POLICIES:
        r=result['counts'][x]
        print(f"{x:16} {r['exact']:5}       {r['stale']:5}   {r['duplicates']:5}    {r['missing']:5}    {r['requests']:5}  {r['reads']:5}")
    print('Payload bytes',result['bytes'])
    print('All receipt, trace and grading checks passed.')
