"use strict";
const $=id=>document.getElementById(id);
const frac=s=>{const [n,d=1]=String(s).split('/');return n/d};
const pct=x=>(100*x).toFixed(2)+'%';
function settings(){
 const c=Object.fromEntries(['H','B','L','h','d','durable','key','gamma'].map(k=>[k,$(k).value]));
 c.H=+c.H;c.B=+c.B;c.L=c.L==='full'?c.H:+c.L;
 c.key=c.key==='True';c.durable=c.durable==='True';c.revision=c.H/2+1;return c;
}
function render(){
 const c=settings(),[id,...scores]=grid[Object.values(c).join('|')];
 $('cell').textContent='Condition '+id+' / revision possible at tick '+c.revision;
 $('board').replaceChildren();
 scores.forEach((v,i)=>{
   const row=$('board').insertRow(),name=document.createElement('th');name.scope='row';
   name.textContent=['Deadline','First hit','Occupancy','Fast','Eager','Gate','Adaptive'][i];row.append(name);
   v.forEach((x,j)=>{const td=row.insertCell(),val=frac(x);
     td.textContent=j===3?val.toFixed(2):pct(val);td.title=x;
     if(j===0){td.className='bar';td.style.setProperty('--n',pct(val))}
     if(j===3)td.className='wide';
   });
 });
 const gain=100*(frac(scores[5][0])-frac(scores[4][0]));
 $('callout').textContent='Gate '+(gain===0?'ties eager':(gain>0?'gains ':'loses ')+Math.abs(gain).toFixed(2)+' percentage points versus eager')+' at handoff. The best possible handoff probability is '+pct(frac(scores[0][0]))+'.';
 $('status').textContent='';$('report').textContent='';
}
function analyze(c,events){
 if(!Array.isArray(events)||events.length!==c.H)throw Error('Expected '+c.H+' events');
 const h=frac(c.h),d=frac(c.d),memo=new Map();
 // Independent deadline recursion. Life here is an absolute expiry tick.
 function actions(t,b,ready,end,accepted,blocked){
   const after=(cost,r,e,k)=>t===c.H?Number(e>=t):value(t+1,b-cost,r,e,k);
   const q={wait:after(0,ready,end,accepted)};
   if(!blocked&&b>0){
     if(!ready)q.collect=after(1,true,end,accepted);
     const p=ready?.9:.5;
     if(!accepted||!c.key)q.send=p*after(1,false,t+c.L-1,true)+(1-p)*after(1,false,end,accepted);
   }
   return q;
 }
 function value(t,b,ready,end,accepted){
   const k=[t,b,ready,end,accepted].join(':');
   if(!memo.has(k)){
     const branch=(r,e,a)=>h*actions(t,b,c.durable&&r,e,a,true).wait+
       (1-h)*Math.max(...Object.values(actions(t,b,r,e,a,false)));
     const p=c.revision===t?d:0;
     memo.set(k,(1-p)*branch(ready,end,accepted)+(p?p*branch(false,0,false):0));
   }
   return memo.get(k);
 }
 let b=c.B,ready=false,end=0,locked=false,repeat=false,hit=false;
 const rows=events.map((e,i)=>{
   const t=i+1,fail=why=>{throw Error('Tick '+t+' — '+why)};
   if(!e||e.t!==t||Object.keys(e).sort().join()!=='accepted,action,blocked,revision,t'||
      !['accepted','blocked','revision'].every(k=>typeof e[k]==='boolean'))fail('check fields, order and booleans');
   if(e.revision&&(t!==c.revision||!d)||!e.revision&&t===c.revision&&d===1)fail('impossible revision');
   if(e.blocked&&!h)fail('block rate is zero');
   if(e.revision){ready=false;end=0;locked=false}
   if(e.blocked&&!c.durable)ready=false;
   const q=actions(t,b,ready,end,locked,e.blocked),a=e.action;
   if(typeof a!=='string'||!Object.hasOwn(q,a)||e.accepted&&a!=='send')fail('action or outcome is infeasible');
   if(a!=='wait'){b--;ready=a==='collect'}
   if(e.accepted){repeat=repeat||locked;locked=hit=true;end=t+c.L-1}
   const best=Math.max(...Object.values(q)),loss=best-q[a];
   return {t,a,q,loss,best:Object.keys(q).filter(k=>Math.abs(best-q[k])<1e-12),valid:t<=end};
 });
 return {rows,repeat,hit,valid:end>=c.H};
}
function inspect(){
 $('report').textContent='';
 try{
   const r=analyze(settings(),JSON.parse($('events').value));
   $('status').textContent=(r.valid?'Current':'Missing or expired')+' at handoff · ever accepted '+(r.hit?'yes':'no')+' · repeat '+(r.repeat?'yes':'no');
   $('report').textContent=r.rows.map(x=>x.t+'  '+x.a+'  →  '+(x.valid?'valid':'empty')+'    best '+x.best.join(' / ')+'    loss '+pct(x.loss)+'\n   '+Object.entries(x.q).map(([a,v])=>a+' '+pct(v)).join('   ')).join('\n\n');
 }catch(err){$('status').textContent='Cannot replay. '+err.message}
}
$('settings').onchange=render;
$('reset').onclick=()=>{HTMLFormElement.prototype.reset.call($('settings'));render()};
$('sample').onclick=()=>{$('reset').click();$('events').value=JSON.stringify(example,null,2);inspect()};
$('events').oninput=()=>{$('report').textContent='';$('status').textContent=''};
$('inspect').onclick=inspect;
$('download').onclick=()=>{
 const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(settings(),null,2)],{type:'application/json'}));
 a.download='case.json';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
};
$('sample').click();

function showRestart(){
 const row=restartCases.find(r=>r.policy===$('schedule').value&&r.protected===($('dedup').value==='on')&&r.cut===$('fault').value);
 const values=[row.accepted,row.attempts,row.commits,row.handoff?'Valid':'Expired'];
 [...$('counts').children].forEach((el,i)=>el.textContent=values[i]);
 const where=row.restart===null?'Uninterrupted. ':row.at_exit+' committed before exit. Recovered from tick '+row.restart+'. ';
 $('recovery').textContent=where+'Receipt IDs in attempt order: '+row.receipts.join(' → ')+'. '+
 (row.commits>1?'The retry created a second effect.':row.attempts>1?'The retry returned the first receipt.':'The receiver saw a single attempt.');
}
for(const id of ['fault','dedup','schedule'])$(id).onchange=showRestart;
showRestart();
