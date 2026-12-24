"""Secondary field, path and provenance checks, excluded from the main decision."""
from __future__ import annotations

from pathlib import Path
import json
import numpy as np

from analysis import ROOT, SEEDS, ARMS, SHAPES, compare_json, read_primary, require, summary, write_json
from score import score
from milano import read_grid, make_target
from warp import TimeWarp


def geometry(xy, cycle_size):
    """Segment projection and clipped chord length, accounting for zero-length steps."""
    center = np.array([.19,.03])
    r = .1
    p = xy-center
    d = np.diff(p,axis=0)
    dist = np.sqrt((p*p).sum(axis=1))
    length = np.sqrt((d*d).sum(axis=1))
    unit = np.divide(d,length[:,None],out=np.zeros_like(d),where=length[:,None]>0)
    proj = -(p[:-1]*unit).sum(axis=1)
    orth = p[:-1,0]*unit[:,1]-p[:-1,1]*unit[:,0]
    half = np.sqrt(np.maximum(r*r-orth*orth,0.))
    clipped = np.maximum(0.,np.minimum(proj+half,length)-np.maximum(proj-half,0.))
    hidden = (dist[:-1]>r) & (dist[1:]>r) & (clipped>0.)
    between = np.arange(1,len(xy)) % cycle_size == 0

    def group(index):
        return dict(n=int(index.sum()), strictly_inside_length=float(clipped[index].sum()),
                    hidden_crossings=int(hidden[index].sum()),
                    segments_with_positive_inside_length=int((clipped[index]>0).sum()))
    return dict(min_sample_distance=float(dist.min()), max_sample_depth=float(max(0.,r-dist.min())),
                within_cycle=group(~between), between_cycles=group(between))


def distance(p,q):
    return dict(total_variation=float(.5*np.abs(p-q).sum()), max_cell_difference=float(np.abs(p-q).max()))


def calendar(target):
    with np.load(ROOT/"data/monthly-sums.npz",allow_pickle=False) as a:
        nov = a["nov"].sum(axis=0).reshape(100,100)
        both = (a["nov"]+a["dec"]).sum(axis=0).reshape(100,100)/(61*144)
    deposited = read_grid(ROOT/"data/milano_grid_corrected.npy")
    unmasked = make_target(deposited, None)
    comparisons = {}
    for name, activity in (("november",nov),("november_december",both)):
        mask = make_target(activity)
        full = make_target(activity,None)
        comparisons[name] = dict(
            raw=distance(deposited/deposited.sum(),activity/activity.sum()),
            smooth=distance(unmasked,full), masked=distance(target,mask),
            disc_removed_mass=float(full[mask==0].sum()))
    np.testing.assert_allclose(target,make_target(nov),rtol=0,atol=2.e-17)
    return make_target(both), comparisons


def comparator(target, unmasked, additional=None, saved=None):
    fields = {"masked":target,"unmasked":unmasked}
    rowset = []
    for planning, grid in fields.items():
        plan = TimeWarp(grid)
        points = {}
        for seed in SEEDS:
            xy = plan.sample(seed)
            if planning=="masked" and saved:
                main = read_primary(saved,"warp",seed)
                np.testing.assert_allclose(main,xy,atol=1.e-9,rtol=0.)
                xy = main
            if planning=="unmasked" and additional is not None:
                additional[seed] = xy
            points[seed] = xy
        for scoring, pmf in fields.items():
            rows = [dict(seed=s, **score(points[s],pmf)) for s in SEEDS]
            rowset.append(dict(planning=planning, scoring=scoring, rows=rows, measured=summary(rows)))
        require([r["inside"] for r in rowset[-1]["rows"]]==[r["inside"] for r in rowset[-2]["rows"]],
                "Scoring field cannot alter point hits")
    return rowset


def diagnostics(target, source_folder, extras=None):
    field_2m, fields = calendar(target)
    tests = dict(field_comparisons=fields)
    xy2 = TimeWarp(field_2m)
    analytic = [dict(seed=s, **score(xy2.sample(s),field_2m)) for s in SEEDS]
    tests["two_month_replanned_warp_only"] = dict(rows=analytic, measured=summary(analytic))
    unmasked = np.load(ROOT/"data/unmasked.npy",allow_pickle=False)
    tests["two_by_two"] = comparator(target,unmasked,additional=extras,saved=source_folder)
    tests["geometry"] = {}
    tests["fixed_paths_two_month_score"] = {}
    for method in ARMS:
        geom, rows = [], []
        for seed in SEEDS:
            xy = read_primary(source_folder,method,seed)
            geom.append(dict(seed=seed,**geometry(xy,SHAPES[method][1])))
            rows.append(dict(seed=seed,**score(xy,field_2m)))
        tests["geometry"][method] = geom
        tests["fixed_paths_two_month_score"][method] = dict(rows=rows,measured=summary(rows))
    return tests


def save(out, target, source_folder):
    out.mkdir(parents=True,exist_ok=False)
    extras = {}
    result = diagnostics(target,source_folder,extras=extras)
    write_json(out/"sensitivity.json",result)
    for seed,p in extras.items():
        np.savez_compressed(out/f"warp-unmasked-{seed}.npz",pos=p,seed=seed,method="warp-unmasked",
                            domain=np.array([-1.,1.,-1.,1.]),times=.01*np.arange(len(p)))
    print("Additional controls saved",out)


def audit():
    from source_audit import audit as compare_source
    from appendix_check import run as appendix
    from diagnose import diagnose

    def check(path,value):
        compare_json(json.loads((ROOT/path).read_text()),value)
        print("PASS",path)

    check("results/source-comparison.json",compare_source(ROOT/"data"))
    activity = read_grid(ROOT/"data/milano_grid_corrected.npy")
    check("results/appendix-check.json",appendix(activity))
    check("results/adapter-check.json",diagnose(activity))
    exact = np.load(ROOT/"data/target.npy",allow_pickle=False)
    extras = {}
    check("diagnostics/sensitivity.json",diagnostics(exact, ROOT/"results",extras))
    for s,xy in extras.items():
        with np.load(ROOT/f"diagnostics/warp-unmasked-{s}.npz",allow_pickle=False) as z:
            np.testing.assert_allclose(z["pos"],xy,rtol=0,atol=1.e-9)
    from learned_check import auxiliary
    published=json.loads((ROOT/"diagnostics/learned-check.json").read_text())
    compare_json(published["appendix"],auxiliary(ROOT/"results",exact))
    print("PASS learned-arm Appendix N.1 checks")
    print("PASS secondary time-warp coordinates. The optional PDF overlay is a separate check.")
