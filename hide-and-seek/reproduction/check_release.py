"""Recompute the OpenVLA comparison from per-panel counts. Python 3.11+ standard library."""
from collections import defaultdict
import csv
from fractions import Fraction as Q
from hashlib import sha256
from itertools import product
import json
from math import isclose
from pathlib import Path
import re
from statistics import mean, stdev
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
METHODS = ('hide_seek', 'safe_mlp', 'safe_lstm')
ROLES = ('seen', 'unseen')
METRICS = ('bACC', 'wACC', 'TWA')
ALPHAS = ('0.15', '0.20', '0.25')
DATA = 'df55366758d2f59c1233043d08da1daffeedca313258acb19b0d760fda85c298'
LOCK = '575abe820ec40d57254d7b4bb0d464766400279a2fb7806ebd8c30a40b97ff1c'
CONTROL = 'cc882e400438447d484296c5cd1b93b1aa3fd1df122222dd5507575954dec72f'


def need(test, label):
    if not test:
        raise ValueError(label)


def near(a, b):
    return isclose(float(a), float(b), abs_tol=2e-12, rel_tol=0)


def read(p):
    return json.loads(p.read_bytes())


def rows(p):
    with p.open(newline='', encoding='utf-8') as f:
        yield from csv.DictReader(f)


def check_lock(root):
    lock=(root/'requirements.lock').read_text(encoding='utf-8')
    core='\n'.join(line for line in lock.splitlines() if not line.startswith('#'))+'\n'
    pins=(root/'controls/compute/gpu.lock').read_text().splitlines()
    specs=core.replace('\\\n','').splitlines()
    need(sha256(core.encode()).hexdigest()==LOCK,'dependency hash list changed')
    need(len(specs)==len(pins)==28,'dependency count')
    for line,pin in zip(specs,pins):
        parts=line.split()
        need(parts[0]==pin and len(parts)>1 and all(
            re.fullmatch(r'--hash=sha256:[0-9a-f]{64}',p) for p in parts[1:]),'exact dependency')
    manifest=root/'controls/SHA256SUMS'
    need(sha256(manifest.read_bytes()).hexdigest()==CONTROL,'control manifest')
    for item in manifest.read_text().splitlines():
        h,rel=item.split('  ',1)
        child=manifest.parent/rel
        need(child.is_file() and not child.is_symlink() and sha256(child.read_bytes()).hexdigest()==h,
             'changed control file '+rel)


def check_fits(study, receipt):
    fitted={(f['arm'],f['method'],f['partition']):f for f in study['fits']}
    need(len(fitted)==len(study['fits'])==24,'fit count')
    for stage in receipt['stages']:
        for model in stage['models']:
            f=fitted.pop((model['arm'],model['model'],model['partition']))
            need((f['initial_sha256'],f['model_sha256'],f['private_file_commitments']['scores.jsonl.gz'],
                  f['epochs'],f['steps'])==(model['initial'],model['weights'],model['scores'],
                                            model['epochs'],model['updates']),'trained model identity')
    need(not fitted,'missing training record')


def counts(root):
    """Rebuild all three scores from confusion counts and the total time remaining."""
    cells={}
    for r in rows(root/'results/panels.csv'):
        if r['replay']!='main':
            continue
        label=r['method']
        if r['arm'] in ('shared4','safe-last') and label!='hide_seek':
            label=r['arm']+'/'+label
        key=(label,r['role'],int(r['partition']),r['alpha'])
        data=tuple(int(r[k]) for k in ('TP','FN','TN','FP'))
        reported=tuple(float(r[k]) for k in METRICS)
        if key in cells:
            need(cells[key]==(data,reported) and label=='hide_seek','shared arm mismatch')
        cells[key]=(data,reported)
    need(len(cells)==144,'unique detector panels')
    primary={}
    remaining=set(cells)
    for r in rows(root/'controls/results/deadline_edits.csv'):
        if r['trigger']!='520':
            continue
        key=r['method'],r['role'],int(r['partition']),r['alpha']
        remaining.remove(key)
        (tp,fn,tn,fp),values=cells[key]
        pos,neg=tp+fn,tn+fp
        need((tp,fp,pos,neg)==tuple(int(r[k]) for k in
             ('old_caught_0','old_fp','failures','successes')),'same predictions')
        # This expression uses the observed 520-step horizon for every failed
        # episode of this panel. It would be invalid for unequal failure lengths.
        score=((Q(tp,pos)+Q(tn,neg))/2,Q(tp+tn,pos+neg),
               (Q(int(r['old_lead_sum']),520*pos)+Q(tn,neg))/2)
        need(all(near(a,b) for a,b in zip(score,values)),'alarm score')
        need(all(r['old_'+k]==r[k] for k in
                 ('caught_1','caught_20','caught_50','caught_100','caught_200','lead_sum','fp'))
             and near(r['TWA'],score[2]) and int(r['caught_0'])==pos,
             'only zero-lead alarms can be added')
        if key[0] in METHODS:
            primary[key]=score
    need(not remaining and set(primary)==set(product(METHODS,ROLES,range(3),ALPHAS)),'panel coverage')
    return primary


