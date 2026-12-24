"""One visible transition in the released deposit convention (x first)."""
import numpy as np
def advance(grid,hand,a):
    g=np.asarray(grid,dtype=int).copy()
    col,obj=map(int,np.asarray(hand).ravel())
    x,y=np.argwhere(g[:,:,0]==10).reshape(2)
    d=g[x,y,2]
    dx,dy=((1,0),(0,1),(-1,0),(0,-1))[d]
    f=(x+dx,y+dy)
    other,tint,_=g[f]
    portable=other in (5,6,7,8,9)
    if a in (0,1): g[x,y,2]=(d+2*a-1)%4
    elif a==2 and other==1: g[f],g[x,y]=g[x,y].copy(),[1,0,0]
    elif a==4 and obj!=1 and other==1:
        g[f]=obj,col,0
        col,obj=5,1
    elif portable and (a==6 or (a==3 and obj==1)):
        g[f]=obj,(0 if obj==1 else col),0
        col,obj=tint,other
    elif a==5:
        if other in (5,6) and tint in (0,2): g[f][1]=2-tint
        if other==7: col,obj=5,1
    return g,np.array([col,obj])
