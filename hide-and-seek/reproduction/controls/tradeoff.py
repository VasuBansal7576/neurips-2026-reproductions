"""Reconstruct an interactive view from the aggregate detector panel."""
import argparse,json
from statistics import mean
from verify import HERE, METHODS, ROLES, ALPHAS, unique, rows, near, require
from pathlib import Path
def render(folder,methods):
    panels=unique(rows(folder,'alarm_comparison.csv'),('role','method','partition','alpha'))
    def score(xs):
        a,b,c,d=[mean(float(r[k]) for r in xs) for k in ('recall0','specificity','recall100','bACC')]
        near((a+b)/2,d,'accuracy')
        require(0<=c<=a<=1 and 0<=b<=1,'score bounds')
        return [a,b,c,d]
    data={}
    for role in ROLES:
        data[role]={}
        for model in methods:
            group=[[panels[role,model,str(i),a] for a in ALPHAS] for i in range(3)]
            data[role][model]=[score(sum(group,[]))]+[score(x) for x in group]
    return (HERE/'tradeoff.template').read_text().replace('@@DATA@@',json.dumps(data,separators=(',',':'),allow_nan=False))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--folder',type=Path,default=HERE/'results')
    p.add_argument('--target',type=Path,default=HERE/'tradeoff.html')
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    result=render(a.folder,METHODS)
    if a.write:
        with a.target.open('x') as file:file.write(result)
    require(a.target.read_text()==result,'outdated trade-off graphic')
    print('Verified the action trade-off view from aggregate data.')
