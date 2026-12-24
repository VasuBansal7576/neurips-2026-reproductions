"""Draw the four boards from the scored outcomes. No external assets."""
from PIL import Image,ImageDraw,ImageFont
import tempfile
from pathlib import Path
from boards import ACTIONS
from functools import lru_cache
import os
INK='#132C36'
LIGHT='#EFF4F2'
GREEN='#00674E'
RED='#A73428'
def hand(c):
    if c=='.':return 'empty'
    return ('red ' if c.isupper() else 'blue ')+dict(k='key',x='box',b='ball')[c.lower()]
def location(b):
    return ', '.join(f"{dict(zip('>v<^',['facing east','facing south','facing west','facing north']))[c] if c in '>v<^' else hand(c)} at {'ABCD'[i%4]}{i//4+1}" for i,c in enumerate(b) if c!='.')
def draw(image,b,h,x,y):
    d=ImageDraw.Draw(image)
    font=ImageFont.load_default(size=21)
    for j in range(4):
        d.text((x+39+j*80,y-18),'ABCD'[j],font=font,fill='#546870',anchor='mm')
        d.text((x-19,y+39+j*80),str(j+1),font=font,fill='#546870',anchor='mm')
    for i,c in enumerate(b):
        u,v=x+80*(i%4),y+80*(i//4)
        d.rounded_rectangle((u,v,u+75,v+75),9,fill='#DBE8E4' if c in '>v<^' else '#F1F4F3')
        m,n=u+38,v+38
        if c=='.':d.ellipse((m-2,n-2,m+2,n+2),fill='#AAB7B6');continue
        if c in '>v<^':
            angle='>v<^'.index(c)
            points=[]
            for a,z in [(28,0),(-19,-21),(-10,0),(-19,21)]:
                for _ in range(angle):a,z=-z,a
                points.append((m+a,n+z))
            d.polygon(points,fill=INK)
            continue
        color='#D4523F' if c.isupper() else '#2861B4'
        if c.lower()=='x':
            d.rounded_rectangle((m-23,n-22,m+23,n+22),5,fill=color)
            d.line((m-21,n-8,m+21,n-8),'white',4)
            d.rectangle((m-5,n-10,m+5,n),fill='white')
        if c.lower()=='b':
            d.ellipse((m-22,n-22,m+22,n+22),fill=color)
            d.arc((m-15,n-15,m+15,n+15),190,265,fill='white',width=5)
        if c.lower()=='k':
            d.ellipse((m-24,n-22,m+5,n+7),outline=color,width=9)
            d.line((m-1,n+1,m+18,n+20),color,9)
            d.line((m+9,n+10,m+20,n-1),color,7)
    d.text((x+158,y+345),'Hand  /  '+hand(h),font=ImageFont.load_default(size=25),fill=INK,anchor='mm')
@lru_cache(maxsize=128)
def render(case,b,h,items):
    image=Image.new('RGB',(1040,1112),LIGHT)
    d=ImageDraw.Draw(image)
    for i,(label,state,action) in enumerate([('Start',b+h,None),*items]):
        x=20+510*(i%2)
        y=20+546*(i//2)
        d.rounded_rectangle((x,y,x+488,y+524),24,fill='white')
        d.text((x+244,y+49),label if i==0 else label+'  /  '+ACTIONS[action],
               font=ImageFont.load_default(size=36),anchor='mm',fill=GREEN if i==1 else INK)
        draw(image,state[:-1],state[-1],x+88,y+122)
    folder=Path(os.environ['GRADIO_TEMP_DIR'])/'boards'
    folder.mkdir(exist_ok=True,parents=True)
    path=folder/f'{case}-{items[-1][0]}-{items[-1][-1]}.png'
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
        image.save(tmp,format='PNG')
    os.replace(tmp.name,path)
    from gradio_client.utils import encode_file_path
    return dict(path=str(path),url='/gradio_api/file='+encode_file_path(str(path)),is_file=True)
