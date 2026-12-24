"""Assess the fixed raster test documented in provenance/FIGURE-CHECK.md.

The published paper is read in memory. Only numeric scores are exported.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pymupdf
from scipy.spatial import cKDTree

from milano import SEEDS, read_grid, make_target
from warp import TimeWarp

PDF_SHA="858b3b40574e1f10ed83399e574eb63e236a6a94b7075f13bc9937eb3946168c"


def region(x,y):
    return (np.abs(y)<.75) & (x*x+y*y>=.35**2) & (x*x+y*y<=.96**2)


def residual(path,panel_ij=(0,1)):
    if hashlib.sha256(path.read_bytes()).hexdigest()!=PDF_SHA:
        raise ValueError("Expected arXiv 2605.13063v1 PDF")
    doc=pymupdf.open(path)
    page=doc[44]
    (image,)=page.get_images()
    pix=pymupdf.Pixmap(doc,image[0])
    assert (pix.width,pix.height,pix.n)==(2080,2869,3)
    a=np.frombuffer(pix.samples_mv,dtype=np.uint8).reshape(2869,2080,3)
    def panel(i,j):
        x,y=8+j*696,8+i*727
        return a[y:y+672,x:x+672].astype(np.int16)
    # The middle order statistic without converting to doubles.
    base=np.sort(np.stack([panel(0,0),panel(1,1),panel(1,2)]),axis=0)[1]
    return np.abs(panel(*panel_ij)-base).max(axis=2)


def run(path,grid):
    delta=residual(path)
    candidates={}
    for mask in (True,False):
        generator=TimeWarp(make_target(grid) if mask else make_target(grid,None))
        for seed in SEEDS:
            xy=generator.sample(seed)[::3]
            selected=xy[region(xy[:,0],xy[:,1])]
            pts=(selected*[1,-1]+1)*336
            candidates[('masked' if mask else 'unmasked',seed)]=(pts,cKDTree(pts))
    return measure(delta,candidates)


def measure(delta,candidates):
    rows=[]
    for threshold in (20,32,44):
        j,i=np.nonzero(delta>=threshold)
        foreground=np.stack([i+.5,j+.5],axis=1)
        a,b=foreground.T/336.-1
        observed=foreground[region(a,b)]
        tree=cKDTree(observed)
        for (label,seed),(points,index) in candidates.items():
            d=index.query(observed,workers=1)[0]
            back=tree.query(points,workers=1)[0]
            for tol in (2,3,4):
                rows.append(dict(input=label,seed=seed,threshold=threshold,tolerance_px=tol,
                                 observed_pixels=len(observed),path_points=len(points),
                                 pixels_near_path=int((d<=tol).sum()),points_near_foreground=int((back<=tol).sum()),
                                 recall=float((d<=tol).mean()),precision=float((back<=tol).mean())))
    return {'pdf_sha256':PDF_SHA, 'page':45, 'figure':10,'rows':rows}


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('pdf',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    data=run(args.pdf,read_grid(Path(__file__).resolve().parents[1]/'data/milano_grid_corrected.npy'))
    for row in data['rows']:
        if row['threshold']==32 and row['tolerance_px']==3:
            print(row)
    args.out.write_text(json.dumps(data,indent=2)+'\n')
