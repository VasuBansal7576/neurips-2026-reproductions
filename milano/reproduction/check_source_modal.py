"""Optional upstream provenance check, always separate from the scored run.

One ephemeral CPU worker verifies the 62 Harvard file digests. Only the
anonymous static aggregates and provenance are returned. No raw data retained.
"""
import argparse
import json
from pathlib import Path
import signal
import time

from on_modal import ROOT, check_credit, sha, alarm

TIMEOUT=2100
PROVISION=(TIMEOUT+540+180+60)*(.0473+4*.008)/3600+.12


def main(work,amount,execute):
    import modal
    if PROVISION>.25 or not 0<amount<=9:
        raise ValueError("Reserve all benchmark work before checking data")
    credit=check_credit(PROVISION+4.043385,amount)
    print('Active credits and rates confirmed. Source check provision',PROVISION,flush=True)
    if not execute:
        return
    key=work/'activity.json'
    if key.exists():
        raise FileExistsError('Use a new and explicitly funded source check')
    work.mkdir(mode=0o700,parents=True,exist_ok=True)
    dest=work/'aggregate'
    dest.mkdir(exist_ok=False)
    source=ROOT/'src/activity.py'
    manifest=ROOT/'data/daily-files.json'
    env=dict(MKL_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',
             ARROW_IO_THREADS='1',NUMEXPR_NUM_THREADS='1',PYTHONDONTWRITEBYTECODE='1')
    image=modal.Image.debian_slim(python_version='3.12').pip_install(
        "pyarrow==22.0.0","numpy==2.2.6").env(env).add_local_file(source,'/root/activity.py')
    app=modal.App("milano-source-audit",include_source=False)

    @app.function(image=image,serialized=True,cpu=(.5,1),memory=(1536,4096),
                  min_containers=0,max_containers=1,scaledown_window=2,single_use_containers=True,
                  retries=0,startup_timeout=180,timeout=TIMEOUT)
    def read_public_data(spec,expires):
        import sys,time
        if time.time()>expires:
            raise TimeoutError("Stage expired")
        sys.path.insert(0,'/root')
        from activity import run
        return run(spec,expires)

    d=dict(begin=time.time(),provision=PROVISION,source=sha(source.read_bytes()),
           manifest=sha(manifest.read_bytes()),completed=False,preflight=credit)
    def save():
        key.write_text(json.dumps(d,indent=2))
    save()
    signal.signal(signal.SIGALRM,alarm)
    signal.alarm(540)
    try:
        with modal.enable_output(),app.run(detach=False):
            d.update(app=app.app_id,ready=time.time())
            save()
            signal.alarm(TIMEOUT+240)
            c=read_public_data.spawn(json.loads(manifest.read_text()),time.time()+TIMEOUT+180)
            d["call"]=c.object_id
            save()
            try:
                summary,archive=c.get(timeout=TIMEOUT+180)
            except BaseException:
                c.cancel(terminate_containers=True)
                raise
            if sha(archive)!=summary['aggregate_sha256'] or len(summary['rows'])!=62 or len(archive)>2*2**20:
                raise ValueError("Invalid aggregate")
            for expected,got in zip(json.loads(manifest.read_text()),summary['rows'],strict=True):
                if not expected.items()<=got.items():
                    raise ValueError("Wrong daily file")
            (dest/'source-audit.json').write_text(json.dumps(summary,indent=2)+'\n')
            (dest/'monthly-sums.npz').write_bytes(archive)
            d.update(completed=True,returned=time.time(),aggregate_sha=sha(archive))
    finally:
        signal.alarm(0)
        d['end']=time.time()
        save()
        print('Provenance check wall',d['end']-d['begin'],'complete',d['completed'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--work',type=Path,required=True)
    p.add_argument('--available',type=float,required=True)
    p.add_argument('--execute',action='store_true')
    args=p.parse_args()
    main(args.work,args.available,args.execute)
