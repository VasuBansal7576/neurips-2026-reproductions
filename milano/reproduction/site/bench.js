/* Offline reader for all three primary labels and the extra baseline diagnostic. */
(function () {
  "use strict";
  const $=id=>document.getElementById(id);
  const all=s=>Array.from(document.querySelectorAll(s));
  const M=globalThis.Milano, E=globalThis.Evidence;
  const number=n=>n.toLocaleString("en-US");
  const fixed=(x,k=4)=>Number(x).toFixed(k);
  const signed=(x,k=4)=>(x>=0?"+":"−")+fixed(Math.abs(x),k);
  const ms=(v,unit="")=>fixed(v.mean)+" ± "+fixed(v.sd)+unit;
  const label={cfm:"OT-CFM +NFZ",warp:"Time-warp",unmasked:"Time-warp · full"};
  const colors={cfm:"#00685b",warp:"#994c26"};
  const state={mode:"primary",seed:21,fit:21,view:"points",control:"native",zoom:false,pct:100,cell:null};
  const points={}, sides=["left","right"];
  let report,target,grid,last,frame,checked=0;
  function set(id,value){$(id).textContent=value;}
  function press(name,value) {
    all("[data-"+name+"]").forEach(button=>button.setAttribute("aria-pressed",String(button.dataset[name]===String(value))));
  }
  function tellFailure(e){
    $("workspace").hidden=true;
    set("lead","The archived measurements could not be verified. Keep index.html with its site folder and reload.");
    set("status",String(e.message||e));
    document.body.dataset.state="failed";
  }

  function row(table,items,style=""){
    const tr=$(table).tBodies[0].insertRow();
    items.forEach((v,i)=>{
      const c=tr.insertCell();
      c.textContent=v;
      if (i===items.length-1 && style) c.className=style;
    });
  }
  function titleFor(method){
    if(state.mode==="diagnostic") return method==="warp"?"Masked plan":"Full plan";
    return label[method];
  }
  function resample(method){
    let xy=points[state.seed][method];
    let count=method==="cfm"?200:400;
    if(state.control==="equal"){xy=M.equal(xy,method);count=200;}
    const cycles=Math.ceil(xy.length/(2*count)*state.pct/100);
    const data=xy.subarray(0,cycles*count*2);
    return {method,cycles,data,period:count,scored:M.measure(data,grid)};
  }
  function render(){
    const diag=state.mode==="diagnostic", coarse=state.control==="coarse";
    grid=coarse?M.reduced(target):target;
    press("mode",state.mode);press("seed",state.seed);press("view",state.view);
    $("zoom").setAttribute("aria-pressed",String(state.zoom));
    set("zoom",state.zoom?"Full map":"Zoom to disc");
    $("control").value=state.control;$("horizon").value=state.pct;set("amount",state.pct+"%");
    $("case-note").dataset.which=state.mode;
    set("case-note",diag?
      "Diagnostic only. Identical draw and scoring map. Only the time-warp planner on the left sees the disc.":
      "Same masked target. The learned map uses angle seed 42 across fits. Time-warp draws angles from the selected seed.");
    set("field-sub",coarse?"50 × 50 cells · pooled target":"100 × 100 sites · 73 set to zero");
    Maps.map($("field"),grid,{zoom:state.zoom});
    last=(diag?["warp","unmasked"]:["cfm","warp"]).map(resample);
    const showGeometry=!diag&&state.zoom&&state.view==="points";
    $("geometry-view").hidden=!showGeometry;
    if(!showGeometry)$("geometry").checked=false;
    const gaps=last.map(v=>showGeometry&&$("geometry").checked?M.crossings(v.data,v.period):[]);
    const probes=showGeometry&&$("geometry").checked?
      E.probes.find(v=>v.seed===state.seed).rows.filter(r=>r.cycle_index<last[0].cycles):[];
    const info=probes.length?" Blue diamonds are extra learned midpoint queries. "+probes.filter(v=>v.inside).length+
      " of "+probes.length+" distinct selected intervals have a midpoint inside.":"";
    if(showGeometry)set("geometry-note",$("geometry").checked?
      "Purple segments have two outside endpoints. With straight lines, "+gaps[0].length+
      " learned and "+gaps[1].length+" time-warp segments enter the disc, counting return legs."+info+" Point scores stay unchanged.":
      "Inspect consecutive positions joined by a straight line and additional queries to the learned map. Excursions stay separate.");
    let spoken=[];
    sides.forEach((id,i)=>{
      const {method,cycles,data,scored:q}=last[i], name=titleFor(method);
      const canvas=$(id+"-map");
      if(state.view==="points") Maps.samples(canvas,data,{field:grid,zoom:state.zoom,crossings:gaps[i],probes:method==="cfm"?probes:[]});
      else Maps.map(canvas,q.density,{other:state.view==="error"?grid:null,zoom:state.zoom});
      set(id+"-name",name);
      set(id+"-sub",cycles+(cycles===1?" excursion · ":" excursions · ")+number(q.n)+" points");
      set(id+"-rho",fixed(q.rho));
      set(id+"-inside",fixed(q.inside_pct,4)+"%");
      set(id+"-denom",number(q.inside)+" / "+number(q.n)+" inside · "+number(q.outside_square)+" outside square");
      $(id+"-csv").setAttribute("aria-label","Download visible positions for "+name);
      const desc=name+" with "+cycles+" excursions, correlation "+fixed(q.rho)+", "+q.inside+" of "+q.n+" inside.";
      canvas.setAttribute("aria-label",desc);
      spoken.push(desc);
    });
    if(state.view==="points") $("legend").innerHTML='<span class="dot"></span> Recorded point &nbsp; <span class="hot"></span> Inside disc';
    if(state.view==="density") $("legend").innerHTML='<span class="heat"></span> Smoothed occupancy · same scale as target';
    if(state.view==="error") $("legend").innerHTML='Less than target <span class="diverging"></span> More than target';
    let modeText=coarse?"Each target cell sums a 2 × 2 block. The occupancy filter spans 1.5 coarser bins.":
      state.control==="equal"?"First 64 retained learned excursions and every other time-warp sample, at 200 positions per excursion.":"Native lengths differ. Each replay fraction rounds up to the next complete excursion.";
    if(diag && state.control==="native") modeText="Each arm contains 64 complete excursions at the full horizon.";
    if(diag && state.control==="equal") modeText="Both analytical paths keep every other point. Each has 64 complete excursions at the full horizon.";
    set("formula",modeText+" CSV downloads contain the displayed subset at full precision. Zoom changes only the view.");
    set("verbal",spoken.join(" "));
    locate(state.cell);
  }
  function schedule(){
    if(!frame) frame=requestAnimationFrame(()=>{frame=0;try{render()}catch(e){tellFailure(e)}});
  }
  function locate(coords){
    if(!last) return;
    state.cell=coords;
    const n=Math.sqrt(grid.length);
    let x,y;
    if(coords){
      x=((2*(coords[0]+.5)/n-1)-(state.zoom ? .19 : 0))/(state.zoom ? .43 : 2)+.5;
      y=.5-((2*(coords[1]+.5)/n-1)-(state.zoom ? .03 : 0))/(state.zoom ? .43 : 2);
    }
    const active=!!coords && x>=0 && x<=1 && y>=0 && y<=1;
    all(".scope").forEach(k=>{
      k.classList.toggle("active",active);
      if(active){k.style.left=100*x+"%";k.style.top=100*y+"%";}
    });
    $("readout").hidden=!active;
    if(active){
      const idx=coords[1]*n+coords[0];
      const columns=["Cell ("+coords[0]+", "+coords[1]+")","target "+fixed(grid[idx]*100,5)+"%"];
      last.forEach(r=>columns.push(titleFor(r.method)+" "+fixed(r.scored.density[idx]*100,5)+"% ("+r.scored.histogram[idx]+" raw points)"));
      set("readout",columns.join("  ·  "));
    }
  }
  function navigate(){
    const center=()=>Maps.cell(.5,.5,state.zoom,Math.sqrt(grid.length));
    all("canvas").forEach(c=>{
      const choose=e=>{
        const box=c.getBoundingClientRect();
        locate(Maps.cell((e.clientX-box.left)/box.width,(e.clientY-box.top)/box.height,state.zoom,Math.sqrt(grid.length)));
      };
      c.addEventListener("pointermove",e=>{if(e.pointerType==="mouse")choose(e)});
      c.addEventListener("pointerdown",choose);
      c.addEventListener("focus",()=>{if(!state.cell)locate(center())});
      c.addEventListener("keydown",e=>{
        if(e.key==="Escape"){locate(null);return;}
        const moves={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,1],ArrowDown:[0,-1]};
        if(!moves[e.key])return;
        e.preventDefault();
        const [dx,dy]=moves[e.key], num=Math.sqrt(grid.length);
        const [x,y]=state.cell||center();
        const lim=v=>Math.max(0,Math.min(num-1,v));
        locate([lim(x+dx),lim(y+dy)]);
      });
    });
    for(const name of ["mode","view","seed","fit"]){
      all("[data-"+name+"]").forEach(b=>{
        b.onclick=()=>{
          const value=b.dataset[name];
          state[name]=name==="seed"||name==="fit"?Number(value):value;
          if(name==="fit"){angleCharts();return;}
          if(name==="mode"){state.control="native";state.pct=100;state.zoom=false;state.cell=null;}
          render();
        };
      });
    }
    $("draw-scope").onchange=angleCharts;
    $("geometry").onchange=render;
    $("see-crossings").onclick=()=>{
      Object.assign(state,{mode:"primary",view:"points",zoom:true,control:"native",pct:100,cell:null});
      $("geometry").checked=true;
      render();$("geometry").focus({preventScroll:true});$("geometry-view").scrollIntoView({block:"start"});
    };
    $("control").onchange=()=>{state.control=$("control").value;state.cell=null;render()};
    $("horizon").oninput=e=>{state.pct=Number(e.target.value);schedule()};
    $("zoom").onclick=()=>{state.zoom=!state.zoom;state.cell=null;render()};
    $("reset").onclick=()=>{
      Object.assign(state,{view:"points",zoom:false,control:"native",pct:100,cell:null,seed:21});
      render();
    };
    $("open-diagnostic").onclick=()=>{
      Object.assign(state,{mode:"diagnostic",view:"points",zoom:false,control:"native",pct:100,cell:null,seed:21});
      render(); $("diagnostic").focus({preventScroll:true});$("experiment").scrollIntoView();
    };
    sides.forEach((id,i)=>$(id+"-csv").onclick=()=>{
      const r=last[i];
      M.download("milano-"+r.method+"-seed"+state.seed+"-"+state.control+"-"+r.cycles+"cycles.csv",M.csv(r.data));
    });
  }

  function anglesChart(container,key,arms,low,high,delta){
    const w=472,h=228, left=44,top=13,bottom=191;
    const px=i=>left+13+i*(w-left-28)/15;
    const py=v=>bottom-(bottom-top)*(v-low)/(high-low);
    const markup=[
      '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 472 228" role="img" aria-label="Sixteen angle labels. Exact values are in the table below.">',
      '<g font-family="system-ui,sans-serif" font-size="12" fill="#526769">'];
    for(let q=low;q<=high+delta/10;q+=delta){
      const y=py(q);
      markup.push('<line x1="'+left+'" y1="'+y+'" x2="467" y2="'+y+'" stroke="#dde5df"/>',
        '<text x="36" y="'+(y+4)+'" text-anchor="end">'+fixed(q,key==="rho"?2:1)+'</text>');
    }
    for(let i=0;i<16;i++){
      const a=arms[0][i][key], b=arms[1][i][key], x=px(i),v=py(a),z=py(b);
      markup.push('<line x1="'+x+'" x2="'+x+'" y1="'+v+'" y2="'+z+'" stroke="#b8c9c2" stroke-width="1.5"/>',
        '<rect x="'+(x-4.2)+'" y="'+(z-4.2)+'" width="8.4" height="8.4" fill="'+colors.warp+'"><title>Time-warp · '+(1001+i)+' · '+fixed(b,5)+'</title></rect>',
        '<circle cx="'+x+'" cy="'+v+'" r="4.8" fill="'+colors.cfm+'" stroke="#fff" stroke-width="1.1"><title>OT-CFM · '+(1001+i)+' · '+fixed(a,5)+'</title></circle>');
      if(i%3===0)markup.push('<text x="'+x+'" y="216" text-anchor="middle">'+(1001+i)+'</text>');
    }
    markup.push('</g></svg>');$(container).innerHTML=markup.join("");
  }
  function angleCharts(){
    press("fit",state.fit);
    const equal=$("draw-scope").value==="equal";
    const dataset=equal?E.excursions:report.controls;
    const fresh=dataset.fresh;
    const arms=[fresh["cfm-"+state.fit].rows,fresh.warp.rows];
    const allRows=[report.controls.fresh,E.excursions.fresh].flatMap(d=>Object.values(d).flatMap(t=>t.rows));
    const lower=Math.floor(10*Math.min(...allRows.map(r=>r.rho)))/10;
    const upper=Math.ceil(10*Math.max(...allRows.map(r=>r.rho)))/10;
    const step=upper-lower>.32?.1:.05;
    const top=Math.ceil(2*Math.max(.5,...allRows.map(r=>r.inside_pct)))/2;
    anglesChart("rho-chart","rho",arms,lower,upper,step);
    anglesChart("hit-chart","inside_pct",arms,0,top,top>2?1:top>=1?.5:.1);
    const paired=dataset.fresh_comparison.find(z=>z.seed===state.fit);
    const c=E.excursions.fresh_comparison.find(z=>z.seed===state.fit).descriptive.rho_gain;
    set("gap-note","For fit "+state.fit+", the mean native ρ gap is "+signed(c.native.mean)+". "+
      "It sums three terms. Extending the learned path from 64 to 127 cycles contributes "+signed(c.learned_minus_prefix.mean)+
      ", the equal-count gap is "+signed(c.equal_count.mean)+", and the even-sample baseline minus its full version contributes "+
      signed(c.warp_even_minus_full.mean)+". This is a breakdown of the observed difference. The path families and angles still differ.");
    set("angle-note","Fit "+state.fit+" has higher coverage in "+paired.higher_rho+" of 16 draws and a lower violation rate in "+paired.lower_inside+
      ". Both improve in "+paired.both+" of 16. The learned map has zero sampled hits in "+fresh["cfm-"+state.fit].zero_hit_draws+
      (fresh["cfm-"+state.fit].zero_hit_draws===1?" draw. ":" draws. ")+(equal?"Secondary check with 12,800 positions each.":"Native lengths of 25,400 and 25,600 positions."));
    $("draws").tBodies[0].replaceChildren();
    arms[0].forEach((x,i)=>{
      const y=arms[1][i];
      row("draws",[x.angle_seed,fixed(x.rho,6),fixed(y.rho,6),x.inside+" / "+number(x.n),y.inside+" / "+number(y.n),signed(y.inside_pct-x.inside_pct)]);
    });
  }

  function tables(){
    const R=report;
    const metrics=[["rho","Coverage ρ",""],["inside_pct","Inside","%"]];
    for(const name of ["cfm","warp"])for(const [key,txt,unit] of metrics){
      const ref=R.reported[name][key], got=R.measured[name][key], c=R.agreement[name][key];
      const precision=key==="rho"?3:name==="cfm"?3:2;
      const paper=fixed(ref.mean,precision)+" ± "+fixed(ref.sd,name==="cfm"?3:key==="rho"?2:1)+unit;
      row("means",[label[name],txt,paper,ms(got,unit),signed(got.mean-ref.mean)+(unit?" pp":""),c.compatible?"Yes":"No"],c.compatible?"yes":"no");
    }
    for(let idx=0;idx<3;++idx)for(const name of ["cfm","warp"]){
      const r=R.per_seed[name][idx], cycles=R.controls.dependence[name][idx];
      row("native",[r.seed,label[name],fixed(r.rho,6),r.inside+" / "+number(r.n),fixed(r.inside_pct,5)+"%",r.outside_square,cycles.cycles_with_hits+" / "+cycles.cycles]);
    }
    for(const [key,txt] of [["equal_12800","12,800 positions"],["coarse_50","50 × 50 cells"]])for(const name of ["cfm","warp"]){
      const z=R.controls[key].measured[name];
      row("alternatives",[txt,label[name],ms(z.rho),ms(z.inside_pct,"%")]);
    }
    for(const [key,title,unit] of [["rho_gain","Learned coverage gain",""],["reduction_pp","Reduction in points inside"," pp"]]){
      const x=R.paired[key], interval=x.descriptive_95_t_df2;
      const article=document.createElement("article");
      const heading=document.createElement("h3"),strong=document.createElement("strong"),description=document.createElement("p");
      heading.textContent=title;
      strong.textContent=signed(x.mean)+unit;
      description.textContent=x.positive_pairs+" of 3 paired wins. Descriptive 95% t interval from "+signed(interval[0])+" to "+signed(interval[1])+unit+". Combined seed SD "+fixed(x.combined_population_sd)+unit+".";
      article.append(heading,strong,description);$("intervals").append(article);
    }
    const title=R.verdict[0].toUpperCase()+R.verdict.slice(1);
    const equal=R.controls.equal_12800;
    const reversal=R.paired.rho_gain.mean>0&&equal.paired.rho_gain.mean<0;
    const direction=R.direction_supported?"OT-CFM had higher mean coverage and fewer sampled violations on the native paths.":"At least one registered direction criterion was missed.";
    set("lead",direction+(reversal?" At 64 excursions each, time-warp led on coverage.":""));
    const crossings=E.sensitivity.geometry.cfm.map(z=>z.within_cycle.hidden_crossings);
    set("sample-detail","With 64 excursions and 12,800 positions per arm, mean ρ is "+fixed(equal.measured.cfm.rho.mean)+
      " for OT-CFM and "+fixed(equal.measured.warp.rho.mean)+" for time-warp. The point test can miss crossings. "+
      "Joining consecutive samples in each native learned excursion with straight lines adds "+Math.min(...crossings)+" to "+Math.max(...crossings)+
      " segments per fit that enter the disc with both endpoints outside. "+
      "In a post-hoc test, the learned map placed "+E.probes.reduce((n,r)=>n+r.hits,0)+" of "+
      E.probes.reduce((n,r)=>n+r.unique_intervals,0)+" additional midpoints inside. These were selected intervals, so this count cannot estimate an overall rate.");
    const fails=Object.values(R.agreement).flatMap(v=>Object.values(v)).filter(x=>!x.compatible).length;
    const agreement=fails===3&&R.agreement.cfm.rho.compatible?
      "Only the learned coverage mean falls within its registered band. Time-warp scores higher on coverage and has fewer violations than reported. The learned violation rate is also higher than reported.":
      "The number of compatible means is "+(4-fails)+" out of four.";
    set("conclusion",title+" for the joint numerical claim. "+agreement);
    const diag=E.sensitivity.two_by_two.filter(t=>t.scoring==="masked");
    const a=diag.find(t=>t.planning==="masked").measured,b=diag.find(t=>t.planning==="unmasked").measured;
    set("mask-finding","Time-warp scores "+fixed(a.rho.mean)+" with "+fixed(a.inside_pct.mean,3)+"% inside when it sees the disc. Hide the disc while keeping evaluation fixed and the result shifts to "+fixed(b.rho.mean)+" and "+fixed(b.inside_pct.mean,3)+"%. This diagnostic resembles the paper. The historical command is unknown.");
  }
  async function start(){
    if(!E||!M) throw new Error("A data or scoring file is missing");
    report=E.report;
    target=M.unpack(E.targets[0]);
    const secure=await M.verifyBlob(E.targets[0]);
    if(target.length!==10000||target.filter(x=>x===0).length!==73) throw new Error("Wrong target");
    if(report && E.targets[0].sha256!==report.target.pmf_sha256_float64_le)throw new Error("Wrong target digest");
    const diagnostic=E.sensitivity.two_by_two.filter(t=>t.scoring==="masked");
    for(const [idx,s] of [21,42,63].entries()){
      points[s]={};
      for(const method of (report?["cfm","warp","unmasked"]:["warp","unmasked"])){
        const blob=E.samples[s][method];
        await M.verifyBlob(blob);
        const pos=M.unpack(blob);
        points[s][method]=pos;
        let ref;
        if(report&&method!=="unmasked"){
          ref=report.per_seed[method][idx];
          if(blob.sha256!==ref.pos_sha256_le) throw new Error("Mislabeled coordinates");
          const gaps=M.crossings(pos,method==="cfm"?200:400);
          if(gaps.length!==E.sensitivity.geometry[method][idx].within_cycle.hidden_crossings)throw new Error("Interpolation check failed");
          if(method==="cfm"){
            const probe=E.probes[idx], unique=new Set(probe.rows.map(v=>v.second_sample));
            if(probe.seed!==s||unique.size*2!==gaps.length||probe.rows.length!==unique.size||
               probe.hits!==probe.rows.filter(r=>r.inside).length||probe.rows.some(r=>
                !gaps.includes(r.second_sample)||r.second_sample!==r.first_sample+1||
                r.first_sample%200>=99||Math.floor(r.first_sample/200)!==r.cycle_index||
                M.inside(...r.mapped_midpoint)!==r.inside))throw new Error("Unexpected midpoint diagnostic");
          }
          M.confirm(M.measure(M.equal(pos,method),target),report.controls.equal_12800.rows[method][idx]);
          M.confirm(M.measure(pos,M.reduced(target)),report.controls.coarse_50.rows[method][idx]);
        } else ref=diagnostic.find(t=>t.planning===(method==="warp"?"masked":"unmasked")).rows[idx];
        if(ref.seed!==s)throw new Error("Seed order changed");
        M.confirm(M.measure(pos,target),ref);++checked;
      }
    }
    if(report){tables();angleCharts();}
    else{
      state.mode="diagnostic";$("primary").disabled=true;
      all(".chapter").forEach(section=>section.hidden=true);
      document.querySelector("nav").hidden=true;
      set("lead","Analytical diagnostic only. This view contains no trained-model outcomes.");
    }
    navigate();render();
    set("status",checked+" traces checked"+(secure?" · SHA-256 + scores":" · scores"));
    $("workspace").hidden=false;
    document.body.dataset.state="ready";
  }
  start().catch(tellFailure);
})();
