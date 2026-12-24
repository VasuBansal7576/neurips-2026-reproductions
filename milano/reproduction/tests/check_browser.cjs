/* Browser scorer parity and boundary tests, Node 22+. No dependencies. */
"use strict";
const assert=require("node:assert/strict");
const A=require("../site/score.js");
function fixtures(){
  for(const n of [50,100]){
    assert.equal(A.bin(0,n),0);
    assert.equal(A.bin(1,n),n-1);
    for(let i=1;i<n;i++)assert.equal(A.bin(i*(1/n),n),i);
  }
  assert.equal(A.csv(Float64Array.of(-0,0)).split("\n")[1],"0,-0,0,0,1");
  const alpha=new Float64Array(10000);alpha[1280]=1;
  const z=A.measure(Float64Array.of(.61,-.75,-1,-1,1,1,2,1,.19,.13,.19,.03),alpha);
  assert.equal(z.inside,2);assert.equal(z.n,6);assert.equal(z.histogram_n,5);
  assert.equal(z.histogram[0],1);assert.equal(z.histogram[9999],1);assert.equal(z.histogram[1280],1);
  assert.throws(()=>A.measure([2.,2.],alpha));
  assert.throws(()=>A.measure([0,NaN],alpha));
  assert.throws(()=>A.measure([1],alpha));
  assert.throws(()=>A.pearson(new Float64Array(20),new Float64Array(20)));
  assert.deepEqual(A.crossings([0,.03,.4,.03],2),[1]);
  assert.deepEqual(A.crossings([0,.03,0,.03,.4,.03,.4,.03],2),[]);
  assert.deepEqual(A.crossings([0,.13,.4,.13],2),[]);
  assert.deepEqual(A.crossings([.19,.03,.4,.03],2),[]);
  assert.throws(()=>A.crossings([0,.03,.4,.03],3));
  console.log("PASS engineering fixtures, discarded support, orientation, internal edges and disc equality");
}
async function full(){
  require("../site/data.js");
  const F=globalThis.Evidence;
  assert(F.report,"Need a complete study");
  const p=A.unpack(F.targets[0]), alt=A.unpack(F.targets[1]);
  assert(await A.verifyBlob(F.targets[0]) && await A.verifyBlob(F.targets[1]));
  let tests=0;
  for(const [j,s] of F.report.seeds.entries()) for(const key of ["cfm","warp","unmasked"]){
    const raw=F.samples[s][key];
    assert(await A.verifyBlob(raw));
    const points=A.unpack(raw);
    const csv=A.csv(points).trimEnd().split("\n");
    assert.equal(csv.length,points.length/2+1);
    for(let i=1;i<csv.length;i++){
      const [index,x,y,inside,square]=csv[i].split(",").map(Number);
      assert.equal(index,i-1);
      assert(Object.is(x,points[2*index]) && Object.is(y,points[2*index+1]));
      assert.equal(inside,Number(A.inside(x,y)));
      assert.equal(square,Number(Math.max(Math.abs(x),Math.abs(y))<=1));
    }
    if(key!=="unmasked"){
      A.confirm(A.measure(points,p),F.report.per_seed[key][j]);
      assert.equal(A.crossings(points,key==="cfm"?200:400).length,
                   F.sensitivity.geometry[key][j].within_cycle.hidden_crossings);
      A.confirm(A.measure(A.equal(points,key),p),F.report.controls.equal_12800.rows[key][j]);
      A.confirm(A.measure(points,A.reduced(p)),F.report.controls.coarse_50.rows[key][j]);
      tests+=3;
    }
    if(key!=="cfm") for(const t of F.sensitivity.two_by_two){
      if((t.planning==="masked")===(key==="warp")){
        A.confirm(A.measure(points,t.scoring==="masked"?p:alt),t.rows[j]);++tests;
      }
    }
  }
  assert.equal(tests,30);
  console.log("PASS lossless CSV round trip and point flags for all 9 displayed traces, including negative zeros");
  console.log("PASS 6 independent counts of within-excursion segments with two endpoints outside");
  console.log("PASS 30 cross-language checks covering six primary paths, two secondary rescorings and all planner/scorer combinations");
}
fixtures();
if(!process.argv.includes("--fixtures-only"))full().catch(e=>{console.error(e);process.exitCode=1});
