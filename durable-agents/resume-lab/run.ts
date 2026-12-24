import {mkdirSync, readFileSync, writeFileSync, statSync, existsSync} from 'node:fs';
import { join, resolve } from 'node:path';
import { createHash } from 'node:crypto';
import { spawnSync } from 'node:child_process';
import { strict as assert } from 'node:assert';
import { gzipSync } from 'node:zlib';
import { canonical, jobs, schedules, sha, snapshot } from './protocol.ts';
import { collect, downtime, inventory, provision } from './receiver.ts';

const began=new Date().toISOString();
const out=process.argv[2]||'local/'+began.replaceAll(':','-');
assert(!existsSync(out),'choose a new output folder');
const workspace=resolve(out);
mkdirSync(workspace,{recursive:true});
const cases=jobs();
const groups=Object.fromEntries(schedules.map(s=>[s,snapshot(cases.filter(x=>x.batch===s))]));
const expected=Object.fromEntries(schedules.map(s=>[s,sha(groups[s])]));
const filehash=(p:string)=>createHash('sha256').update(readFileSync(p)).digest('hex');
const receipt={began,env:{node:process.version,platform:process.platform,arch:process.arch},
  inputs:Object.fromEntries(['PLAN.md','protocol.ts','worker.ts','receiver.ts','run.ts','package-lock.json'].map(x=>[x,filehash(x)]))};
const save=(f:string,x:unknown)=>writeFileSync(f,JSON.stringify(x,null,2)+'\n',{flag:'wx'});
save(join(workspace,'started.json'),receipt);
const receipts:Record<string,unknown>={};
const digests:string[]=[];
for(const engine of ['mastra','langgraph']){
  const dir=join(workspace,engine);
  mkdirSync(dir);
  provision(dir,cases);
  const stages=[];
  for(const [action,batch,code] of [
    ['boot','inline',0],['resume','reopen',0],['resume','before',85],['resume','lost',86],['recover','before',0],
  ] as const){
    const file=action+'-'+batch;
    const child=spawnSync(process.execPath,['--v8-pool-size=1','--no-warnings','worker.ts',engine,dir,action,batch,JSON.stringify(expected)],{
      input:action==='boot'?JSON.stringify(groups):'',timeout:90000,encoding:'utf8',maxBuffer:512*1024,
      env:{PATH:process.env.PATH,HOME:dir,LANG:'C',TZ:'UTC',TMPDIR:dir,OTEL_SDK_DISABLED:'true',LANGSMITH_TRACING:'false',
        LANGCHAIN_TRACING_V2:'false',MASTRA_TELEMETRY_DISABLED:'1',MASTRA_TELEMETRY_ENABLED:'false',
        DO_NOT_TRACK:'1',UV_THREADPOOL_SIZE:'1',TOKIO_WORKER_THREADS:'1',RAYON_NUM_THREADS:'1',NO_COLOR:'1'}});
    writeFileSync(join(dir,file+'.log'),[child.stdout,child.stderr].join(''));
    console.log(engine,action,batch,'exited',child.status);
    if(child.status!==code)console.error(child.error?.message,child.stderr?.slice(-1500));
    assert.equal(child.signal,null);
    assert.equal(child.status,code);
    const touched=action==='recover'?['before','lost'] as const:[batch];
    const found=Object.fromEntries(touched.map(s=>[s,inventory(dir,s)]));
    stages.push({action,batch,exit:child.status,inventory:found});
    for(const s of touched){
      const n=action==='recover'&&s==='lost'?2:code===85?0:1;
      assert.equal(found[s].length,n);
      for(const [k,row] of found[s].entries()){
        assert.equal(row.at,k+1); assert.equal(row.digest,expected[s]); assert.equal(row.arms,groups[s].jobs.length*48);
      }
    }
    if(code===85||code===86)downtime(dir,batch);
  }
  const log=readFileSync(join(dir,'markers.jsonl'),'utf8').trim().split('\n').map(l=>JSON.parse(l));
  assert.equal(log.filter(x=>x.name==='complete').length,4);
  const nativeDB=join(dir,'native.db');
  assert(statSync(nativeDB).size>0);
  const data=collect(dir);
  const digest=sha(data);
  digests.push(digest);
  const compressed=gzipSync(canonical(data),{level:6});
  const artifact=join(workspace,engine+'.json.gz');
  writeFileSync(artifact,compressed,{flag:'wx'});
  receipts[engine]={stages,log,digest,compressedSha256:filehash(artifact),nativeBytes:statSync(nativeDB).size,nativeSHA256:filehash(nativeDB)};
}
save(join(workspace,'receipt.json'),{...receipt,finished:new Date().toISOString(),expected,receipts});
assert.equal(digests[0],digests[1],'receiver evidence differs across engines, preserve and investigate');
console.log('Receiver records agree:',digests[0],'Evidence in',out);
