"""Create a portable timing demonstration exclusively from the checked aggregate tables."""
from pathlib import Path
import csv,json,hashlib,argparse
from verify import verify,HERE,METHODS,LEADS,ALPHAS,rows,require
def dataset(folder,methods):
    verify(folder,methods)
    def key(r):return '|'.join(r[k] for k in ('role','alpha','method','partition'))
    def rankkey(r):return '|'.join(r[k] for k in ('role','action','statistic'))
    pooled={r['timer']:[int(r[k]) for k in ('failures','successes','fp')]+[float(r[k]) for k in ('bACC','TWA')]
      for r in rows(folder,'by_panel.csv') if r['panel']=='pooled' and r['timer'] in ('320','420','470','500','520')}
    support={'|'.join(r[k] for k in ['partition','role','task']):[int(r['failures']),int(r['successes'])]+[int(r[f'successes_at_{520-t}']) for t in LEADS]
        for r in rows(folder,'deadline_counts.csv')}
    panels={}
    for r in rows(folder,'alarm_comparison.csv'):
        if r['method'] not in methods+('cal_timer','matched_role_timer'):continue
        c=[int(r[k]) for k in ('failures','successes','fp')]
        b=[float(r[k]) for k in ('bACC','TWA','wACC')]
        l=[[float(r['recall'+str(L)+k]) for k in ('','_clock','_mixture','_by_task','_by_task_mix')] for L in LEADS]
        panels[key(r)]=[c,b,l]
    rank={rankkey(r):{m:None if not r[m] else float(r[m]) for m in methods} for r in rows(folder,'landmark_means.csv')}
    votes={r:[] for r in ('seen','unseen')}
    for row in rows(folder,'pair_votes.csv'):
        if row['action']=='100' and row['statistic']=='peak':
            group=[int(row[k]) for k in ('partition','task','failures','successes')]
            votes[row['role']].append(group+[{k:int(row[k]) for k in methods}])
    require(len(votes['unseen'])==9 and len(votes['seen'])==21, 'paired tasks')
    d=json.loads((folder/'landmark.json').read_bytes())
    return dict(methods=methods,lead=LEADS,pooled=pooled,support=support,panels=panels,ranks=rank,votes=votes,estimates=d['estimates'])
def render(folder,methods,inline=False):
    data=dataset(folder,methods)
    template=(HERE/'dashboard.template').read_text()
    out=template.replace('@@DATA@@',json.dumps(data,sort_keys=True,separators=(',',':'),allow_nan=False).replace('</','<\\/'))
    out=out.replace('@@LINKS@@','' if inline else '<footer><a href="deadline.html">Add a last alarm</a><a href="balance.html">Explain the time score</a><a href="tradeoff.html">Trade off mistakes</a><a href="METHOD.md">Why the ceiling is exact</a><a href="README.md">Read the study</a><a href="results/alarm_counts.csv">Inspect the counts</a></footer>')
    return out
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--folder',type=Path,default=HERE/'results')
    ap.add_argument('--target',type=Path,default=HERE/'index.html')
    ap.add_argument('--core',action='store_true');ap.add_argument('--inline',action='store_true');ap.add_argument('--write',action='store_true')
    a=ap.parse_args()
    data=render(a.folder,METHODS[:4] if a.core else METHODS,a.inline)
    if a.write:
        with a.target.open('x') as f:f.write(data)
    require(a.target.read_text()==data,'dashboard out of date')
    print('Verified HTML',hashlib.sha256(data.encode()).hexdigest())
