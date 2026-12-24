"""Optional one-pass verification against the raw file checksums from Harvard.

Never called by the standard comparison. Data from BigDataChallenge contest
http://www.telecomitalia.com/tit/en/bigdatachallenge.html under ODbL 1.0.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import md5, sha256
import io
import json
from pathlib import Path
import tempfile
import time
from urllib.request import Request,urlopen
from zipfile import ZipFile

import numpy as np

SOURCE = "https://www.kaggle.com/api/v1/datasets/download/dkgmgo/telecom-italia-milan?datasetVersionNumber=1"
TOTAL = 5426415532
COLUMNS = ["sms_in","sms_out","call_in","call_out","internet"]
ORIGIN = datetime(2013,11,1,tzinfo=timezone(timedelta(hours=1)))


def daily(raw,day):
    import pyarrow as pa
    import pyarrow.csv as csv

    pa.set_cpu_count(1)
    pa.set_io_thread_count(1)
    names=["cell","ms","country",*COLUMNS]
    columns={"cell":pa.int32(),"ms":pa.int64(),**{k:pa.float64() for k in COLUMNS}}
    it=csv.open_csv(pa.BufferReader(raw),
        read_options=csv.ReadOptions(column_names=names,block_size=8*2**20,use_threads=False),
        parse_options=csv.ParseOptions(delimiter="\t",quote_char=False),
        convert_options=csv.ConvertOptions(column_types=columns,include_columns=list(columns),null_values=[""]))
    slots=np.zeros(144,dtype=np.int64)
    sizes=np.zeros(5,dtype=np.int64)
    sums=np.zeros((5,10000))
    base=int((ORIGIN+timedelta(days=day)).timestamp())*1000
    off_range=0
    n=0
    lower=10**14
    upper=0
    for batch in it:
        cell=batch.column(0).to_numpy()-1
        if cell.size==0 or cell.min()<0 or cell.max()>=10000:
            raise ValueError('Invalid cell ID')
        timestamps=batch.column(1).to_numpy()
        if np.any((timestamps-base)%600000):
            raise ValueError('Unexpected time resolution')
        delta=(timestamps-base)//600000
        lower=min(lower,int(timestamps.min()))
        upper=max(upper,int(timestamps.max()))
        off_range+=int(np.count_nonzero((delta<0)|(delta>=144)))
        slots+=np.bincount(delta%144,minlength=144)
        for j in range(5):
            column=batch.column(j+2)
            vals=column.to_numpy(zero_copy_only=False)
            sizes[j]+=column.null_count
            if column.null_count:
                vals=np.where(np.isnan(vals),0.,vals)
            if not np.isfinite(vals).all() or vals.min()<0.:
                raise ValueError("Invalid activity value")
            sums[j]+=np.bincount(cell,weights=vals,minlength=10000)
        n+=len(cell)
    return sums,dict(rows=n,slots=int(np.count_nonzero(slots)),outside_calendar_rows=off_range,
                     first_ms=lower,last_ms=upper,empty=sizes.tolist(),totals=sums.sum(axis=1).tolist())


def download(dest,deadline=None):
    """Single public archive. No account, token, retry or unpacked local copy."""
    n=0
    h=sha256()
    with urlopen(Request(SOURCE,headers={"User-Agent":"Milano-Aggregate-Audit/1.0"}),timeout=90) as response:
        if response.status!=200:
            raise ValueError("Archive request did not return HTTP 200")
        while True:
            if deadline and time.time()>deadline-60:
                raise TimeoutError("Archive deadline")
            part=response.read(8*2**20)
            if not part:
                break
            n+=len(part)
            if n>TOTAL:
                raise ValueError("Unexpected archive size")
            h.update(part)
            dest.write(part)
            if n%(512*2**20)==0:
                print("ARCHIVE_BYTES",n,flush=True)
    if n!=TOTAL:
        raise ValueError("Truncated or changed archive")
    dest.seek(0)
    return h.hexdigest()


def orientation(geojson):
    doc=json.loads(geojson)
    centres=np.zeros((10000,2))
    seen=set()
    for item in doc["features"]:
        no=int(item["properties"]["cellId"])
        if not 1<=no<=10000 or no in seen:
            raise ValueError("Grid ID mismatch")
        seen.add(no)
        bounds=np.asarray(item["geometry"]["coordinates"],dtype=float).reshape(-1,2)
        centres[no-1]=(bounds.max(axis=0)+bounds.min(axis=0))/2
    if len(seen)!=10000:
        raise ValueError('Incomplete grid')
    centres=centres.reshape(100,100,2)
    return dict(n_cells=len(seen),east_increasing=bool((np.diff(centres[:,:,0],axis=1)>0).all()),
                north_increasing=bool((np.diff(centres[:,:,1],axis=0)>0).all()))


def audit(archive,manifest,archive_sha,deadline=None):
    import pyarrow as pa
    rows=[]
    arrays=[]
    if len(manifest)!=62:
        raise ValueError('Wrong archive manifest')
    with ZipFile(archive) as z:
        if len(z.namelist())!=63:
            raise ValueError("Invalid member count")
        gridname='data/milano-grid.geojson'
        if z.getinfo(gridname).file_size!=3168596:
            raise ValueError("Grid metadata size")
        shape=orientation(z.read(gridname))
        print("GRID ORDER",shape,flush=True)
        for j,r in enumerate(manifest):
            if deadline and time.time()>deadline-45:
                raise TimeoutError("Aggregation deadline")
            name='sms-call-internet-mi-'+str((ORIGIN+timedelta(days=j)).date())+'.txt'
            if r["name"]!=name or z.getinfo("data/"+name).file_size!=r["size"] or r["size"]>400000000:
                raise ValueError("Unexpected archive member")
            stream=z.read("data/"+name)
            if md5(stream,usedforsecurity=False).hexdigest()!=r["md5"]:
                raise ValueError("Harvard checksum mismatch")
            sums,stats=daily(stream,j)
            record=dict(**r,**stats,sha256=sha256(stream).hexdigest())
            del stream
            print("DAY",name,record["rows"],record["slots"],record["outside_calendar_rows"],
                  record["sha256"],flush=True)
            arrays.append(sums)
            rows.append(record)
    full=np.array(arrays)
    # Return country-agnostic static summaries only.
    out=io.BytesIO()
    np.savez_compressed(out,nov=full[:30].sum(axis=0),dec=full[30:61].sum(axis=0),jan1=full[61])
    payload=out.getvalue()
    info=dict(archive_sha256=archive_sha,archive_bytes=TOTAL,source=SOURCE,channel_order=COLUMNS,
              grid_orientation=shape,rows=rows,aggregate_sha256=sha256(payload).hexdigest(),
              packages={"pyarrow":pa.__version__,"numpy":np.__version__})
    return info,payload


def run(manifest,deadline=None):
    with tempfile.TemporaryFile() as archive:
        start=time.monotonic()
        h=download(archive,deadline)
        elapsed=time.monotonic()-start
        print("ARCHIVE",TOTAL,h,"seconds",elapsed,flush=True)
        info,data=audit(archive,manifest,h,deadline)
        info.update(download_s=elapsed,elapsed_s=time.monotonic()-start)
        return info,data
