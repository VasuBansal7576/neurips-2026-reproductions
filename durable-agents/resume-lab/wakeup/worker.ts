import {strict as assert} from 'node:assert';
import {writeFileSync} from 'node:fs';
import {Socket} from 'node:net';
import {join} from 'node:path';
import {cases,verifyToken} from './matrix.ts';
import type {Token,Result} from './matrix.ts';
import {Ledger} from './ledger.ts';

globalThis.fetch=async()=>{throw Error('local test only')};
Socket.prototype.connect=function():never{throw Error('local test only')};
const [home,engine,phase]=process.argv.slice(2);
assert(['mastra','langgraph'].includes(engine));
assert(['admit','interrupt','drain','rescue'].includes(phase));
const db=new Ledger(home,phase);

type NativeState={waiting:boolean,token:Token};
type Runtime={
  start:(id:string)=>Promise<void>,
  inspect:(id:string)=>Promise<NativeState>,
  resume:(id:string)=>Promise<Result>,
  close:()=>Promise<void>
};
async function mastra():Promise<Runtime>{
  const {Mastra}=await import('@mastra/core/mastra');
  const {createStep,createWorkflow}=await import('@mastra/core/workflows');
  const {LibSQLStore}=await import('@mastra/libsql');
  const {z}=await import('zod');
  const start=z.object({job:z.string()});
  const token=z.object({job:z.string(),seen:z.number()});
  const effect=z.object({job:z.string(),v:z.number(),effect:z.string()});
  const observed=createStep({id:'read',inputSchema:start,outputSchema:token,
    execute:async({inputData})=>db.read(inputData.job)});
  const gate=createStep({id:'gate',inputSchema:token,outputSchema:token,
    resumeSchema:z.object({wake:z.literal(true)}),suspendSchema:token,
    execute:async({inputData,resumeData,suspend})=>{
      if(resumeData?.wake)return inputData;
      db.edit(inputData.job,'G');
      return suspend(inputData)
    }});
  const write=createStep({id:'receive',inputSchema:token,outputSchema:effect,
    execute:async({inputData})=>db.receive(inputData)});
  const close=createWorkflow({id:'close',inputSchema:start,outputSchema:effect,
    options:{autoRestartActiveRuns:false,shouldPersistSnapshot:()=>true}})
    .then(observed).then(gate).then(write).commit();
  const storage=new LibSQLStore({id:'local',url:'file:'+join(home,'workflow.db')});
  const m=new Mastra({storage,workflows:{close},logger:false});
  const wf=m.getWorkflow('close');
  await storage.init();
  return {
    start:async(id)=>{
      const run=await wf.createRun({runId:id});
      const r=await run.start({inputData:{job:id}});
      if(r.status!=='suspended')throw Error('expected suspension '+r.status);
      assert.deepEqual(r.suspended,[['gate']]);
    },
    inspect:async(id)=>{
      const s=await wf.getWorkflowRunById(id);
      assert(s&&s.runId===id&&['suspended','success'].includes(s.status));
      const first=s.steps?.read;
      assert(first&&!Array.isArray(first)&&first.status==='success');
      const t=token.parse(first.output);
      if(s.status==='suspended'){
        const paused=s.steps?.gate;
        assert(paused&&!Array.isArray(paused)&&paused.status==='suspended');
        assert.deepEqual(paused.suspendPayload,t);
      }
      return {waiting:s.status==='suspended',token:t}
    },
    resume:async(id)=>{
      const run=await wf.createRun({runId:id});
      const r=await run.resume({step:gate,resumeData:{wake:true as const}});
      if(r.status!=='success')throw Error('resume failed '+r.status);
      return r.result
    },
    close:async()=>storage.close()
  }
}
async function langgraph():Promise<Runtime>{
  const {Annotation,Command,END,interrupt,START,StateGraph}=await import('@langchain/langgraph');
  const {SqliteSaver}=await import('@langchain/langgraph-checkpoint-sqlite');
  const saver=SqliteSaver.fromConnString(join(home,'workflow.db'));
  const S=Annotation.Root({job:Annotation<string>(),token:Annotation<Token>(),awake:Annotation<boolean>(),out:Annotation<Result>()});
  const graph=new StateGraph(S)
    .addNode('read',(s:typeof S.State)=>({token:db.read(s.job)}))
    .addNode('gate',(s:typeof S.State)=>{
       // LangGraph re-enters this node on resume. The editor runs only at the specified test gap.
       if(phase==='admit')db.edit(s.job,'G');
       const answer=interrupt(s.token);
       assert.equal(answer.wake,true);return {awake:true}
    })
    .addNode('receive',(s:typeof S.State)=>{assert.equal(s.awake,true);return {out:db.receive(s.token)}})
    .addEdge(START,'read').addEdge('read','gate').addEdge('gate','receive').addEdge('receive',END)
    .compile({checkpointer:saver});
  const config=(id:string)=>({configurable:{thread_id:id},durability:'sync' as const});
  return {
    start:async(id)=>{
      const r=await graph.invoke({job:id},config(id));
      assert('__interrupt__' in r&&Array.isArray(r.__interrupt__)&&r.__interrupt__.length===1);
      assert.deepEqual(r.__interrupt__[0].value,{job:id,seen:1})
    },
    inspect:async(id)=>{
      const s=await graph.getState(config(id));
      assert.equal(s.values.job,id);
      const waiting=!!s.next.length;
      if(waiting){
        assert.deepEqual(s.next,['gate']);
        assert.equal(s.tasks.length,1);
        assert.deepEqual(s.tasks[0].interrupts[0]?.value,s.values.token);
      }else assert(s.values.out&&s.values.out.job===id);
      return {waiting,token:s.values.token}
    },
    resume:async(id)=>{
      const r=await graph.invoke(new Command({resume:{wake:true}}),config(id));
      return r.out
    },
    close:async()=>{saver.db.close()}
  }
}

