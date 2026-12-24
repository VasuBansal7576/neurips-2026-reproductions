import {DatabaseSync} from 'node:sqlite';
import {strict as assert} from 'node:assert';
import {join} from 'node:path';
import {cases,cell,verifyToken} from './matrix.ts';
import type {Gap,Cell,Token,Result,Value} from './matrix.ts';

type Current={v:number,goal:Value,dirty:number};
type Action='admit'|'read'|'edit-G'|'edit-S'|'edit-P'|'suspend'|'park'|'eligible'|'claim'|'recover'|'resume'|'receive'|'done'|'rescan'|'check'|'manual'|'verify';
export class Ledger{
  db:DatabaseSync;
  phase:string;
  constructor(home:string,phase:string){
    this.phase=phase;
    this.db=new DatabaseSync(join(home,'application.db'));
    this.db.exec('PRAGMA journal_mode=WAL; PRAGMA synchronous=FULL; PRAGMA foreign_keys=ON;');
    if(phase==='admit'){
      this.db.exec('CREATE TABLE instruction(id TEXT PRIMARY KEY,v INTEGER,goal TEXT,dirty INTEGER CHECK(dirty IN (0,1)));'+
        'CREATE TABLE audit(n INTEGER PRIMARY KEY,id TEXT REFERENCES instruction,phase TEXT,action TEXT,rev INTEGER,goal TEXT,dirty INTEGER,detail TEXT);'+
        'CREATE INDEX by_job ON audit(id,n);'+
        'CREATE TABLE deliveries(id TEXT PRIMARY KEY REFERENCES instruction,rev INTEGER,recipient TEXT,phase TEXT);');
      this.tx(()=>{for(const c of cases){
        this.db.prepare("INSERT INTO instruction VALUES (?,1,'pending',1)").run(c.id);
        this.log(c.id,'admit');
      }});
    }
  }
  close(){this.db.close()}
  tx<T>(body:()=>T){
    this.db.exec('BEGIN IMMEDIATE');
    try{const r=body();this.db.exec('COMMIT');return r}
    catch(e){this.db.exec('ROLLBACK');throw e}
  }
  actual(id:string){
    const state=this.db.prepare('SELECT v,goal,dirty FROM instruction WHERE id=?').get(id);
    assert(state);return state as Current;
  }
  // This read belongs to the test recorder. The dispatcher asks only for dirty.
  log(id:string,action:Action,detail=''){
    const s=this.actual(id);
    this.db.prepare('INSERT INTO audit VALUES (NULL,?,?,?,?,?,?,?)').run(id,this.phase,action,s.v,s.goal,s.dirty,detail);
  }
  clear(id:string){assert.equal(this.db.prepare('UPDATE instruction SET dirty=0 WHERE id=?').run(id).changes,1)}
  read(id:string):Token{
    assert.equal(this.phase,'admit');
    return this.tx(()=>{
      if(cell(id).method==='clear-first')this.clear(id);
      const s=this.actual(id);assert.equal(s.goal,'pending');
      this.log(id,'read');return {job:id,seen:s.v}
    });
  }
  // Each edit commits independently of the native workflow checkpoint.
  edit(id:string,at:Gap){
    assert.equal(this.phase,at==='P'?'interrupt':'admit');
    for(const [gap,value] of cell(id).edits)if(gap===at)this.tx(()=>{
      this.db.prepare('UPDATE instruction SET v=v+1,goal=?,dirty=1 WHERE id=?').run(value,id);
      this.log(id,('edit-'+at) as Action);
    });
  }
  park(t:Token){
    const id=t.job;
    const method=cell(id).method;
    this.log(id,'suspend',String(t.seen)); // native state was read back
    this.edit(id,'S');
    this.tx(()=>{
      if(method.startsWith('blind-'))this.clear(id);
      if(method.startsWith('revision-'))this.db.prepare('UPDATE instruction SET dirty=0 WHERE id=? AND v=?').run(id,t.seen);
      // clear-first did this in the read transaction. poll-all ignores the bit.
      this.log(id,'park');
    });
  }
  eligible(c:Cell,waiting:boolean){
    if(!waiting)return false;
    if(c.method==='poll-all')return true;
    return this.db.prepare('SELECT dirty FROM instruction WHERE id=?').get(c.id)?.dirty===1
  }
  claim(c:Cell){
    if(c.method.endsWith('-early'))this.clear(c.id);
    this.log(c.id,'claim')
  }
  interrupt(){
    assert.equal(this.phase,'interrupt');
    for(const c of cases)this.edit(c.id,'P');
    this.tx(()=>{
      for(const c of cases)if(c.restart==='stop'){
        const wanted=this.eligible(c,true);
        this.log(c.id,'eligible',String(wanted));
        if(wanted)this.claim(c);
      }
    });
  }
  receive(t:Token):Result{
    const id=t.job;verifyToken(t,id);
    assert(['drain','rescue'].includes(this.phase));
    return this.tx(()=>{
      const {v,goal}=this.actual(id);
      let effect='none';
      if(goal==='A'||goal==='B'){
        const write=this.db.prepare('INSERT OR IGNORE INTO deliveries VALUES (?,?,?,?)').run(id,v,goal,this.phase);
        effect=write.changes===1?goal:'duplicate';
      }
      this.log(id,'receive',effect);
      return {job:id,v,effect}
    });
  }
  done(out:Result){
    this.tx(()=>{
      this.clear(out.job);
      this.log(out.job,'done',out.effect)
    });
  }
  export(){
    return cases.map(c=>{
      const log=this.db.prepare('SELECT phase,action,rev,goal,dirty,detail FROM audit WHERE id=? ORDER BY n').all(c.id);
      const effects=this.db.prepare('SELECT phase,rev,recipient FROM deliveries WHERE id=?').all(c.id);
      return {...c,log,effects}
    });
  }
}
