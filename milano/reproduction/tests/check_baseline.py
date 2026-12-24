"""Require equivalence of saved analytical paths and the original adapter."""
import json
from pathlib import Path

import numpy as np
from check_reference import check_target,check_warp,check_metrics,read
from milano import SEEDS
from score import score


if __name__=='__main__':
    pmf=check_target()
    check_warp(pmf,True)
    values=[]
    for seed in SEEDS:
        pos=read("warp",seed)
        assert pos.shape==(25600,2)
        check_metrics(pos,pmf)
        values.append(score(pos,pmf))
        print('primary baseline',seed,json.dumps(values[-1],sort_keys=True))
    for k in ('rho','inside_pct'):
        a=np.array([v[k] for v in values])
        print(k,'mean',a.mean(),'population SD',a.std())
