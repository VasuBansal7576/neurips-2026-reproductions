"""Create offline browser assertions in a scratch file. No HTTP server required."""
from pathlib import Path
from grade import BASE

js="""
let checks=0;
for(const m of ['once','subscription']){
  for(const v of ['journal','window','register']){
    for(let n=0;n<144;n++){
      pick(n,4,v,m);
      const reference=data.jobs[n];
      if(current.id!==reference.id||el('caseid').textContent.indexOf(reference.id)<0)throw Error('case selector');
      const buttons=[...el('outcomes').querySelectorAll('button')];
      if(buttons.length!==8)throw Error('missing strategy');
      buttons.forEach((btn,i)=>{
        const info=data.pool[reference.arms[m][v][i]];
        const badge=btn.querySelector('.issue');
        if((badge.textContent==='Exact')!==Boolean(info.stats.exact))throw Error('status mismatch');
        if(parseInt(btn.querySelector('.score b').textContent)!==data.counts[[m,v,data.policies[i]].join('/')].exact)throw Error('counts');
        if(btn.querySelectorAll('.tag').length!==info.obs.effects.length)throw Error('effect count');
        if(n%53===0) {
          btn.click();
          const rec=JSON.parse(el('raw').textContent);
          if(rec.policy!==data.policies[i]||JSON.stringify(rec.effects)!==JSON.stringify(info.obs.effects))throw Error('trace wrong');
        }
        checks++;
      });
      if(n%27===0&&document.documentElement.scrollWidth>window.innerWidth+1)throw Error('overflow');
    }
  }
}
el('presets').firstElementChild.click();
el('subscription').click();
el('window').click();
if(current.id!=='j091'||el('required').textContent.indexOf('B v2')<0||memory!=='window')throw Error('control');
el('batch').value='inline';el('batch').onchange();
if(!el('down').disabled||current.id!=='j000')throw Error('unavailable edit');
el('presets').firstElementChild.click();
console.log('Verified '+checks+' rendered policy cells, both delivery agreements, presets and raw receipts');
"""
brief="""
document.getElementById('subscription').click();
if(document.querySelector('.outcome').textContent!=='Missed correction'||document.querySelector('.metric b').textContent!=='354 / 432')throw Error('correction');
document.getElementById('once').click();
if(document.querySelector('.outcome').textContent!=='Correct'||document.querySelector('.metric b').textContent!=='378 / 432')throw Error('once');
if(document.documentElement.scrollWidth>window.innerWidth+1)throw Error('overflow');
console.log('Verified both key comparisons');
"""
folder=BASE/'local'/'ui'
folder.mkdir(parents=True,exist_ok=True)
for page,body in [('index.html',js),('comparison.html',brief)]:
    (folder/page).write_text((BASE/page).read_text().replace('</script>',body+'</script>'))
