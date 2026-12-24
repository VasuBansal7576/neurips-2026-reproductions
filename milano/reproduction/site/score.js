/* A standalone implementation of the two experimental scores.
 * Coordinates and the target are IEEE 754 float64, encoded little endian.
 * There is no network access, dependency on a framework or fitting in the UI.
 */
(function (root) {
  "use strict";
  function check(ok, message) { if (!ok) throw new Error(message); }
  function unpack(blob) {
    const base = atob(blob.data);
    check(base.length === 8 * blob.count, "Incomplete sample block");
    const bytes = new Uint8Array(base.length);
    for (let i = 0; i < base.length; ++i) bytes[i] = base.charCodeAt(i);
    const view = new DataView(bytes.buffer);
    const x = new Float64Array(blob.count);
    for (let i = 0; i < blob.count; ++i) {
      x[i] = view.getFloat64(i * 8, true);
      check(Number.isFinite(x[i]), "Invalid coordinate");
    }
    return x;
  }
  async function verifyBlob(blob) {
    if (!root.crypto?.subtle) return false;
    const bytes = Uint8Array.from(atob(blob.data), x => x.charCodeAt(0));
    const digest = new Uint8Array(await root.crypto.subtle.digest("SHA-256", bytes));
    const hex = Array.from(digest, x => x.toString(16).padStart(2,"0")).join("");
    check(blob.sha256 === hex, "Sample checksum failed");
    return true;
  }
  function inside(x,y) {
    return Math.sqrt((x - .19)**2 + (y - .03)**2) <= .10;
  }
  function reflect(i,n) { return i < 0 ? -i-1 : (i<n ? i : 2*n-i-1); }
  const kernel = Array.from({length:13},(_,i) => Math.exp(-.5*((i-6)/1.5)**2));
  const total = kernel.reduce((a,b) => a+b);
  for (let k=0; k<13; ++k) kernel[k] /= total;
  function smooth(counts, n) {
    const tmp = new Float64Array(counts.length), out = new Float64Array(counts.length);
    for (let y=0; y<n; ++y) for (let x=0; x<n; ++x) {
      for (let k=-6; k<=6; ++k)
        tmp[y*n+x] += kernel[k+6] * counts[reflect(y+k,n)*n+x];
    }
    for (let y=0; y<n; ++y) for (let x=0; x<n; ++x) {
      for (let k=-6; k<=6; ++k)
        out[y*n+x] += kernel[k+6] * tmp[y*n+reflect(x+k,n)];
    }
    return out;
  }
  function pearson(a, b) {
    check(a.length===b.length,"Grids must have equal length");
    let ma=0,mb=0;
    for (let i=0; i<a.length; ++i) { ma+=a[i]; mb+=b[i]; }
    ma/=a.length; mb/=b.length;
    let aa=0,ab=0,bb=0;
    for (let i=0; i<a.length; ++i) {
      const x=a[i]-ma, y=b[i]-mb;
      aa+=x*x; ab+=x*y; bb+=y*y;
    }
    check(aa>0&&bb>0, "Undefined correlation");
    return ab / Math.sqrt(aa*bb);
  }
  function bin(value,n) {
    // np.linspace(0,1,n+1) uses multiplication by a fixed step. Correct
    // near an internal edge and include the point exactly on the top edge.
    const step = 1/n;
    let i = Math.min(n-1,Math.floor(value*n));
    if (i>0 && value<i*step) --i;
    else if (i<n-1 && value>=(i+1)*step) ++i;
    return i;
  }
  function reduced(pmf) {
    check(pmf.length===10000,"A 100 by 100 target is required");
    const result = new Float64Array(2500);
    for (let y=0; y<100; ++y) for (let x=0; x<100; ++x)
      result[(y>>1)*50+(x>>1)] += pmf[y*100+x];
    return result;
  }
  function measure(points, target) {
    check(points.length>0 && points.length%2===0,"Expected a nonempty sequence of pairs");
    const n = Math.sqrt(target.length);
    check(n===50 || n===100,"Unsupported target size");
    const h = new Float64Array(target.length);
    let hits=0, valid=0, starts=0, wasHit=false;
    for (let i=0; i<points.length; i+=2) {
      const x=points[i],y=points[i+1],isHit=inside(x,y);
      check(Number.isFinite(x)&&Number.isFinite(y),"Invalid position");
      if (isHit) { ++hits; if (!wasHit) ++starts; }
      wasHit=isHit;
      const u=(x+1)*.5, v=(y+1)*.5;
      if (u<0 || u>1 || v<0 || v>1) continue;
      ++valid; h[bin(v,n)*n+bin(u,n)]++;
    }
    check(valid>0, "No in-square samples");
    const a=smooth(h,n);
    for (let j=0; j<a.length; ++j) a[j]/=valid;
    return {n:points.length/2,inside:hits,histogram_n:valid,entries:starts,outside_square:points.length/2-valid,
            inside_pct:100*hits/(points.length/2),rho:pearson(a,target),density:a,histogram:h};
  }
  function equal(points,method) {
    if (method==="cfm") return points.subarray(0,25600);
    const out = new Float64Array(25600);
    for (let i=0; i<out.length; i+=2) {
      out[i]=points[2*i]; out[i+1]=points[2*i+1];
    }
    return out;
  }
  function confirm(got, expected) {
    for (const k of ["n","inside","histogram_n","entries","outside_square"])
      check(got[k]===expected[k], "Disagreement on "+k);
    for (const k of ["rho","inside_pct"])
      check(Math.abs(got[k]-expected[k])<1e-10, "Disagreement on "+k);
    return true;
  }
  function download(name, body, type="text/csv") {
    const link=document.createElement("a");
    const url=URL.createObjectURL(new Blob([body],{type}));
    link.href=url; link.download=name; document.body.appendChild(link);
    link.click(); link.remove(); setTimeout(()=>URL.revokeObjectURL(url),8000);
  }
  // Diagnostic only. Report the second index of each crossing with two outside
  // endpoints. Consecutive excursions have no segment between them here.
  function crossings(points,period) {
    check(Number.isInteger(period)&&period>1&&points.length%(2*period)===0,"Incomplete excursions");
    const indices=[];
    for(let i=1;i<points.length/2;i++) {
      if(i%period===0)continue;
      const a=points[2*i-2], b=points[2*i-1], x=points[2*i], y=points[2*i+1];
      if(inside(a,b)||inside(x,y))continue;
      const dx=x-a,dy=y-b,den=dx*dx+dy*dy;
      if(den===0)continue;
      const t=((.19-a)*dx+(.03-b)*dy)/den;
      if(t>0&&t<1&&Math.hypot(a+t*dx-.19,b+t*dy-.03)<.1)indices.push(i);
    }
    return indices;
  }
  // String(-0) discards the sign. Preserve it so binary64 coordinates round-trip.
  function coordinate(v) { return Object.is(v, -0) ? "-0" : String(v); }
  function csv(points) {
    const lines=["sample_index,x,y,inside_disc,in_square"];
    for (let i=0;i<points.length;i+=2) {
      const x=points[i], y=points[i+1];
      lines.push([i/2,coordinate(x),coordinate(y),Number(inside(x,y)),Number(Math.abs(x)<=1 && Math.abs(y)<=1)].join(","));
    }
    return lines.join("\n")+"\n";
  }
  const api={unpack,verifyBlob,measure,confirm,pearson,inside,reduced,equal,bin,download,csv,crossings};
  root.Milano=api;
  if (typeof module!=="undefined") module.exports=api;
})(globalThis);
