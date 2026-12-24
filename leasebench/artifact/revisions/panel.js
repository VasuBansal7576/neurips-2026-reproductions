(()=>{
const el=id=>document.getElementById(id);
const route=n=>['–','A','B'][n];
const presets={overwrite:['version','before','new_first'],missing:['slot','after','old_first'],masked:['version','before','old_first']};
function add(parent,tag,content,style=''){
 const child=document.createElement(tag);child.className=style;child.textContent=content;parent.append(child);return child;
}
function draw(){
 const mode=el('mode').value,cut=el('cut').value;
 if(cut==='none')el('order').value='unchanged';
 el('order').disabled=cut==='none';
 const order=el('order').value;
 const changed=order!=='unchanged';
 el('story').textContent=cut==='none'?'Control run. One request for A, with no outage or edit.':
 ('The process stops '+(cut==='after'?'after A commits but before its reply. ':'before writing A. ')+
 (changed?'The user changes the report destination from A to B. '+(order==='new_first'?'B arrives before the retry of A.':'The retry of A arrives before B.'):'The instruction stays at A. The job resumes.'));
 for(const b of document.querySelectorAll('[data-preset]'))b.setAttribute('aria-pressed',presets[b.dataset.preset].join() === [mode,cut,order].join());
 const root=el('comparison');root.replaceChildren();
 for(const kind of [mode,'guarded']){
   const test=revisionCases.find(x=>x.mode===kind&&x.cut===cut&&x.order===order);
   const {score,receiver:r}=test;
   const panel=add(root,'div','',score.safe?'lane pass':'lane fail');
   add(panel,'small',kind==='guarded'?'After · version key + guard':'Before · '+(kind==='slot'?'report key':'version key'));
   const outcome=score.missing_current?'B never written':!score.final_current?'A overwrote B':score.stale_writes?'B final, stale A committed':score.wrong_receipts?'Receipt for wrong version':changed?'B delivered safely':'A delivered safely';
   add(panel,'h3',outcome);
   add(panel,'div','Receiver ledger','caption');
   const trail=add(panel,'div','','trail');
   r.attempts.forEach((a,i)=>{
     if(i)add(trail,'span','→');
     const label=a.status==='committed'?'write '+route(a.v):a.status==='rejected'?'reject '+route(a.v):'reuse '+route(r.effects[a.receipt-1].v);
     add(trail,'span',label,a.status==='committed'&&a.active!==a.v?'bad':'');
   });
   add(panel,'div','Workflow replies','caption');
   const replies=test.logical.filter(x=>x.reply).map(x=>{
     const a=x.reply;
     return route(a.request)+' got '+(a.status==='rejected'?'a rejection':route(a.applied)+' #'+a.receipt);
   });
   add(panel,'div',replies.join('  ·  '),'reply');
   const link=add(panel,'a','Download case JSON ↓');
   link.href='revisions/fixtures/'+[cut,order,kind].join('_')+'.json';link.download='';
 }
}
for(const b of document.querySelectorAll('[data-preset]'))b.onclick=()=>{
 [el('mode').value,el('cut').value,el('order').value]=presets[b.dataset.preset];draw();
};
for(const id of ['mode','order','cut'])el(id).onchange=draw;
draw();
})();
