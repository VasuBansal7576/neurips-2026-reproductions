"""No connection, accelerator or charge. Exercise both sides with fake subprocesses."""
from unittest import TestCase,main
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from types import SimpleNamespace
import time,json
import submit as host,worker
from decimal import Decimal
from hns.budget import quote
def plan(main=False):
    return dict(name='main' if main else 'pilot',slots=[dict(arm='primary',partition='all')] if main else [],
                pool_audit=False,source_sha256='a'*64,runtime=1500 if main else 720)
def fake(cmd,**kwargs):
    path=Path(cmd[cmd.index('--out')+1])
    timing=path/'_smoke/primary/p0/timing.json'
    timing.parent.mkdir(parents=True,exist_ok=True)
    timing.write_text('{}')
    c=path/'_checkpoints';c.mkdir(exist_ok=True)
    (c/'tmp.pt').write_text('forbidden')
    return SimpleNamespace(stdout=b'ok',returncode=0)
def dry(plan,f=fake):
    with patch.object(worker,'fetch',return_value={'bytes':28}),patch.object(worker.subprocess,'run',side_effect=f),patch('hns.data.mapped',return_value={}):
        return worker.run(plan,host.clock_budget(plan['runtime'],Decimal('0')),{},time.time()+200)
class Tests(TestCase):
    def setUp(self):self.tmp=TemporaryDirectory();self.dir=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def test_upper(self):
        for sec in (120,121,720,959,1800,4905,12572):
            b=host.clock_budget(sec,Decimal('0.1'))
            self.assertEqual(Decimal(quote(b)['upper_total_usd']),Decimal('0.1')+host.provision(sec))
        self.assertEqual(host.provision(720),Decimal('0.56'))
    def test_guard(self):
        with self.assertRaises(ValueError):host.clock_budget(1200,Decimal('4.9'))
        with self.assertRaises(ValueError):host.validate(plan()|{'runtime':5000})
        with self.assertRaises(ValueError):host.reserve(self.dir,plan(True))
        with self.assertRaises(ValueError):host.validate(plan(True)|{'slots':plan(True)['slots']*2})
    def test_failed(self):
        def failure(*a,**kw):return SimpleNamespace(stdout=b'error',returncode=1)
        r=dry(plan(),failure)
        m=host.receive(r,self.dir,plan(),{})
        self.assertFalse(m['completed'])
        self.assertFalse(any('checkpoint' in f for f in r))
    def test_escape(self):
        with self.assertRaises(ValueError):
            r=dry(plan())
            r['../outside.json']=b'abc'
            d=json.loads(r['transport/run.json'])
            d['files']['../outside.json']=dict(bytes=3,sha256=host.sha(b'abc'))
            r['transport/run.json']=host.encode(d)
            host.receive(r,self.dir,plan(),{})
    def test_different(self):
        with self.assertRaises(ValueError):
            r=dry(plan())
            r['transport/dry-primary-0.log']=b'edited'
            host.receive(r,self.dir,plan(),{})
    def test_pilot(self):
        r=dry(plan())
        m=host.receive(r,self.dir,plan(),{})
        self.assertTrue(m['completed'])
        self.assertEqual(len(m['commands']),2)
        self.assertFalse(any('checkpoint' in f for f in r))
    def test_main(self):
        r=dry(plan(True))
        m=host.receive(r,self.dir,plan(True),{})
        self.assertTrue(m['completed'])
        self.assertEqual(len(m['commands']),1)
        self.assertFalse(any('checkpoint' in f for f in r))
    def test_no_weights(self):
        (self.dir/'weight.pt').write_bytes(b'weight')
        with self.assertRaises(ValueError):worker.collect(self.dir)
if __name__=='__main__':main(verbosity=2)
