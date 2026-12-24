"""Build the two clock comparisons using only aggregate counts. No model or network."""
from pathlib import Path
import sys,json,csv,statistics,math,argparse,itertools
BASE=Path(__file__).resolve().parent
ALPHAS=['0.15','0.20','0.25']
METRICS=['bACC','wACC','TWA','TPR','TNR']
ROLES=['seen','unseen']
MODES=['main','strict','band32','drop_first']
STORED=['all','delayed','filled','common','past']


def read(p):
    with p.open(newline='') as f:return list(csv.DictReader(f))


def ok(z):
    if not z:raise ValueError('inconsistent public aggregates')


def convert(rows):
    rows=sorted(rows,key=lambda r:(int(r['partition']),float(r['alpha'])))
    ok([(int(r['partition']),round(float(r['alpha'])*100)) for r in rows]==
       list(itertools.product(range(3),[15,20,25])))
    def panel(r):
        tp,fn,tn,fp=[int(r[k]) for k in ('TP','FN','TN','FP')]
        rates=dict(TPR=tp/(tp+fn),TNR=tn/(tn+fp))
        b,w,t=[float(r[k]) for k in METRICS[:3]]
        ok(min(tp,fn,tn,fp)>=0 and min(b,w,t)>=0 and max(b,w,t)<=1)
        ok(abs((rates['TPR']+rates['TNR'])/2-b)<1e-10)
        if 'TPR' in r:ok(all(abs(float(r[k])-v)<1e-10 for k,v in rates.items()))
        return [b,w,t,rates['TPR'],rates['TNR'],*[int(r.get(k,0)) for k in
                ('first_alarm','distinct_first','threshold_ties','lost','added','earlier','later')],tp+fn+tn+fp]
    return [panel(r) for r in rows]


def rows_mean(rows,index,j):
    return statistics.mean(r[index] for r in rows[3*j:3*j+3])


def payload(root,folder,synthetic=False):
    old=read(root/'results/panels.csv')
    clocks=read(BASE/'clock-cells.csv')
    fits=read(folder/'panels.csv')
    results=read(folder/'contrasts.csv')
    names=list(dict.fromkeys(x['fit'].rsplit('-p',1)[0] for x in fits))
    ordered=[a+'-'+b for a in ['cycle','replace'] for b in ['current','past']]
    ok(set(names) in (set(ordered),set(ordered[:2])))
    models=ordered[:len(names)]
    plot={}
    for role in ROLES:
        ref={(arm,name):convert([r for r in old if r['role']==role and r['arm']==arm and r['method']==name and r['replay']=='main'])
             for arm,name in [('primary','hide_seek'),('primary','safe_mlp'),('primary','safe_lstm'),('shared4','safe_mlp')]}
        references=dict(zip(['short','mlp','lstm','shared4_mlp'],ref.values()))
        saved={k:convert([r for r in clocks if r['condition']==k and r['role']==role]) for k in STORED}
        ok(all(all(abs(a-b)<1.e-10 for a,b in zip(u[:5],v[:5])) for u,v in zip(saved['all'],references['short'])))
        grid={}
        for mode in MODES:
            cells={k:convert([r for r in fits if r['role']==role and r['setting']==mode and r['fit'].startswith(k+'-p')]) for k in models}
            for k in models:
                q=cells[k]
                for i,m in enumerate(METRICS):
                    subset=[r for r in results if r['role']==role and r['metric']==m and r['setting']==mode]
                    for comp in ([] if synthetic else list(references))+[None]:
                        label=k+(' minus '+comp if comp else '')
                        row,=[r for r in subset if r['contrast']==label]
                        val=[rows_mean(q,i,j)-(rows_mean(references[comp],i,j) if comp else 0) for j in range(3)]
                        ok(max(abs(x-float(row['p'+str(j)])) for j,x in enumerate(val))<1.e-10)
                        ok(abs(statistics.mean(val)-float(row['mean']))<1.e-10)
            grid[mode]=cells
        plot[role]=dict(reference=references,stored=saved,refit=grid)
    return dict(names=models,series=plot,fixture=synthetic)


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--root',type=Path,default=BASE.parent)
    arg.add_argument('--evidence',type=Path,default=BASE/'refit/results')
    arg.add_argument('--synthetic',type=Path)
    arg.add_argument('--write',action='store_true')
    a=arg.parse_args()
    p=payload(a.root,a.evidence,a.synthetic is not None)
    body=json.dumps(p,sort_keys=True,separators=(',',':'),allow_nan=False)
    if '<' in body:raise ValueError('format')
    page=(BASE/'display.in').read_text().replace('@@SERIES@@',body)
    f=a.synthetic or BASE/'index.html'
    if a.write:f.write_text(page)
    if f.read_text()!=page:raise ValueError('viewer disagrees with source')
    print('Complete display. All observed panels, four band conventions and',len(p['names']),'training choices.')
