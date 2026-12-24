"""Regenerate vector figures from raw rational observations."""
import csv
from fractions import Fraction as F
from pathlib import Path
from statistics import mean

def start(title,description,height):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 {height}" role="img"><title>{title}</title><desc>{description}</desc>',
            '<style>text{font:16px system-ui,sans-serif;fill:#142f3c}.big{font-weight:700;font-size:25px}.small{font-size:14px}</style>',
            '<rect width="100%" height="100%" fill="#f8f6ef"/>',label(28,45,title,"big")]

def label(x,y,text,style="",anchor="start"):
    return f'<text class="{style}" x="{x}" y="{y}" text-anchor="{anchor}">{text}</text>'

def save(name,content):
    Path("results",name+".svg").write_text("\n".join(content+["</svg>"])+"\n")

def draw():
    with open("results/grid.csv") as f:
        rows=list(csv.DictReader(f))
    a=start("One receipt, two tests","Means across 864 simulations. Ever valid and valid at handoff differ.",420)
    a.append(label(28,78,"Mean probability across 864 conditions    /    pale = ever valid    ·    dark = valid at handoff"))
    for i in range(6):
        x=200+i*118
        a.append(f'<path stroke="#d7dad1" d="M{x} 101V394"/>')
        a.append(label(x,103,str(i*20)+"%","small","middle"))
    for j,(name,title) in enumerate(zip(("OW","occupancy","fast","eager","gate","ET"),
                    ("First hit","Occupancy","Fast","Eager","Expiry gate","Deadline optimal"))):
        vals=[r for r in rows if r["policy"]==name]
        y=120+47*j
        a.append(label(28,y+20,title))
        for k,color,dy in (("hit","#9acdc7",0),("ET","#114e60",14)):
            v=float(mean(F(r[k]) for r in vals))
            w=590*v
            a.append(f'<rect x="200" y="{y+dy}" width="{w:.3f}" height="13" fill="{color}"/>')
            a.append(label(210+w,y+dy+12,f"{v:.1%}","small"))
    save("outcomes",a)
    with open("results/boundary.csv") as f:
        points=[(float(F(r["h"])),float(F(r["gate_minus_eager"]))) for r in csv.DictReader(f)]
    a=start("When waiting backfires","Gate minus eager crosses zero at h=4/9. Right panel zooms near zero.",405)
    a.append(label(28,77,"Deadline success difference, gate minus eager    /    H = 4, B = 3, lease = 2, certain revision at tick 3"))
    for left,low,high,lo,hi in ((74,0,1,-.1,.4),(515,.4,1,-.012,.012)):
        def x(h):
            return left+325*(h-low)/(high-low)
        def y(v):
            return 117+210*(high_v-v)/(high_v-lo)
        high_v=hi
        a.append(label(left,104,"Full scale" if left==74 else "Zoom near zero"))
        for v in (lo,0,hi):
            a.append(f'<path stroke="#a3aba9" d="M{left} {y(v)}h325"/>')
            a.append(label(left-7,y(v)+4,f"{v:.1%}","small","end"))
        for h in (low,(low+high)/2,high):
            a.append(label(x(h),351,f"{h:.0%}","small","middle"))
        a.append(f'<path stroke="#ad4324" stroke-dasharray="4 5" d="M{x(4/9)} 117V327"/>')
        coords=" ".join(f"{x(h):.2f},{y(v):.2f}" for h,v in points if low<=h<=high)
        a.append(f'<polyline points="{coords}" stroke="#114e60" fill="none" stroke-width="3"/>')
    a.append(label(450,388,"Block probability h     ·     dashed line at 4/9","small","middle"))
    save("boundary",a)
