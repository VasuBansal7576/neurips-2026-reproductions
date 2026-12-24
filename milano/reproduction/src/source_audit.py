"""Verify receipts and compare the supplied activity to specified raw totals."""
from __future__ import annotations

import argparse
from hashlib import sha256
import itertools
import json
from pathlib import Path

import numpy as np

ROOT=Path(__file__).resolve().parents[1]


def compare(original, candidate):
    if original.shape!=candidate.shape or min(candidate.sum(),original.sum())<=0:
        raise ValueError("Incompatible activities")
    x=original.ravel()
    y=candidate.ravel()
    alpha=float(x.sum()/y.sum())
    diff=(alpha*y-x)
    rel=float(np.abs(diff).sum()/x.sum())
    centered_x=x-x.mean()
    centered_y=y-y.mean()
    rho=float(np.sum(centered_x*centered_y)/np.sqrt(np.sum(centered_x**2)*np.sum(centered_y**2)))
    return dict(scale_to_deposit=alpha,relative_l1=rel,total_variation=rel/2,pearson=rho,
                max_abs_cell_error_after_scaling=float(np.max(np.abs(diff))),
                max_abs_pmf_error=float(np.max(np.abs(diff))/x.sum()),
                matched_up_to_scale=bool(rel<1e-11))


def audit(directory):
    deposit=np.load(ROOT/'data/milano_grid_corrected.npy',allow_pickle=False)
    manifest=json.loads((ROOT/'data/daily-files.json').read_text())
    summary=json.loads((directory/'source-audit.json').read_text())
    if len(summary['rows'])!=62 or len(manifest)!=62:
        raise ValueError('Need 62 original daily checksums')
    for expected,got in zip(manifest,summary['rows'],strict=True):
        if not expected.items()<=got.items() or len(got["sha256"])!=64:
            raise ValueError('Checksum manifest mismatch')
    path=directory/'monthly-sums.npz'
    if sha256(path.read_bytes()).hexdigest()!=summary['aggregate_sha256']:
        raise ValueError("Aggregate digest mismatch")
    with np.load(path,allow_pickle=False) as a:
        nov,dec,jan=(a[k].copy() for k in ('nov','dec','jan1'))
    for month,i,j in ((nov,0,30),(dec,30,61),(jan,61,62)):
        if month.shape!=(5,10000) or not np.isfinite(month).all() or month.min()<0.:
            raise ValueError("Bad source shape")
        np.testing.assert_allclose(month.sum(axis=1),np.sum([r['totals'] for r in summary['rows'][i:j]],axis=0),
                                   rtol=1e-12,atol=1e-9)
    years={"Nov-Dec":nov+dec,"Nov-Dec-Jan1":nov+dec+jan,"Nov":nov,"Dec":dec}
    days={"Nov-Dec":61,"Nov-Dec-Jan1":62,"Nov":30,"Dec":31}
    names=summary['channel_order']
    raw=(nov+dec).sum(axis=0).reshape(100,100)
    primary=compare(deposit,raw/(61*144))
    tests=[]
    for label,time_sum in years.items():
        for size in range(1,6):
            for subset in itertools.combinations(range(5),size):
                trial=time_sum[list(subset)].sum(axis=0).reshape(100,100)
                result=compare(deposit,trial)
                tests.append(dict(days=days[label],period=label,channels=[names[i] for i in subset],
                                  **result))
    tests.sort(key=lambda r:r['relative_l1'])
    orient={}
    for label,array in {'original':raw,'transposed':raw.T}.items():
        for k in range(4):
            orient[label+f'_rot{k*90}']=compare(deposit,np.rot90(array,k))['relative_l1']
    return dict(source_array_sha256=summary['aggregate_sha256'],verified_days=62,
                entries_nov_dec=sum(x['rows'] for x in summary['rows'][:61]),
                entries_plus_jan1=sum(x['rows'] for x in summary['rows']),
                all_days_have_144_slots=all(x['slots']==144 for x in summary['rows']),
                outside_file_date_rows=sum(x['outside_calendar_rows'] for x in summary['rows']),
                orientation=summary['grid_orientation'],paper_recipe=primary,
                orientation_relative_l1=orient,diagnostic_candidates=tests)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('directory',type=Path)
    p.add_argument('--out',type=Path,required=True)
    args=p.parse_args()
    result=audit(args.directory)
    args.out.write_text(json.dumps(result,indent=2)+'\n')
    print({k:v for k,v in result.items() if k not in ('diagnostic_candidates','orientation_relative_l1')})
    print('Orientation diagnostic',result['orientation_relative_l1'])
    print("Top pre-specified channel and date diagnostics")
    for x in result['diagnostic_candidates'][:6]:
        print(x['period'],x['channels'],x['scale_to_deposit'],x['relative_l1'],x['pearson'])