async function run(api:Runtime){
  const inspect=async(id:string)=>{
    const state=await api.inspect(id);
    verifyToken(state.token,id);return state
  };
  if(phase==='admit'){
    for(const c of cases){
      await api.start(c.id);
      const state=await inspect(c.id);
      assert(state.waiting);db.park(state.token);
    }
    return
  }
  // Inspect the entire cohort in the new process before any resume.
  const pending=new Set<string>();
  for(const c of cases){
    const {waiting,token}=await inspect(c.id);
    if(phase==='drain')assert(waiting);
    db.log(c.id,phase==='drain'?'recover':'check',(waiting?'waiting':'done')+'/'+token.seen);
    if(waiting)pending.add(c.id);
  }
  for(const c of cases){
    const id=c.id;
    if(!pending.has(id))continue;
    if(phase==='drain'){
      const selected=db.tx(()=>{
        const accept=db.eligible(c,true);
        db.log(id,'eligible',String(accept));
        if(accept)db.claim(c);
        return accept
      });
      if(!selected)continue
    }
    db.log(id,phase==='drain'?'resume':'manual');
    const out=await api.resume(id);
    assert.equal(out.job,id);
    assert.equal((await inspect(id)).waiting,false);
    db.done(out);
  }
  for(const c of cases){
    const {waiting}=await inspect(c.id);
    assert(!db.eligible(c,waiting));
    if(phase==='rescue')assert(!waiting);
    db.log(c.id,phase==='drain'?'rescan':'verify',waiting?'waiting':'done');
  }
}
if(phase==='interrupt'){
  db.interrupt();
  // Only this dedicated child exits. Its committed work queue is all the next dispatcher sees.
  process.exit(87);
}
const api=await (engine==='mastra'?mastra():langgraph());
try{
  await run(api);
  if(phase==='drain'||phase==='rescue'){
    writeFileSync(join(home,phase+'.json'),JSON.stringify(db.export())+'\n',{flag:'wx'});
  }
  console.log(JSON.stringify({phase,engine,checked:cases.length,peakKiB:process.resourceUsage().maxRSS}));
}finally{
  try{await api.close()}finally{db.close()}
}
