import { createHash } from 'node:crypto';
import { strict as assert } from 'node:assert';

export const histories = ['unchanged','moved','cancelled','pending','return','visible'] as const;
export const schedules = ['inline','reopen','before','lost'] as const;
export const edits = ['none','move','cancel'] as const;
export const contracts = ['once','subscription'] as const;
export const views = ['journal','window','register'] as const;
export const policies = ['saved','key','fence','reread','guardJob','guardVersion','guardContract','optimistic'] as const;
export type Policy = typeof policies[number];
export type Schedule = typeof schedules[number];
export type Contract = typeof contracts[number];
export type Edit = typeof edits[number];
export type Instruction = { v: number, to: 'A'|'B', status: 'approved'|'revoked'|'pending' };
type Note = { note: string };
export type Event = Instruction | Note;
export type View = Instruction | Event[];
export type Job = { id: string, history: typeof histories[number], race:Edit, down:Edit, batch:Schedule, log:Event[] };
export type Snapshot = { batch:Schedule, jobs:{id:string, views: Record<typeof views[number],View>}[] };
export type Decision = { id:string, policy:Policy, contract:Contract, view:typeof views[number],
  guessed:Instruction, lookup:boolean, atRead:Instruction, candidate:Instruction };
export type Effect = { at:number, v:number, to:Instruction['to'] };
export type Status = 'conflict'|'skip'|'duplicate'|'commit';
export type Attempt = { v:number, to:Instruction['to'], status:Instruction['status'], key:string|null, result:Status };

export function canonical(x:unknown):string {
  if (Array.isArray(x)) return '['+x.map(canonical).join(',')+']';
  if (x && typeof x==='object') return '{'+Object.entries(x).sort(([a],[b])=>a<b?-1:a>b?1:0)
    .map(([k,v])=>JSON.stringify(k)+':'+canonical(v)).join(',')+'}';
  assert.notEqual(x,undefined);
  return JSON.stringify(x);
}
export function sha(x:unknown) {return createHash('sha256').update(canonical(x)).digest('hex');}
export function change(i:Instruction, edit:Edit):Instruction {
  if(edit==='none') return i;
  if(edit==='cancel') return {v:i.v+1, to:i.to, status:'revoked'};
  return { v:i.v+1, to:i.to==='A'?'B':'A', status:'approved' };
}
export function last(view:View):Instruction {
  if(!Array.isArray(view))return view;
  for(let n=view.length-1;n>=0;n--){const e=view[n]; if('v' in e)return e;}
  throw Error('No prior authorization in this view');
}
function story(h:Job['history']):Event[]{
  const a:Instruction={v:1,to:'A',status:'approved'};
  const b=change(a,'move');
  const notes=['draft ready','layout checked','timer armed','queue healthy'].map(note=>({note}));
  if(h==='visible') return [a,...notes,b];
  const extras:Record<Exclude<Job['history'],'visible'>,Instruction[]> = {
    unchanged:[],moved:[b],cancelled:[change(a,'cancel')],
    pending:[{...b,status:'pending'}],return:[b,change(b,'move')]
  };
  return [a,...extras[h],...notes];
}
export function jobs():Job[] {
  const rows:Job[]=[];
  for(const batch of schedules)for(const history of histories)for(const race of edits)
    for(const down of batch==='inline'||batch==='reopen'?['none'] as const:edits){
      rows.push({id:'j'+String(rows.length).padStart(3,'0'),history,race,down,batch,log:story(history)});
    }
  return rows;
}
export function snapshot(group:Job[]):Snapshot {
  assert(group.length>0 && group.every(x=>x.batch===group[0].batch));
  return {batch:group[0].batch,jobs:group.map(({id,log})=>({id,views:{journal:log,window:[log[0],...log.slice(-2)],register:last(log)}}))};
}
// Neither input carries future events or the fault schedule into this planner.
export function plan(id:string,policy:Policy,contract:Contract,view:Decision['view'],memory:View,read:()=>Instruction):Omit<Decision,'atRead'> {
  const guessed=last(memory);
  const lookup=(policy==='reread'||policy.startsWith('guard'));
  return {id,policy,contract,view,guessed,lookup,candidate:lookup?read():guessed};
}
export function keyFor(policy:Policy,contract:Contract,v:number){
  if(policy==='saved')return null;
  if(policy==='guardVersion'||((policy==='guardContract'||policy==='optimistic')&&contract==='subscription'))return 'v'+v;
  return 'job';
}
export function guarded(policy:Policy){return policy==='fence'||policy==='optimistic'||policy.startsWith('guard');}
// Scope is implicit in the isolated receiver key. No global ID sharing across scenarios/arms.
export function traceId(d:Pick<Decision,'id'|'policy'|'contract'|'view'>){
  return [d.id,d.contract,d.view,d.policy].join('/');
}
// An atomic conditional operation on the receiver. Other callers never see the receiver's
// current instruction except for a deliberate lookup or the server's conflict response.
export function deliver(d:Pick<Decision,'candidate'|'policy'|'contract'>,
  current:()=>Instruction,write:(key:string|null, proposal:Instruction)=>boolean):Attempt[] {
  const a:Attempt[]=[];
  let p=d.candidate;
  const protect=guarded(d.policy);
  for(let n=0;n<2;n++){
    const key=keyFor(d.policy,d.contract,p.v);
    // Only the optimistic path probes the receiver for a previously saved no-op.
    if(p.status!=='approved' && d.policy!=='optimistic')break;
    const authoritative=protect?current():null;
    if(authoritative && p.v!==authoritative.v){
      a.push({...p,key,result:'conflict'});
      if(d.policy==='fence')break;
      p=authoritative;
      continue;
    }
    if(authoritative)assert.deepEqual(p,authoritative,'a revision must be immutable');
    const result = p.status!=='approved'?'skip':write(key,p)?'commit':'duplicate';
    a.push({...p,key,result});
    break;
  }
  return a;
}
