import test from 'node:test';
import { strict as assert } from 'node:assert';
import { change, deliver, keyFor, jobs, last, plan, snapshot, sha, canonical } from './protocol.ts';
import type { Instruction, Policy, Contract } from './protocol.ts';
import { mkdtempSync, rmSync } from 'node:fs';
import { join } from 'node:path';
import { tmpdir } from 'node:os';
import { provision, dbAt, dispatch, downtime, inventory } from './receiver.ts';

const a:Instruction={v:1,to:'A',status:'approved'};
const b=change(a,'move');
const c=change(b,'move');
const stop=change(a,'cancel');
function sink(policy:Policy,contract:Contract='once'){
  const writes:string[]=[];
  const keys=new Set<string>();
  function send(candidate:Instruction,...states:Instruction[]){
    return deliver({candidate,policy,contract},()=>states.shift()!, (key,p)=>{
      if(key && keys.has(key))return false;
      if(key)keys.add(key);
      writes.push(p.to+p.v);
      return true;
    });
  }
  return {send,writes};
}

test('144 unique fixtures, disjoint groups, planned masks',()=>{
  const all=jobs();
  assert.equal(new Set(all.map(x=>x.id)).size,144);
  assert.throws(()=>snapshot(all));
  assert.throws(()=>last([]));
  const saved=snapshot([all.find(j=>j.history==='return')!]).jobs[0].views;
  assert.deepEqual(last(saved.window),a);
  assert.deepEqual(last(saved.journal),c);
  assert.deepEqual(last(saved.register),c);
  assert.equal(sha({b:2,a:1}),sha({a:1,b:2}));
  assert.throws(()=>canonical({missing:undefined}));
});
test('a memory-only caller receives no implicit lookup',()=>{
  const fail=()=>{throw Error('unexpected current instruction');};
  for(const p of ['saved','key','fence','optimistic'] as const)
    assert.deepEqual(plan('j000',p,'once','window',[a],fail).candidate,a);
  assert.throws(()=>plan('j000','guardContract','once','window',[a],fail),/unexpected/);
});
test('a settled denial never sends',()=>{
  for(const policy of ['guardContract','optimistic','guardJob','fence'] as const){
    const receiver=sink(policy);
    receiver.send(a,stop,stop);
    receiver.send(stop,stop);
    assert.deepEqual(receiver.writes,[]);
  }
});
test('ABA compares the revision, not only the route',()=>{
  const receiver=sink('optimistic','subscription');
  assert.deepEqual(receiver.send(a,c,c).map(x=>x.result),['conflict','commit']);
  assert.deepEqual(receiver.writes,['A3']);
});
test('a job key suppresses the second legitimate revision while a version key repeats a one-shot',()=>{
  const j=sink('guardJob','subscription'), v=sink('guardVersion','once');
  for(const t of [j,v]){t.send(a,a);t.send(b,b);}
  assert.deepEqual(j.writes,['A1']);
  assert.deepEqual(v.writes,['A1','B2']);
  assert.equal(keyFor('guardContract','once',2),'job');
  assert.equal(keyFor('guardContract','subscription',2),'v2');
});
test('the receiver checks a no-op to catch a late approval',()=>{
  const receiver=sink('optimistic');
  receiver.send(stop,c,c);
  assert.deepEqual(receiver.writes,['A3']);
  assert.deepEqual(sink('guardContract').send(stop,c),[]);
});
test('two concurrent revisions exhaust the retry budget without a stale write',()=>{
  const receiver=sink('optimistic');
  const statuses=receiver.send(a,b,c).map(x=>x.result);
  assert.deepEqual(statuses,['conflict','conflict']);
  assert.deepEqual(receiver.writes,[]);
  // A new wake-up is necessary. It succeeds after the input stabilizes.
  receiver.send(c,c);
  assert.deepEqual(receiver.writes,['A3']);
});
test('mutable contents under the same revision fail closed',()=>{
  const r=sink('optimistic');
  assert.throws(()=>r.send(a,{...a,to:'B'}),/immutable/);
  assert.deepEqual(r.writes,[]);
});
test('receipt, replay and cross-job isolation use actual SQLite uniqueness',()=>{
  const dir=mkdtempSync(join(tmpdir(),'resume-test-'));
  try{
    const sample=jobs().filter(j=>j.batch==='inline'&&j.race==='none'&&['unchanged','visible'].includes(j.history));
    provision(dir,sample);
    const input=snapshot(sample);
    assert.throws(()=>dispatch(dir,input,'try','wrong'),/payload changed/);
    assert.equal(inventory(dir,'inline').length,0);
    dispatch(dir,input,'try',sha(input));
    const db=dbAt(dir);
    const effect=db.prepare("SELECT recipient FROM effects WHERE arm LIKE '%/once/journal/optimistic' ORDER BY arm");
    assert.deepEqual(effect.all().map(x=>x.recipient),['A','B']);
    const arm='probe/once/register/key';
    const insert=db.prepare('INSERT INTO effects VALUES(?,?,?,?,?)');
    insert.run(arm,1,'job',1,'A');
    assert.throws(()=>insert.run(arm,2,'job',2,'B'),/UNIQUE/);
    db.close();
    downtime(dir,'inline');
    assert.equal(inventory(dir,'inline').length,1);
  }finally{rmSync(dir,{recursive:true,force:true});}
});
