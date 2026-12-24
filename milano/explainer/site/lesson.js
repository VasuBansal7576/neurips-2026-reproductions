(function(){
  "use strict";
  const $ = id => document.getElementById(id);
  const fmt = n => n.toLocaleString("en-US");
  const pct = x => x.toFixed(3).replace(/0+$/,"").replace(/\.$/,"")+"%";
  function failure(error) {
    document.querySelectorAll("button").forEach(b=>b.disabled=true);
    $("lab").hidden=true; $("lab").style.display="none";
    $("lesson-title").textContent="Couldn’t verify the samples";
    $("lesson").textContent="Open this page with its site folder intact. "+error.message;
    document.body.dataset.state="failed";
  }
  async function start(){
    const E=globalThis.Evidence, M=globalThis.Milano;
    for(const blob of [...E.targets,...E.samples]) await M.verifyBlob(blob);
    const fields=E.targets.map(M.unpack), paths=E.samples.map(M.unpack);
    const scores=paths.map((p,i)=>fields.map((t,j)=>{
      const ans=M.measure(p,t); M.confirm(ans,E.scores[i][j]); return ans;
    }));
    const markedMass=fields.map(t=>t.reduce((a,b,i)=>a+(fields[0][i]===0?b:0),0));
    const contrasts=[
      ["The disc still gets visits.",
       "The mask sets the target to zero at 73 grid sites. A curve can pass between them. Switch off the scoring mask to recheck the same path."],
      ["A new score for the same path.",
       "The scoring map now asks for time in the disc. The counts stay fixed, but correlation falls. Turn off the planning mask next."],
      ["The two maps disagree.",
       "The planner aims to spend time in the disc while the score expects an empty region. Turn the planning mask back on to give both steps the same map."],
      ["High correlation can hide hits.",
       "Both maps ask for time in the disc. The path fits that goal well and still enters the region. Turn on just the scoring mask to separate these two questions."]
    ];
    let plan=0, judge=0, zoom=false;
    function render(){
      const t=fields[plan], s=scores[plan][judge];
      const hit=fmt(s.inside)+" of "+fmt(s.n)+" samples ("+pct(s.inside_pct)+")";
      $("plan").setAttribute("aria-checked",String(plan===0));
      $("judge").setAttribute("aria-checked",String(judge===0));
      $("zoom").setAttribute("aria-pressed",String(zoom));
      $("zoom").textContent=zoom?"Full view":"Zoom in";
      $("mass").textContent=pct(100*markedMass[plan]);
      $("count").textContent=fmt(s.inside);
      $("frac").textContent="of "+fmt(s.n)+" · "+pct(s.inside_pct);
      $("rho").textContent=s.rho.toFixed(4);
      Maps.map($("plan-map"),t,{zoom});
      Maps.samples($("path-map"),paths[plan],{zoom});
      Maps.map($("error-map"),s.density,{other:fields[judge],zoom});
      $("plan-map").setAttribute("aria-label","Planning map with "+$("mass").textContent+" of requested time at disc sites");
      $("path-map").setAttribute("aria-label",hit+" inside the disc");
      $("error-map").setAttribute("aria-label","Observed minus expected occupancy. Correlation "+s.rho.toFixed(4));
      const text=contrasts[2*plan+judge];
      $("lesson-title").textContent=text[0]; $("lesson").textContent=text[1];
      $("spoken").textContent=hit+" inside. Coverage correlation "+s.rho.toFixed(4)+". "+(zoom?"Detail of the disc.":"Full maps.");
      document.body.dataset.state="ready";
    }
    $("plan").onclick=()=>{plan^=1;render()};
    $("judge").onclick=()=>{judge^=1;render()};
    $("zoom").onclick=()=>{zoom=!zoom;render()};
    $("reset").onclick=()=>{plan=0;judge=0;zoom=false;render()};
    render();
  }
  start().catch(failure);
})();
