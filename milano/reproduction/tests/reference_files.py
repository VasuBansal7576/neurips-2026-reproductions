"""Optional author-code parity setup. No downloads unless --fetch is passed.

The benchmark implementation itself does not import any of these files.
Only the 20 reviewed Git objects pinned in provenance/references.json are used.
"""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

ROOT=Path(__file__).resolve().parents[1]
PIN="c3f104b2c6dd0ce262f0a01da4b6b843f0716124"


def check(folder,fetch=False):
    spec=json.loads((ROOT/"provenance/references.json").read_text())
    if spec["commit"]!=PIN or len(spec["files"])!=20:
        raise ValueError("Source revision changed")
    if fetch: folder.mkdir(parents=True,exist_ok=False)
    total=0
    for name,row in spec["files"].items():
        path=Path(name)
        if path.is_absolute() or ".." in path.parts or row["bytes"]>100000:
            raise ValueError("Invalid file entry")
        dst=folder/path
        if fetch:
            url=f"https://raw.githubusercontent.com/EhsanAghazadeh/uav_ot_cfm/{PIN}/{name}"
            with urlopen(url,timeout=40) as resp:
                b=resp.read(row["bytes"]+1)
        else:
            b=dst.read_bytes()
        obj=hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
        if len(b)!=row["bytes"] or obj!=row["git_blob"] or hashlib.sha256(b).hexdigest()!=row["sha256"]:
            raise ValueError("Source mismatch at "+name)
        if fetch:
            dst.parent.mkdir(parents=True,exist_ok=True)
            with dst.open("xb") as f:
                f.write(b)
        total+=len(b)
        print("OK",name,row["sha256"])
    print("PASS",len(spec["files"]),"verified files",total,"bytes at",PIN)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("directory",type=Path)
    p.add_argument("--fetch",action="store_true",help="Fetch the 20 pinned public files into a new directory")
    args=p.parse_args()
    check(args.directory,args.fetch)
