import { strict as assert } from 'node:assert';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { Socket } from 'node:net';
import { dispatch, mark } from './receiver.ts';
import { schedules, sha } from './protocol.ts';
import type { Schedule, Snapshot } from './protocol.ts';

// All experiments run locally. Fail closed if a JS library tries to use the network.
globalThis.fetch=async()=>{throw Error('the study is offline');};
Socket.prototype.connect=function():never {throw Error('outbound socket blocked');};

const [engine,root,action,subject,manifest]=process.argv.slice(2);
assert(['mastra','langgraph'].includes(engine));
assert(['boot','resume','recover'].includes(action));
const boot=action==='boot';
const initial: Record<Schedule,Snapshot>=boot ? JSON.parse(readFileSync(0,'utf8')) : {};
const expected:Record<Schedule,string>=JSON.parse(manifest);
const runId=(batch:Schedule)=>'report-v1-'+batch;
const first=subject as Schedule;
const pending:Schedule[]=action==='recover'?['before','lost']:[first];
if (boot) assert.deepEqual(Object.keys(initial),[...schedules]);
if (!boot) assert.equal(Object.keys(initial).length,0);
const submit=(payload:string)=>{
  const parsed=JSON.parse(payload) as Snapshot;
  assert(pending.includes(parsed.batch));
  return dispatch(root,parsed,action==='recover'?'recover':'try',expected[parsed.batch]);
};
type Summary = ReturnType<typeof submit>;
function done(batch:Schedule,summary:Summary){
  assert.equal(summary.digest,expected[batch]); assert.equal(summary.batch,batch);
  assert.equal(summary.rows,batch==='before'||batch==='lost'?2592:864);
  mark(root,'complete',batch,{digest:summary.digest,rows:summary.rows});
}

async function mastraRunner(){
  const { Mastra }=await import('@mastra/core/mastra');
  const { createStep,createWorkflow }=await import('@mastra/core/workflows');
  const { LibSQLStore }=await import('@mastra/libsql');
  const { z }=await import('zod');
  const payload=z.object({payload:z.string()});
  const output=z.object({batch:z.enum(schedules),digest:z.string(),rows:z.number()});
  const gate=createStep({id:'gate',inputSchema:payload,outputSchema:payload,
    resumeSchema:z.object({wake:z.literal(true)}),suspendSchema:z.object({digest:z.string()}),
    execute:async({inputData, resumeData, suspend})=>{
      if(!resumeData?.wake)return suspend({digest:sha(JSON.parse(inputData.payload))});
      return inputData;
    }});
  const send=createStep({id:'dispatch',inputSchema:payload,outputSchema:output,
    execute:async({inputData})=>submit(inputData.payload)});
  const report=createWorkflow({id:'report',inputSchema:payload,outputSchema:output,
    options:{autoRestartActiveRuns:false,shouldPersistSnapshot:()=>true}})
    .then(gate).then(send).commit();
  const storage=new LibSQLStore({id:'state',url:'file:'+join(root,'native.db')});
  const mastra=new Mastra({storage,workflows:{report},logger:false});
  const wf=mastra.getWorkflow('report');
  await storage.init();
  try {
    if(boot)for(const batch of schedules){
      const run=await wf.createRun({runId:runId(batch)});
      const paused=await run.start({inputData:{payload:JSON.stringify(initial[batch])}});
      assert.equal(paused.status,'suspended');
      if(paused.status==='suspended')assert.deepEqual(paused.suspended,[['gate']]);
      const state=await wf.getWorkflowRunById(runId(batch));
      assert.equal(state?.status,'suspended');
      mark(root,'paused',batch,{digest:sha(initial[batch])});
    }
    for(const batch of pending){
      const previous=await wf.getWorkflowRunById(runId(batch));
      assert(previous);
      const run=await wf.createRun({runId:runId(batch)});
      const recover=action==='recover';
      assert.equal(previous.status,recover?'running':'suspended');
      mark(root,'open',batch,{status:previous.status,method:recover?'restart':'resume'});
      const result=recover?await run.restart():await run.resume({step:gate,resumeData:{wake:true as const}});
      if(result.status!=='success') throw Error('Mastra '+batch+' '+result.status+' '+('error' in result?String(result.error):''));
      assert.equal((await wf.getWorkflowRunById(runId(batch)))?.status,'success');
      done(batch,result.result);
    }
  }finally{await storage.close();}
}

async function langgraphRunner(){
  const { Annotation, Command, END, interrupt, START, StateGraph }=await import('@langchain/langgraph');
  const { SqliteSaver }=await import('@langchain/langgraph-checkpoint-sqlite');
  const saver=SqliteSaver.fromConnString(join(root,'native.db'));
  const S=Annotation.Root({payload:Annotation<string>(),awake:Annotation<boolean>(),summary:Annotation<Summary>()});
  const graph=new StateGraph(S)
    .addNode('gate',(s:typeof S.State)=>{
      const resumed=interrupt({digest:sha(JSON.parse(s.payload))});
      assert.equal(resumed.wake,true); return {awake:true};
    })
    .addNode('dispatch',(s:typeof S.State)=>{
      assert.equal(s.awake,true); return {summary:submit(s.payload)};
    }).addEdge(START,'gate').addEdge('gate','dispatch').addEdge('dispatch',END)
    .compile({checkpointer:saver});
  const config=(batch:Schedule)=>({configurable:{thread_id:runId(batch)},durability:'sync' as const});
  try{
    if(boot)for(const batch of schedules){
      const state=await graph.invoke({payload:JSON.stringify(initial[batch])},config(batch));
      assert("__interrupt__" in state && Array.isArray(state.__interrupt__) && state.__interrupt__.length===1);
      const suspended=await graph.getState(config(batch));
      assert.deepEqual(suspended.next,['gate']);
      assert.equal(sha(JSON.parse(suspended.values.payload)),expected[batch]);
      mark(root,'paused',batch,{digest:sha(initial[batch])});
    }
    for(const batch of pending){
      const recover=action==='recover';
      const previous=await graph.getState(config(batch));
      assert.deepEqual(previous.next,recover?['dispatch']:['gate']);
      assert.equal(sha(JSON.parse(previous.values.payload)),expected[batch]);
      mark(root,'open',batch,{status:previous.next[0],method:recover?'invoke(null)':'Command(resume)'});
      const result=await graph.invoke(recover?null:new Command({resume:{wake:true}}),config(batch));
      assert.deepEqual((await graph.getState(config(batch))).next,[]);
      done(batch,result.summary);
    }
  }finally{saver.db.close();}
}
if(engine==='mastra')await mastraRunner();else await langgraphRunner();
