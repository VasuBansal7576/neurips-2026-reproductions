"""Single synthetic run in an isolated interpreter. Never touches a provider account."""
from pathlib import Path
import argparse,sys,tempfile,subprocess,contextlib,io,os,time,zlib,json
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from transport import sha,isolated,unpack,bundle,need
from modal._serialization import serialize

def refuse(fn,*args):
    try:fn(*args)
    except (KeyError,ValueError,TypeError):return
    raise AssertionError('accepted a damaged transport')


def check(root):
    blob,pin,files=bundle(root)
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)
        buf=serialize((isolated(),blob,pin))
        need(len(buf)<150000,'local stream size')
        p=subprocess.run([sys.executable,'-I','-B','-c',"""
import sys,os,time,cloudpickle,io,contextlib
from modal._serialization import deserialize
run,payload,pin=deserialize(sys.stdin.buffer.read(),None)
with contextlib.redirect_stdout(sys.stderr):
    result=run(payload,pin,time.time()+125,True)
sys.stdout.buffer.write(cloudpickle.dumps(result))
"""],cwd=path,input=buf,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=90)
        if p.returncode!=0:raise ValueError(p.stderr.decode()[-650:])
        import cloudpickle
        result=cloudpickle.loads(p.stdout)
        mapped=unpack(result,True)
        need(result[0]=='complete' and len(mapped)==26,'all 12 synthetic cells '+p.stderr.decode()[-180:])
        refuse(unpack,result,False)
        for key,value in [('../file',b'0'),('cycle-current-p1/scores.jsonl.gz',b'0'),('run.json',b'{}')]:
            refuse(unpack,('complete',{**mapped,key:value},2),True)
        refuse(unpack,('complete_cycle',mapped,30),True)
        if os.getenv('SYNTHETIC_ONLY_ROOT'):
            out=Path(os.environ['SYNTHETIC_ONLY_ROOT'])
            out.mkdir(exist_ok=False,mode=0o700)
            for k,v in mapped.items():
                (out/k).parent.mkdir(exist_ok=True)
                (out/k).write_bytes(v)
        print('OK',len(files),'allowlisted source files,',len(mapped),'synthetic returns, 5 corruptions rejected;',len(buf),'serialized bytes')
        print('Bundle digest',pin)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=Path,default=HERE.parents[1])
    check(ap.parse_args().root)
