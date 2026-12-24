"""Slow independent path expansion. Absolute expiry and external version ledger."""
from fractions import Fraction as F
from leasebench import State

def expand(c,policy):
    sums=[F(0)]*6
    mass=F(0)
    count=0
    norm=sum(c.gamma**i for i in range(c.H))
    def visit(t,p,ver,expiry,ledger,prepared,spent,first,area):
        nonlocal mass,count
        for rev,pr in ([(True,c.d),(False,1-c.d)] if t==c.revision else [(False,1)]):
            now=ver+rev
            for blocked,pb in ((True,c.h),(False,1-c.h)):
                weight=p*pr*pb
                if not weight:
                    continue
                ready=prepared and not rev and (not blocked or c.durable)
                end=0 if rev else expiry
                repeated=len(ledger)>len(set(ledger))
                obs=State(c.B-spent,ready,max(0,end-t+1),now in ledger,bool(first),repeated)
                action="wait" if blocked else policy(t,obs)
                if action not in ("wait","collect","send") or (action!="wait" and spent>=c.B):
                    raise ValueError("action/budget")
                if action=="send" and c.key and now in ledger or action=="collect" and ready:
                    raise ValueError("lock or preparation violation")
                cost=spent+(action!="wait")
                next_ready=ready if action=="wait" else action=="collect"
                prob=(F(9,10) if ready else F(1,2)) if action=="send" else F(0)
                for ok,pa in ((True,prob),(False,1-prob)):
                    if not pa:
                        continue
                    new_end=t+c.L-1 if ok else end
                    receipts=ledger+[now] if ok else ledger
                    valid=int(new_end>=t)
                    hit=first or (t if valid else 0)
                    value=area+valid*c.gamma**(t-1)
                    if t<c.H:
                        visit(t+1,weight*pa,now,new_end,receipts,next_ready,cost,hit,value)
                    else:
                        count+=1
                        mass+=weight*pa
                        for i,m in enumerate((valid,c.gamma**(hit-1) if hit else 0,value/norm,
                                              int(bool(hit)),int(len(receipts)>len(set(receipts))),cost)):
                            sums[i]+=weight*pa*m
    visit(1,F(1),0,0,[],False,0,0,F(0))
    if mass!=1:
        raise ArithmeticError("lost paths")
    return count,dict(zip(("ET","OW","occupancy","hit","repeat","tokens"),sums))
