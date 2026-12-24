// Offline DOM integration checks only. This process runs with network access disabled.
import {Window} from "happy-dom";
import * as css from "css-tree";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import assert from "node:assert/strict";
const root = resolve(process.argv[2] || "artifact");
const read = name => readFileSync(resolve(root,name),"utf-8");
const window = new Window({settings:{disableJavaScriptFileLoading:true,disableCSSFileLoading:true,
    disableIframePageLoading:true,disableJavaScriptEvaluation:false,disableErrorCapturing:true}});
const {document:d} = window;
const src = read("index.html");
const files = [...src.matchAll(/<script src="([^"]+)"><\/script>/g)].map(m=>m[1]);
d.write(src.replace(/<script src="[^"]+"><\/script>/g,"").replace(/<link rel="stylesheet"[^>]+>/g,""));
d.close();
const id = key => {const n=d.getElementById(key); assert.ok(n,key);return n;};
const query = key => d.querySelector(key);
const all = key => [...d.querySelectorAll(key)];
const text = key => id(key).textContent;
const change = (key,value) => {
 const control = id(key); control.value = value;
 assert.equal(control.value,value);
 control.dispatchEvent(new window.Event("change",{bubbles:true}));
};
let errors = [];
for (const style of [read("comparison/lab.css"),...all("style").map(n=>n.textContent)]) {
 const ast = css.parse(style,{onParseError:e=>errors.push(e.formattedMessage)});
 assert.ok(ast.children.size>0);
}
assert.deepEqual(errors,[]);
assert.equal(new Set(all("[id]").map(e=>e.id)).size,all("[id]").length);
for (const label of all("label[for]")) id(label.htmlFor);
for (const link of all('a[href^="#"]')) id(link.hash.slice(1));
// Evaluate classic scripts together so top-level const bindings share a lexical scope.
window.eval(files.map(read).join("\n;\n"));
assert.equal(files.length,7);
assert.equal(window.matchedEvidence.length,117);
assert.equal(id("advance").textContent,"Resume A →");
assert.equal(text("lanes").match(/B is on file/g)?.length,2);
id("advance").focus();
assert.equal(d.activeElement,id("advance"));
id("advance").click();
assert.ok(text("lanes").includes("A overwrote B"));
assert.ok(text("lanes").includes("B stays current"));
assert.equal(text("lanes").match(/0 repeats/g)?.length,2);
assert.ok(text("evidence-cards").includes("1183/8000"));
assert.ok(text("evidence-cards").includes("169/400"));
assert.equal(query('[data-tick="4"]').getAttribute("aria-pressed"),"true");
id("advance").click(); assert.equal(query('[data-tick="1"]').getAttribute("aria-pressed"),"true");
for (const b of all("[data-match]")) {
 b.click(); assert.equal(b.getAttribute("aria-pressed"),"true");
}
query('[data-match="scarce"]').click();
assert.ok(text("lanes").includes("B never ran"));
query("#verdict button").click();
assert.equal(id("fault-case").value,"scarce_current");
assert.ok(text("lanes").includes("B saved, A still pending"));
assert.equal(d.activeElement,query("#verdict button"));
query("#verdict button").click(); assert.equal(id("fault-case").value,"scarce_retry");
let clicked=0, saved=0;
const blobs = new Map();
window.URL.createObjectURL = b => {const key = "blob:local/"+blobs.size; blobs.set(key,b); return key;};
window.URL.revokeObjectURL = () => {};
window.HTMLAnchorElement.prototype.click = function(){ assert.ok(this.download.endsWith(".json")); saved++; };
const names = key => [...id(key).options].map(o=>o.value);
const done=new Set();
for (const e of names("runtime")) for (const s of names("fault-case")) for (const p of names("baseline")) {
 change("runtime",e); change("fault-case",s); change("baseline",p);
 assert.equal(text("active-engine"),id("runtime").selectedOptions[0].textContent);
 for (const tick of [1,2,3,4]) {
  query('[data-tick="'+tick+'"]').click();
  assert.equal(all('.scrub button[aria-pressed="true"]').length,1);
  assert.ok(!text("matched").includes("undefined"));
  assert.ok(!text("matched").includes("NaN"));
  const lanes=all("#lanes .receiver");
  assert.equal(lanes.length,2);
  for(const [j,pol] of [p,"guard"].entries()){
   const item=window.matchedEvidence.find(b=>b.raw.engine===e&&b.raw.policy===pol&&b.raw.schedule===s);
   const r=item.raw;
   const want=r.receiver.attempts.filter(a=>a.tick<=tick).map(a=>
     ({rejected:"Reject ",committed:"Write ",reused:"Reuse "})[a.status]+["","A","B"][a.v]);
   assert.deepEqual([...lanes[j].querySelectorAll(".marks b")].map(x=>x.textContent),want.length?[...want]:["Empty ledger"]);
   const expectedPath = item.assessment.validity.slice(0,tick) + "?".repeat(4-tick);
   assert.equal(lanes[j].querySelector(".tick-path").textContent,expectedPath);
   if(tick===4){
    if(item.assessment.ET!==null) assert.ok(lanes[j].textContent.includes("Handoff "+item.assessment.ET));
    else assert.ok(lanes[j].textContent.includes("Goal withdrawn"));
    assert.equal(lanes[j].classList.contains("ok"),item.assessment.safe);
    assert.equal(lanes[j].classList.contains("unsafe"),!item.assessment.safe);
    const a=all("#evidence-cards button")[j];
    a.click();
    const value = JSON.parse(await [...blobs.values()].at(-1).text());
    assert.equal(JSON.stringify(value),JSON.stringify(r));
    done.add(e+"-"+pol+"-"+s);
   }
  }
  clicked++;
 }
}
assert.equal(done.size,117); assert.equal(saved,156); assert.equal(clicked,312);
for (const [key,target] of [["match-matrix","match-matrix"],["revision","earlier"]]) {
 window.location.hash="#"+key;
 window.dispatchEvent(new window.Event("hashchange"));
 assert.ok(id(target).open);
}
assert.equal(all("[data-replay]").length,13);
for(const engine of names("runtime")){
 change("runtime",engine);
 for(const b of all("[data-replay]")){
  b.click();
  assert.equal(id("runtime").value,engine);
  assert.equal(id("fault-case").value,b.dataset.replay);
  assert.equal(id("baseline").value,b.dataset.policy);
  assert.equal(d.activeElement,id("advance"));
  const cells = [...b.closest("tr").querySelectorAll("td")];
  for(const [pos,mode] of ["plain","version","guard"].entries()){
   const r=window.matchedEvidence.find(x=>x.raw.engine===engine&&x.raw.schedule===b.dataset.replay&&x.raw.policy===mode);
   assert.equal(cells[pos].classList.contains("out-fail"), !r.assessment.safe);
  }
 }
}
for (const b of all("[data-preset]")) {
 b.click(); assert.equal(b.getAttribute("aria-pressed"),"true");
 assert.equal(all("#comparison .lane").length,2);
}
id("sample").click(); id("inspect").click();
assert.ok(text("report").length>0);
console.log("PASS",files.length,"scripts, CSS parser, control labels, initial and replay controls, 312 states, 117 records, 156 downloads, 39 matrix replays, all presets and prior tool smoke checks");
await window.happyDOM.close();

