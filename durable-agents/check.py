"""Recompute local results without importing or executing any dataset content."""
import json,collections,hashlib,math
from pathlib import Path
here=Path(__file__).resolve().parent
root=here
if not __debug__: raise RuntimeError('Run without -O to retain integrity checks.')
def load(p):
 with p.open() as f:
  for line in f:yield json.loads(line)
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
data=here/'who-text.jsonl'
inputs={
 'who-text.jsonl':('https://huggingface.co/datasets/Leoxx/whowhen_pro/resolve/0bd196c8a040841c4ae167ab33cc8151de246f1f/data/text.jsonl','51403bfd1b6570d0a9f8e62d25a50aa62504cb1264c33a3627ead893b7e2dd51'),
 'arc.jsonl':('https://raw.githubusercontent.com/DylanZSZ/Memory-Collapse-Eval/adf347f67a81a19fc71d2529d09108c71a1f9712/results/arc_stream-self-eval/per-task-results.jsonl','6f0b0c08ca734ccbbfc3ed882885227a6eb0d0076877408b13dd4cc2a085169d')}
for name,(url,sha) in inputs.items():
 path=here/name
 if not path.exists():
  import urllib.request,shutil
  tmp=path.with_suffix('.part')
  with urllib.request.urlopen(url,timeout=120) as resp,tmp.open('wb') as dest:shutil.copyfileobj(resp,dest)
  assert digest(tmp)==sha
  tmp.replace(path)
 assert digest(path)==sha

by=collections.defaultdict(list); all_ids=set()
for r in load(data):
 f=r['framework']
 if f not in ('alfagent','smolagents'):continue
 assert r['id'] not in all_ids
 all_ids.add(r['id'])
 events=[x for x in json.loads(r['trajectory']) if x.get('kind') not in (None,'user','final_answer')]
 if f=='alfagent':
  coords=[e['step_number'] for e in events]
 else:
  start=0 if events[0]['kind']=='planning' else 1
  coords=list(range(start,start+len(events)))
 target=json.loads(r['ground_truth'])['step']
 assert len(set(coords))==len(coords) and coords.count(target)==1
 by[f].append((len(coords),coords.index(target)))
def score(rows,k):
 def rank(n):
  count=min(n,k)
  return [set(range(n-count,n)),set(range(count//2))|set(range(n-(count-count//2),n)),{round(i*(n-1)/max(count-1,1)) for i in range(count)}]
 c=collections.Counter()
 for n,j in rows:
  policies=rank(n)
  assert all(len(p)==min(k,n) for p in policies)
  tail,ends,span=[j in p for p in policies]
  c.update(total=1,tail=tail,ends=ends,spaced=span,ends_wins=ends and not tail,ends_losses=tail and not ends,spaced_wins=span and not tail,spaced_losses=tail and not span,uniform_expected=min(k,n)/n)
 if rows:assert c['tail']+c['ends_wins']-c['ends_losses']==c['ends']
 return dict(c)
result={'file_sha256':digest(data),'who':{},'arc':{}}
for f,rows in by.items():
 result['who'][f]={k:{'all':score(rows,k),'long':score([(n,j) for n,j in rows if n>k],k)} for k in [2,4,8,16]}
 print(f,result['who'][f][4])
for stage in ('1-stage','2-stage'):
 trials=collections.defaultdict(dict)
 for r in load(root/'arc.jsonl'):
  if r['pool']=='33task' and r['caliber']==stage and r['epoch'] in (1,10):
   key=r['task_id'],r['epoch']
   assert r['sample'] not in trials[key]
   trials[key][r['sample']]=int(r['success'])
 ids=sorted(set(t for t,e in trials)); assert len(ids)==33 and all(len(v)==10 for v in trials.values())
 pairs=[(sum(trials[t,1].values()),sum(trials[t,10].values())) for t in ids]
 a=collections.Counter()
 for x,y in pairs:
  a.update(old=x,new=y,declined=y<x,improved=y>x,equal=x==y,retained=x>0 and y>0,lost=x>0 and y==0,regained=x==0 and y>0,neither=x==y==0)
 result['arc'][stage]=dict(a)
 print(stage,dict(a))
result['arc_sha256']=digest(root/'arc.jsonl')
(here/'results.json').write_text(json.dumps(result,indent=2)+'\n')