def comparison(root=ROOT):
    study=read(root/'results.json')
    need(sha256((root/'results.json').read_bytes()).hexdigest()==DATA,'original study digest')
    need(study['synthetic'] is False and study['verdict']=='inconclusive','study scope')
    receipt=read(root/'controls/compute/receipt.json')
    check_fits(study,receipt)
    panels=counts(root)
    paper=read(root/'hns/table1.json')
    original=study['arms']['primary']['main']
    supplied={(x['method'],x['role'],x['metric']):x for x in original['estimates']}
    out=[]
    for method,role,metric in product(METHODS,ROLES,METRICS):
        k=METRICS.index(metric)
        per=[mean(panels[method,role,p,a][k] for a in ALPHAS) for p in range(3)]
        archived=supplied.pop((method,role,metric))
        reference=paper[role][method][metric]
        need(archived['paper']==reference and
             near(mean(per),archived['mean']) and near(stdev(per),archived['sd_sample']) and
             all(near(x,y) for x,y in zip(per,archived['per_partition'],strict=True)),'cell mismatch')
        out.append(dict(role=role,method=method,metric=metric,reported=reference['mean'],
                        reported_sd=reference['sd'],measured=archived['mean'],
                        measured_sd=archived['sd_sample'],measured_partitions=archived['per_partition'],
                        difference=archived['difference_from_paper']))
        need(near(out[-1]['difference'],mean(per)-Q(str(reference['mean']))),'paper gap')
    need(not supplied,'extra results')
    wins=0
    for d in original['paired']:
        role,method,metric=d['role'],d['right'],d['metric']
        i=METRICS.index(metric)
        diff=[mean(panels['hide_seek',role,p,a][i]-panels[method,role,p,a][i] for a in ALPHAS)
              for p in range(3)]
        need(d['left']=='hide_seek' and near(mean(diff),d['mean']) and near(stdev(diff),d['sd_sample']),
             'paired gap')
        wins+=mean(diff)>0
    need(wins==3 and len(original['paired'])==12,'comparison tally')
    command,=[c for stage in receipt['stages'] if stage['stage']=='core'
              for c in stage['commands'] if c['arm']=='primary' and c['action']=='run']
    return dict(claim_id='2605.30834/table-1-openvla',paper=study['paper'],claim=study['claim'],
                verdict=study['verdict'],scope='Independent s7 panel. Historical data and splits unverified.',
                entrypoint='python -B -S check_release.py',
                training='python -u reproduce.py --data "$S7" --out "$OUT" --device cuda --arm primary '
                         '--wall-seconds "$WALL" --budget "$LIMITS"',
                protocol='protocol/OPERATIONS.md',hardware='One NVIDIA L4, Linux x86_64, Python 3.12.16, CUDA 12.8',
                runtime_min=round(command['seconds']/60,6),
                runtime_scope='Recorded primary fit and predict command only. Pilot, input, controls and offline checks excluded.',
                units='Fraction, higher is better. Difference equals measured minus reported.',
                tolerance=None,comparison='Direction of matched differences. No numeric equivalence margin.',
                aggregation=study['aggregate'],uncertainty=study['uncertainty'],
                source_sha256=DATA,primary_hns_mean_wins=wins,primary_contrasts=len(original['paired']),results=out)


def main():
    if not __debug__:
        raise RuntimeError('Disable optimization for verification.')
    check_lock(ROOT)
    expected=comparison()
    need(expected==read(ROOT/'paper_results.json'),'primary comparison table')
    timing=ROOT/'reported'
    manifest=timing/'MANIFEST.sha256'
    need(sha256(manifest.read_bytes()).hexdigest()=='0bd6c1be48556b1d8f8cbf971b961d117b4ec98b529588da62a809234cae926f','changed timing manifest')
    files={v.name:sha256(v.read_bytes()).hexdigest() for v in timing.iterdir()
           if v.is_file() and v!=manifest and not v.is_symlink()}
    need({n:h for h,n in (v.split('  ',1) for v in manifest.read_text().splitlines())}==files,
         'reported-score inventory mismatch')
    subprocess.run([sys.executable,'-B','-E','-S','reported/verify.py','--quick','--with-counts'],cwd=ROOT,check=True)
    print('Matched 18 paper comparisons, 12 paired gaps, 24 fits and 144 alarm timing controls.',flush=True)
    for f in ('verify.py','controls/proof_locks.py','controls/compute/audit_receipt.py',
              'controls/compute/check_stdout.py','controls/verify.py','controls/deadline.py','controls/check_summaries.py'):
        subprocess.run([sys.executable,'-B','-E','-S',f],cwd=ROOT,check=True)
    subprocess.run([sys.executable,'-B','-E','-S','monitor/verify.py','--pin','e7e9ea5136bc0fabb70e5e2c050b8b93329d8e29b8fd9e2d3e37d39cd904d378'],cwd=ROOT,check=True)
    print('Offline checks passed. Full training needs private input, a time and cost guard, and suitable hardware.')


if __name__=='__main__':
    main()
