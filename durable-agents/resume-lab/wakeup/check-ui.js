(()=>{
 const ok=(x,id)=>{if(!x)throw Error(id)};
 const fit=()=>{ok(document.documentElement.scrollWidth<=innerWidth+1,'wide '+tab);peak=Math.max(peak,document.body.scrollHeight)};
 let peak=0,checks=0,native=0;
 for(mode=0;mode<2;mode++){
   nav.children[0].click();
   const lines=root.querySelectorAll('.stat');
   for(let i=0;i<6;i++){
     const expected=data.records.filter(d=>d[i][mode].sent).length;
     ok(lines[i].lastChild.textContent===expected+'/10','delivery total');
     ok(parseFloat(lines[i].querySelector('.got').style.width)===expected*10,'width');
     checks++
   }
   fit();
   nav.children[1].click();
   for(let a=0;a<16;a++)for(let b=0;b<6;b++){
     for(const [j,value] of [[0,a],[1,b]]){
       const sel=root.querySelectorAll('select')[j];sel.selectedIndex=value;sel.dispatchEvent(new Event('change'))
     }
     const jobData=data.records[a][b][mode];
     ok(root.querySelector('.desc h2').textContent===(jobData.needed?(jobData.sent?'Delivered to '+jobData.sent:'Missed until manual resume'):'No delivery was due'),'job');
     ok(root.querySelectorAll('.row').length>=4,'rail');checks++;native++;fit()
   }
 }
 nav.children[2].click();
 for(let i=0;i<5;i++){
   root.querySelectorAll('.event')[i].click();fit();
   ok(root.querySelectorAll('.outcome .wrong').length===[0,0,1,1,0][i],'counter');
   ok(root.querySelectorAll('.outcome b')[1].textContent===['Wake','Wait','Wait','Wait','Wake'][i],'parity');checks++
 }
 nav.children[3].click();
 for(let a=1;a<=32;a++)for(let b=2;b<=8;b++){
   root.querySelectorAll('input').forEach((s,i)=>{s.value=i?b:a;s.dispatchEvent(new Event('input'))});
   const vals=[...root.querySelectorAll('strong')].map(t=>+t.textContent);
   ok(vals[0]===a*b+1&&vals[1]===vals[0]-a&&vals[1]-vals[2]===Math.floor(a/2)*(b-2),'bounds');checks++;fit()
 }
 console.log('PASS',checks,'checks including',native,'native histories. Max height',peak);
 tab=0;mode=0;job=1;rule=0;position=3;n=10;k=3;render();
})();
