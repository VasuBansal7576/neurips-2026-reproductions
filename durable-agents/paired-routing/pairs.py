"""Exact feasible paired outcomes and a one-agent routing benchmark. Uses only the standard library."""
from pathlib import Path
from fractions import Fraction as Q
from math import comb
import argparse, csv, json, re
HERE=Path(__file__).resolve().parent


def sign(x,y):
    """Two-sided fair-binomial sign test conditional on x+y discordances."""
    if min(x,y)<0:raise ValueError('negative count')
    n=x+y
    if not n:return Q(1)
    return min(Q(1),Q(2*sum(comb(n,k) for k in range(min(x,y)+1)),2**n))


def feasible(n,a,b,p):
    """Find compatible integer tables. Include both endpoints in a nearest-rounding tie."""
    if not all(type(v) is int for v in (n,a,b)) or not (0<=a<=n and 0<=b<=n and 0<n<=2000):
        raise ValueError('supply two binary margins and a size from 1 through 2000')
    if not isinstance(p,str) or not re.fullmatch(r'(?:0\.[0-9]{1,12}|1\.0{1,12})',p):
        raise ValueError('report p as a decimal string retaining its printed precision')
    half=Q(1,2*10**(len(p)-2))
    out=[]
    for both in range(max(0,a+b-n),min(a,b)+1):
        u=a-both
        v=b-both
        exact=sign(u,v)
        if abs(exact-Q(p))<=half:
            out.append(dict(both=both,only_a=u,only_b=v,neither=n-a-b+both,
                            sign_fraction=str(exact),oracle_solves=a+v,
                            threshold_vs_b=str(Q(v,u+v)) if u+v else None))
    if not out:raise ValueError('no feasible table under the stated test and rounding')
    return out


def outcome(t,q):
    """Expected extra solves over always B. q is correctness conditional on disagreement."""
    if not 0<=q<=1:raise ValueError('q must be a probability')
    return (t['only_a']+t['only_b'])*q-t['only_b']


def actual(file):
    """Evaluate committed A/B routing choices against paired outcomes. No task text needed."""
    per=[]
    seen=set()
    reader=csv.DictReader(file)
    if reader.fieldnames!=['case','a','b','pick']:
        raise ValueError('Use the four CSV columns case,a,b,pick')
    for row in reader:
        key=row['case']
        if None in row or not key or not key.strip() or key.strip()!=key or key in seen:
            raise ValueError('Malformed or repeated case ID')
        seen.add(key)
        if row['a'] not in ('0','1') or row['b'] not in ('0','1') or row['pick'] not in ('a','b'):
            raise ValueError('Use 0/1 and lower-case a/b with full paired coverage')
        per.append((int(row['a']),int(row['b']),int(row[row['pick']])))
    if not per:raise ValueError('empty panel')
    a,b,routed=map(sum,zip(*per));u=sum(x>y for x,y,_ in per);v=sum(x<y for x,y,_ in per)
    right=sum(z for x,y,z in per if x!=y)
    if routed-b!=right-v:raise ArithmeticError('route identity')
    return dict(n=len(per),a=a,b=b,both=a-u,only_a=u,only_b=v,neither=len(per)-a-v,
                oracle=a+v,chosen=routed,versus_b=routed-b,decisive_cases=u+v,
                correct_on_decisive=right,exact_sign_a_vs_b=str(sign(u,v)))


def derive():
    src=json.loads((HERE/'tables.json').read_text())
    if src['terminal_bench_1_1_gpt_5_4']['medium']!=src['medium'][0][2:4]:
        raise ValueError('mismatched Terminal-Bench medium cells')
    out=[]
    for name,n,a,b,p in src['medium']:
        rows=feasible(n,a[0],b[0],p)
        out.append(dict(benchmark=name,n=n,a=a[0],b=b[0],p=p,tables=rows,
                        at_80_percent=[str(min(outcome(r,Q(4,5)) for r in rows)),
                                       str(max(outcome(r,Q(4,5)) for r in rows))]))
    cost=[]
    for (effort,(a,b)),cap in zip(src['terminal_bench_1_1_gpt_5_4'].items(),src['codex_repriced_at_5_dollars']):
        # Conservative rounding envelope under independent nearest .01M token rounding.
        ta,tb=Q(a[2]),Q(b[2]);ca,cb=Q(a[1]),Q(b[1]);eps=Q(1,200)
        cost.append(dict(effort=effort,b_to_a_token_ratio_rounded=round(float(tb/ta),6),
                         worst_rounded_ratio_lower_bound=str((tb-eps)/(ta+eps)),savings_usd_cents=int(100*(cb-ca)),
                         repriced_savings_usd_cents=int(100*(Q(cap)-ca)),solve_gap=a[0]-b[0]))
    return dict(source=src['sha256'],paired=out,cost=cost)


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    mode=ap.add_mutually_exclusive_group()
    mode.add_argument('--emit',action='store_true',help='write the exact result to stdout')
    mode.add_argument('--panel',type=Path,help='CSV with case,a,b,pick from your own frozen routing test')
    mode.add_argument('--counts',nargs=4,metavar=('N','A','B','P'),help='two binary margins and a rounded exact sign p')
    opts=ap.parse_args()
    if opts.panel:
        with opts.panel.open(newline='',encoding='utf-8') as f:print(json.dumps(actual(f),indent=2))
        return
    if opts.counts:
        n,a,b,p=opts.counts
        print(json.dumps(feasible(int(n),int(a),int(b),p),indent=2));return
    result=derive()
    body=json.dumps(result,indent=2,sort_keys=True)+'\n'
    if opts.emit:print(body,end='');return
    if (HERE/'inversion.json').read_text()!=body:raise ValueError('archived analysis differs')
    for d in result['paired']:
        ts=d['tables']
        print(d['benchmark'],len(ts),'feasible table(s). A-only',ts[-1]['only_a'],'to',ts[0]['only_a'],
              'B-only',ts[-1]['only_b'],'to',ts[0]['only_b'])
    print('All margins checked. No agent runs, provider requests or task-level inferences.')
if __name__=='__main__':main()
