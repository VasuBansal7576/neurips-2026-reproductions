import { readFileSync } from 'node:fs';
import { strict as assert } from 'node:assert';
import { join } from 'node:path';
import { createHash } from 'node:crypto';
import { gunzipSync } from 'node:zlib';
import { contracts, jobs, policies, schedules, sha, snapshot, views } from './protocol.ts';
import type { Effect, Job, Contract } from './protocol.ts';

export function due(j:Job,contract:Contract,external:{why:string,value:{v:number,to:'A'|'B',status:string}}[]) {
  const out:Effect[]=[];
  const opportunities=external.filter(x=>x.why==='race'||(x.why==='down'&&j.batch==='lost'));
  for(const [i,{value}] of opportunities.entries()){
    if(value.status!=='approved'||out.some(e=>contract==='once'||e.v===value.v))continue;
    out.push({at:i+1,v:value.v,to:value.to});
  }
  return out;
}
export function inspect(dir:string){
  const receipt=JSON.parse(readFileSync(join(dir,'receipt.json'),'utf8'));
  const evidence:Buffer[]=[];
  for(const runtime of ['langgraph','mastra']){
    const rec=receipt.receipts[runtime];
    const zip=readFileSync(join(dir,runtime+'.json.gz'));
    assert.equal(createHash('sha256').update(zip).digest('hex'),rec.compressedSha256);
    const raw=gunzipSync(zip);
    assert.equal(createHash('sha256').update(raw).digest('hex'),rec.digest);
    evidence.push(raw);
    assert.deepEqual(rec.stages.map((x:{exit:number})=>x.exit),[0,0,85,86,0]);
  }
  assert(evidence[0].equals(evidence[1]));
  const data=JSON.parse(evidence[0].toString('utf8'));
  const rows=jobs();
  for(const s of schedules) assert.equal(sha(snapshot(rows.filter(x=>x.batch===s))),receipt.expected[s]);
  assert.equal(data.cases.length,rows.length);
  assert.equal(Object.keys(data.arms).length,rows.length*48);
  const totals:Record<string,number>=Object.fromEntries(policies.map(p=>[p,0]));
  for(const [i,j] of rows.entries()){
    const observed=data.cases[i];
    for(const [k,v] of Object.entries(j))assert.deepEqual(observed[k],v);
    for(const c of contracts)for(const v of views)for(const p of policies){
      const key=[j.id,c,v,p].join('/');
      const effects=data.arms[key].effects;
      if(sha(effects)===sha(due(j,c,observed.external)))totals[p]++;
    }
  }
  return totals;
}
const dir=process.argv[2]||'evidence';
const result=inspect(dir);
const reference=JSON.parse(readFileSync('evidence/summary.json','utf8'));
for(const p of policies)assert.equal(result[p],reference.counts[p].exact);
console.log('Native receipts and exact delivery counts agree.',result);
