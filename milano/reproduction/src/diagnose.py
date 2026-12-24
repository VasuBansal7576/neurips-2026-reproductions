"""Registered forensic controls. Never replace the two matched primary arms."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from milano import make_target,read_grid,SEEDS
from score import score
from warp import TimeWarp


def diagnose(grid):
    target = make_target(grid)
    scenarios = dict(release=(.19,.03,.1),no_mask=None,may_exploration=(.3,.3,.3))
    out = []
    for legacy in (False,True):
        for name,disc in scenarios.items():
            plan = TimeWarp(make_target(grid,disc),legacy=legacy)
            rows = []
            for seed in SEEDS:
                a = plan.sample(seed)
                z = score(a,target)
                d = np.sqrt(((a-np.array([.19,.03]))**2).sum(axis=1))
                z.update(seed=seed,max_depth=max(0.,float(.10-d.min())),dwell_s=z['inside']*.1)
                rows.append(z)
            values={k:[float(np.mean([v[k] for v in rows])),float(np.std([v[k] for v in rows]))]
                    for k in ['rho','inside_pct','entries','max_depth','dwell_s']}
            out.append(dict(planning_mask=name,adapter="legacy" if legacy else "released",
                            primary=not legacy and name=="release",rows=rows,mean_sd=values))
    return out


if __name__=="__main__":
    grid=read_grid(Path(__file__).resolve().parents[1]/"data/milano_grid_corrected.npy")
    for result in diagnose(grid):
        print(result['adapter'],result['planning_mask'],'seed 21 NFZ%, entries:',
              f"{result['rows'][0]['inside_pct']:.3f}",result['rows'][0]['entries'])
        print({k:[round(x,5) for x in v] for k,v in result['mean_sd'].items()})
