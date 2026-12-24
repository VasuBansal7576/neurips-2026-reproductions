// Run this from the wakeup directory. Only write to a fresh user-selected output root.
import {strict as assert} from 'node:assert';
import {spawnSync} from 'node:child_process';
import {readFileSync,writeFileSync,mkdirSync,existsSync,readdirSync,statSync} from 'node:fs';
import {join,resolve} from 'node:path';
import {gzipSync} from 'node:zlib';
import {cases,digest} from './matrix.ts';

assert(process.argv.length===3,'pass a new output directory');
const root=resolve(process.argv[2]);
assert(!existsSync(root),'do not reuse a study path');
const fileHash=(f:string)=>digest(readFileSync(f));
const lock=JSON.parse(readFileSync('plan.lock','utf8'));
for(const [file,h] of Object.entries(lock.sha256))assert.equal(h,fileHash(file));
const inputs=['plan.lock','PLAN.md','../package-lock.json','../package.json','matrix.ts','ledger.ts','worker.ts','study.ts','tsconfig.json','../tsconfig.json'];
const versionNames=['@mastra/core','@mastra/libsql','@langchain/langgraph','@langchain/langgraph-checkpoint-sqlite','@langchain/core','@langchain/langgraph-checkpoint','zod'];
const deps=JSON.parse(readFileSync('../package.json','utf8')).dependencies;
const versions=Object.fromEntries(versionNames.map(name=>{
  const actual=JSON.parse(readFileSync('../node_modules/'+name+'/package.json','utf8')).version;
  assert.equal(deps[name],actual);return [name,actual]
}));
const start={schema:1,began:new Date().toISOString(),node:process.version,platform:process.platform,arch:process.arch,
  versions,inputs:Object.fromEntries(inputs.map(n=>[n,fileHash(n)]))};
const save=(name:string,data:unknown)=>writeFileSync(join(root,name+'.json'),JSON.stringify(data,null,2)+'\n',{flag:'wx'});
mkdirSync(root,{recursive:true,mode:0o700});
save('started',start);
const observations:Record<string,unknown>={};
const comparison:Record<string,string>={};
const stages=['admit','interrupt','drain','rescue'];
for(const engine of ['mastra','langgraph']){
  const dir=join(root,engine);mkdirSync(dir);
  const logs=[];
  const streams:Record<string,unknown>={};
  let frozen='';
  for(const phase of stages){
    let t=performance.now();
    const run=spawnSync(process.execPath,['--v8-pool-size=1','--no-warnings','worker.ts',dir,engine,phase],{
      input:'',timeout:180000,encoding:'utf8',maxBuffer:1024*1024,
      env:{PATH:process.env.PATH,HOME:dir,TMPDIR:dir,TZ:'UTC',LANG:'C',NODE_NO_WARNINGS:'1',LANGCHAIN_TRACING_V2:'false',
           LANGSMITH_TRACING:'false',MASTRA_TELEMETRY_DISABLED:'1',MASTRA_TELEMETRY_ENABLED:'false',OTEL_SDK_DISABLED:'true',
           DO_NOT_TRACK:'1',UV_THREADPOOL_SIZE:'1',TOKIO_WORKER_THREADS:'1',RAYON_NUM_THREADS:'1',NO_COLOR:'1'}});
    const duration=Number(((performance.now()-t)/1000).toFixed(3));
    const code=phase==='interrupt'?87:0;
    writeFileSync(join(dir,phase+'.log'),[run.stdout,run.stderr].join('\n'),{flag:'wx'});
    console.log(engine,phase,'exit',run.status,'in',duration+'s');
    if(run.status!==code)console.error(run.error?.message||run.stderr?.slice(-1600));
    assert.equal(run.signal,null);assert.equal(run.status,code);
    const summary=phase==='interrupt'?null:JSON.parse(run.stdout.trim().split('\n').at(-1)!);
    if(summary){assert.equal(summary.checked,cases.length);assert.equal(summary.phase,phase);assert.equal(summary.engine,engine)}
    logs.push({phase,exit:run.status,seconds:duration,summary,
      stores:Object.fromEntries(readdirSync(dir).filter(f=>/^(workflow|application)\.db(-wal)?$/.test(f)).sort().map(f=>{
        const path=join(dir,f);return [f,{bytes:statSync(path).size,sha256:fileHash(path)}]
      }))});
    if(phase==='drain'||phase==='rescue'){
      const content=readFileSync(join(dir,phase+'.json'));
      const hash=digest(content);
      if(phase==='drain')frozen=hash;else assert.equal(fileHash(join(dir,'drain.json')),frozen);
      const output=gzipSync(content,{level:6});
      writeFileSync(join(root,engine+'-'+phase+'.json.gz'),output,{flag:'wx'});
      streams[phase]={bytes:content.length,sha256:hash,gzip_sha256:digest(output)};
      if(engine==='mastra')comparison[phase]=hash;else if(comparison[phase]!==hash)console.log('Runtime difference, inspect paired ledgers.');
    }
    save(engine+'-'+phase+'-receipt',{logs,streams});
  }
  observations[engine]={stages:logs,streams}
}
for(const [file,h] of Object.entries(start.inputs))assert.equal(h,fileHash(file));
save('receipt',{...start,observations,ended:new Date().toISOString()});
