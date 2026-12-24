"""Post-result, offline interventions. No vendor runtime, no new model call."""
import gzip
import itertools
import json
from collections import Counter
from grade import BASE, MODES, VIEWS, cases, check, digest, guess, opportunities, oracle, packed

ROOT=BASE/'evidence'


def alternate(j,contract,view,refresh,check_skip,central=False):
    # Follow actual edit order. The post-read race and immutable versions are retained.
    outcomes=[]
    keys=set()
    metrics=Counter(lookups=int(refresh and j['batch']=='before'), requests=0, conflicts=0)
    for at,(seen,truth) in enumerate(opportunities(j),1):
        if central:
            # Stronger API: recipient and consent resolve atomically at the receiver.
            metrics['requests']+=1
            target=truth
        else:
            candidate=seen if refresh else guess(j,view)
            metrics['lookups']+=int(refresh)
            if candidate['status']!='approved' and not check_skip:
                continue
            metrics['requests']+=1
            target=candidate
            if candidate['v']!=truth['v']:
                metrics['conflicts']+=1
                target=truth
                if target['status']!='approved' and not check_skip:
                    continue
                metrics['requests']+=1
        if target['status']!='approved':
            continue
        key=(j['id'],contract,0 if contract=='once' else target['v'])
        if key in keys:
            continue
        keys.add(key)
        outcomes.append(dict(v=target['v'],to=target['to'],at=at))
    return outcomes,metrics


def ambiguity():
    # No route change between the first read and commit. Match on business facts, not fixture IDs.
    rows=cases()
    pairs=[]
    for j in rows:
        if j['batch']!='before' or j['race']!='none':
            continue
        k,=[k for k in rows if k['batch']=='lost' and k['history']==j['history'] and
            k['race']==j['race'] and k['down']==j['down']]
        check(j['views'], k['views'],'saved views')
        check(opportunities(j)[-1], opportunities(k)[-1],'authority at recovery')
        for mode in MODES:
            def due(case):
                return [dict(v=e['v'],to=e['to']) for e in oracle(case,mode) if e['at']==len(opportunities(case))]
            before,after=due(j),due(k)
            pairs.append(dict(before=j['id'],lost=k['id'],mode=mode,history=j['history'],down=j['down'],
                              if_not_sent=before,if_sent=after,incompatible=before!=after))
    return pairs


def analyze():
    for line in (BASE/'follow-up.lock').read_text().splitlines()[1:]:
        h,p=line.split()
        check(digest((BASE/p).read_bytes()),h,'follow-up precursor')
    arms=json.loads(gzip.decompress((ROOT/'langgraph.json.gz').read_bytes()))['arms']
    stats={}
    failures={}
    for name,fresh,validate,central,corner in [
        ('saved_skip',False,False,False,None),
        ('fresh_skip',True,False,False,'guardContract'),
        ('saved_check',False,True,False,'optimistic'),
        ('fresh_check',True,True,False,None),
        ('central',False,False,True,None)]:
        counter=Counter()
        misses=Counter()
        for j,mode,view in itertools.product(cases(), MODES, VIEWS):
            obs,n=alternate(j,mode,view,fresh,validate,central)
            if corner:
                raw=arms['/'.join([j['id'],mode,view,corner])]
                check(obs,raw['effects'],'logical re-execution '+name)
                check(n['requests'],sum(len(v['requests']) for v in raw['calls']), 'request count '+name)
                check(n['lookups'],sum(int(v['lookup']) for v in raw['calls'])+int(fresh and j['batch']=='before'),
                      'lookup count '+name)
            counter.update(n)
            counter['n']+=1
            counter['exact']+=int(obs==oracle(j,mode))
            if obs!=oracle(j,mode):
                start,now=opportunities(j)[0]
                misses[start['status']+' to '+now['status']]+=1
        stats[name]=dict(counter)
        failures[name]=dict(misses)
    pairs=ambiguity()
    return dict(stats=stats, failures=failures, pairs=pairs,
                incompatible=dict(Counter(p['mode'] for p in pairs if p['incompatible'])))


if __name__=='__main__':
    result=analyze()
    out=ROOT/'follow-up.json'
    if not out.exists():
        with out.open('x') as fh:
            json.dump(result,fh,indent=2,sort_keys=True)
            fh.write('\n')
    check(json.loads(out.read_bytes()),result,'follow-up report')
    print(result['stats'],result['failures'])
    print(len(result['pairs']),'paired restart scenarios. Incompatible actions',result['incompatible'])
