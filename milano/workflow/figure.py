"""Create an original data graphic in a bounded process-local directory."""
from collections import deque
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Lock
import os

from PIL import Image, ImageDraw, ImageFont
import numpy as np

from experiment import METHODS, parse, run, checked
from score import in_disc

_CACHE=TemporaryDirectory(prefix="milano-figure-")
_FILES=deque()
_LOCK=Lock()
INK="#12363d"
GREY="#486063"
ACCENT="#007363"
WARM="#b43e21"


def draw(key):
    s,angle,k=parse(key)
    target=checked()
    side=312
    paper=Image.new("RGB",(1060,568),"#fbfaf5")
    pen=ImageDraw.Draw(paper)
    def label(x,y,line,size,color=INK):
        pen.text((x,y),line,fill=color,font=ImageFont.load_default(size=size))
    label(29,17,f"One more excursion     /     fit {s}     /     angles {angle}",24)
    label(29,55,f"Same scoring map throughout.  {k-1} earlier excursions in grey.  Excursion {k} in teal.  Inside samples in red.",16,GREY)
    base=np.clip(np.log1p(10000*target)/np.log(15),0.,1.)[::-1]
    bg=np.array([250,248,238])[None,None,:]-base[:,:,None]*np.array([57,27,30])[None,None,:]
    image=Image.fromarray(np.uint8(bg)).resize((2*side,2*side),Image.Resampling.NEAREST)
    for i,(arm,name) in enumerate(zip(METHODS,("OT-CFM +NFZ","Time-warp","Time-warp, mask hidden"),strict=True)):
        x=29+343*i
        record,path=run(arm,key)
        label(x,92,("A   ","B   ","C   ")[i]+name,19,WARM if i==2 else INK)
        pane=image.copy()
        ink=ImageDraw.Draw(pane)
        hits=in_disc(path)
        inside=np.flatnonzero(hits)
        for chosen,rad,shade in ((np.arange(len(path)-200),1,"#829695"),
                                 (np.arange(len(path)-200,len(path)),2,ACCENT),
                                 (inside,3,"#d93813")):
            spots=path[chosen]
            pts=np.column_stack([(spots[:,0]+1)*side,(1-spots[:,1])*side]).round().astype(int).tolist()
            if rad==1:
                ink.point([tuple(p) for p in pts],fill=shade)
            else:
                for px,py in pts: ink.ellipse((px-rad,py-rad,px+rad,py+rad),fill=shade)
        box=[side*1.09,side*.87,side*1.29,side*1.07]
        ink.ellipse(box,outline=WARM,width=2)
        paper.paste(pane.resize((side,side),Image.Resampling.LANCZOS),(x,123))
        pen.rectangle((x,123,x+side,123+side),outline="#c8d4cd",width=1)
        a,b=record["before"],record["after"]
        label(x,451,f"rho    {a['rho']:.4f}  to  {b['rho']:.4f}",17)
        label(x,477,f"inside   {b['inside']} / {b['n']:,}    ({b['inside_pct']:.3f}%)",17)
        label(x,504,f"new hits    +{b['inside']-a['inside']}",15,GREY)
    label(29,540,"A and B share the masked input.  C is a diagnostic only.  Lengths are matched at 200 points per excursion.",14,GREY)
    file=Path(_CACHE.name)/f"fit{s}-draw{angle}-n{k}.png"
    with _LOCK:
        if not file.exists():
            tmp=file.with_suffix(".partial")
            paper.save(tmp,format="PNG")
            os.replace(tmp,file)
            _FILES.append(file)
            if len(_FILES)>48: _FILES.popleft().unlink(missing_ok=True)
    return str(file)
