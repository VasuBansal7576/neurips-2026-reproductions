import { DatabaseSync } from 'node:sqlite';
import { strict as assert } from 'node:assert';
import { join } from 'node:path';
import { appendFileSync } from 'node:fs';
import { change, contracts, deliver, jobs, last, plan, policies, sha, snapshot, traceId, views } from './protocol.ts';
import type { Decision, Instruction, Job, Schedule, Snapshot } from './protocol.ts';

export function mark(root:string,name:string,batch:Schedule,detail:object={}) {
  appendFileSync(join(root,'markers.jsonl'),JSON.stringify({name,batch,...detail})+'\n',{flush:true});
}
export function dbAt(root:string){
  const db=new DatabaseSync(join(root,'receiver.db'));
  db.exec('PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON;');
  return db;
}
export function provision(root:string,all:Job[]=jobs()){
  const db=dbAt(root);
  db.exec(`
  BEGIN IMMEDIATE;
  CREATE TABLE inbox (id TEXT PRIMARY KEY,batch TEXT NOT NULL,race TEXT NOT NULL,down TEXT NOT NULL,now TEXT NOT NULL);
  CREATE TABLE attempts (arm TEXT NOT NULL, at INTEGER NOT NULL, body TEXT NOT NULL, PRIMARY KEY(arm,at));
  CREATE TABLE events (id TEXT REFERENCES inbox,position INTEGER,reason TEXT,instruction TEXT,PRIMARY KEY(id,position));
  CREATE TABLE effects (arm TEXT NOT NULL, at INTEGER NOT NULL, idem TEXT, revision INTEGER NOT NULL, recipient TEXT NOT NULL,
    UNIQUE(arm,idem),PRIMARY KEY(arm,at));
  CREATE TABLE batches (batch TEXT, at INTEGER, digest TEXT, PRIMARY KEY(batch,at));
  `);
  const add=db.prepare('INSERT INTO inbox VALUES(?,?,?,?,?)');
  const log=db.prepare("INSERT INTO events VALUES(?,0,'initial',?)");
  for(const j of all){
    const now=JSON.stringify(last(j.log));
    add.run(j.id,j.batch,j.race,j.down,now);
    log.run(j.id,now);
  }
  db.exec('COMMIT'); db.close();
}
export function revise(db:DatabaseSync,batch:Schedule,reason:'race'|'down'){
  // Race occurs after planning but before actual delivery. Down is a separate transaction
  // between two child processes. Only this fixture driver knows future events.
  const patch=db.prepare('UPDATE inbox SET now=? WHERE id=?');
  const log=db.prepare("INSERT INTO events SELECT ?,COALESCE(MAX(position),0)+1,?,? FROM events WHERE id=?");
  for(const row of db.prepare('SELECT * FROM inbox WHERE batch=? ORDER BY id').all(batch)){
    const id=String(row.id);
    const instruction=change(JSON.parse(String(row.now)),row[reason] as Job['race']);
    const saved=JSON.stringify(instruction);
    patch.run(saved,id); log.run(id,reason,saved,id);
  }
}
export function downtime(root:string,batch:Schedule){
  const db=dbAt(root);
  db.exec('BEGIN IMMEDIATE'); revise(db,batch,'down'); db.exec('COMMIT'); db.close();
  mark(root,'whileDown',batch);
}
export function dispatch(root:string, input:Snapshot, phase:'try'|'recover', expected:string){
  const {batch}=input;
  const digest=sha(input);
  assert.equal(digest,expected,'native replay payload changed');
  mark(root,'entered',batch,{phase,digest});
  const db=dbAt(root);
  const query=db.prepare('SELECT now FROM inbox WHERE id=?');
  const read=(id:string):Instruction=>JSON.parse(String(query.get(id)!.now));
  const decisions: Decision[]=[];
  for(const job of input.jobs){
    // The inspector records what was true at the start even for policies without access.
    const atRead=read(job.id);
    for(const contract of contracts)for(const view of views)for(const policy of policies){
      const decision=plan(job.id,policy,contract,view,job.views[view],()=>read(job.id));
      decisions.push({...decision,atRead});
    }
  }
  mark(root,'planned',batch,{phase,count:decisions.length,digest:sha(decisions)});
  if(batch==='before'&&phase==='try'){
    mark(root,'exitBeforeCommit',batch);
    process.exit(85);
  }
  const at=(batch==='lost'&&phase==='recover')?2:1;
  if(at===1){
    db.exec('BEGIN IMMEDIATE'); revise(db,batch,'race'); db.exec('COMMIT');
  }
  // This file is separate from the runtime's checkpoint store.
  db.exec('BEGIN IMMEDIATE');
  const attempt=db.prepare('INSERT INTO attempts VALUES(?,?,?)');
  const accept=db.prepare(`INSERT INTO effects(arm,at,idem,revision,recipient)
    VALUES(?,?,?,?,?) ON CONFLICT(arm,idem) DO NOTHING`);
  db.prepare('INSERT INTO batches VALUES(?,?,?)').run(batch,at,digest);
  for(const d of decisions){
    const arm=traceId(d);
    const now=()=>read(d.id);
    const requests=deliver(d,now,(k,p)=>accept.run(arm,at,k,p.v,p.to).changes===1);
    const body={at,atRead:d.atRead,guess:d.guessed,lookup:d.lookup,proposal:d.candidate,atCommit:now(),requests};
    attempt.run(arm,at,JSON.stringify(body));
  }
  db.exec('COMMIT');
  mark(root,'committed',batch,{at,digest,rows:decisions.length});
  if(batch==='lost'&&phase==='try'){
    mark(root,'exitAfterCommit',batch);
    process.exit(86);
  }
  db.close();
  mark(root,'returned',batch,{at});
  return {batch,digest,rows:decisions.length};
}
export function inventory(root:string,batch:Schedule) {
  const db=dbAt(root);
  const res=db.prepare(`SELECT b.at,b.digest,COUNT(DISTINCT a.arm) AS arms,COUNT(e.recipient) AS effects
    FROM batches b JOIN inbox i ON b.batch=i.batch
    JOIN attempts a ON substr(a.arm,1,4)=i.id AND a.at=b.at
    LEFT JOIN effects e ON a.arm=e.arm AND a.at=e.at
    WHERE b.batch=? GROUP BY b.at,b.digest ORDER BY b.at`).all(batch);
  db.close();return res;
}
export function collect(root:string){
  const db=dbAt(root);
  assert.equal(db.prepare('PRAGMA integrity_check').get()!.integrity_check,'ok');
  const timelines=jobs();
  const edits=db.prepare('SELECT position,reason,instruction FROM events WHERE id=? ORDER BY position');
  const arms:{[k:string]:{calls:unknown[],effects:unknown[]}}={};
  for(const row of db.prepare('SELECT * FROM attempts ORDER BY arm,at').all()){
    (arms[String(row.arm)]??={calls:[],effects:[]}).calls.push(JSON.parse(String(row.body)));
  }
  for(const e of db.prepare('SELECT * FROM effects ORDER BY arm,at').all()){
    arms[String(e.arm)].effects.push({at:e.at,v:e.revision,to:e.recipient});
  }
  const cases=timelines.map(j=>({...j,views:snapshot([j]).jobs[0].views,
    external:edits.all(j.id).map(e=>({why:e.reason,value:JSON.parse(String(e.instruction))}))}));
  db.close();return {cases,arms};
}
