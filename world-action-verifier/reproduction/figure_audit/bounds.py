"""Finite-panel lower bounds on strict pairwise wins, with no seed labels."""
from fractions import Fraction as F
from math import sqrt
import json,argparse
from moments import HERE,NAMES,MODES,factor,need,recover,center


def max_nonwins(n,gap,norm_squared):
    # D = other error minus lower-mean error, with strictly positive mean gap.
    # norm_squared bounds sum_i (D_i-gap)^2. For k nonpositive values the
    # smallest possible centered sum is n*k*gap^2/(n-k), by Cauchy-Schwarz.
    need(n>=2 and gap>0 and norm_squared>=0,'invalid comparison')
    return n*norm_squared//(n*gap*gap+norm_squared)


def attain(n,x,y,f,k):
    # x and y contain a mean and a half-whisker in each panel. Give both
    # arrays two levels. In a group of k rows, the lower-mean method is
    # above its mean and the other is below. Their centered vectors point
    # in opposite directions. Use exact square comparisons throughout.
    lo,a=x;hi,b=y
    need(a>0 and b>0 and hi>lo and 0<=k<n,'support')
    bad=k or 1
    r=F(f*(n-bad),n*bad)
    s=F(f*bad,n*(n-bad))
    # r,s are squared deviations in units of the indicated whisker.
    need(bad*bad*r==(n-bad)**2*s and bad*r+(n-bad)*s==f,'centered norm')
    need(hi**2>b*b*r and lo**2>a*a*s,'positive control values')
    actual=bad if (hi-lo)**2<=(a+b)**2*r else 0
    need(actual==k,'attainment')
    return True


def comparison(panel,r,n,mode,other):
    i,j='Ours',other
    if r[i][0].lo>r[j][0].hi:i,j=j,i
    gap=(r[j][0]-r[i][0]).lo
    spread=(r[i][1]+r[j][1]).hi
    f=factor(n,mode)
    k=max_nonwins(n,gap,f*spread**2)
    # An exact check. A positive worst-case margin means the supports
    # must be disjoint for every possible pairing.
    separate=gap**2*n>f*(n-1)*spread**2
    need(separate==(k==0),'support equivalence')
    return dict(lower_mean=i,higher_mean=j,min_strict_wins=n-k,n=n,possible_nonwins=k,
                max_nonwins_attained_in_synthetic_pair=attain(n,center(panel,i),center(panel,j),f,k),
                all_pairs_separated=separate,
                lower_bound_on_support_gap=float(gap)-sqrt(f*(n-1)/n)*float(spread))


def report():
    panels=json.loads((HERE/'coordinates.json').read_text())
    out={}
    for label,n,idx in [('v1 n=5',5,0),('v2 n=4',4,1),('v2 n=5',5,1)]:
        p=panels[idx];r=recover(p)
        out[label]={m:{o:comparison(p,r,n,m,o) for o in NAMES if o!='Ours'} for m in MODES}
    return out

if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--emit',action='store_true')
    args=ap.parse_args()
    result=report();body=json.dumps(result,indent=2,sort_keys=True)+'\n'
    if args.emit:print(body,end='')
    else:
        need((HERE/'bounds.json').read_text()==body,'bound report changed')
        print('Minimum strict wins of the lower-mean method. Order Random, Uncertainty, Progress, Oracle.')
        for k,p in result.items():
            for m,row in p.items():
                print(k,m,[d['min_strict_wins'] for d in row.values()],'minimum Random minus WAV',round(row['Random']['lower_bound_on_support_gap'],6))
