from fractions import Fraction as F
from leasebench import adaptive,Planner,Case,forward
from study import grid,check,contrast,write

def run():
    rows=[]
    for i,c in enumerate(grid(),1):
        p=Planner(c)
        gate=p.score("gate")["ET"]
        for err in (-F(1,4),F(0),F(1,4)):
            estimate=min(F(1),max(F(0),c.h+err))
            out=forward(c,adaptive(c,estimate),p)["metrics"]
            gain=out["ET"]-gate
            if not err:
                check(gain>=0,i)
            rows.append(dict(cell=i,error=err,estimate=estimate,gain=gain,**out))
    write("adaptive",rows)
    bounds=[]
    for h in sorted({F(i,100) for i in range(101)}|{F(4,9),F(3,13)}):
        c=Case(4,3,2,h,F(1),False,False,F(13,20),3)
        planner=Planner(c)
        gap=planner.score("gate")["ET"]-planner.score("eager")["ET"]
        check(gap==(1-h)**3*(4-9*h)/10,h)
        bounds.append(dict(h=h,gate_minus_eager=gap,collect=F(9,10)*(1-h),
                           send=F(1,2)+F(1,4)*(1-h)))
    write("boundary",bounds)
    ans={str(err):contrast([r["gain"] for r in rows if r["error"]==err])
         for err in (-F(1,4),F(0),F(1,4))}
    print("103 boundary checks; adaptive minus gate",ans)
    return ans
