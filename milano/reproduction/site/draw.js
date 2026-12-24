/* Square map conventions: x grows to the right, y grows upwards.
   Native samples by default. Optional dashed segments are a geometric diagnostic. */
(function (root) {
  "use strict";
  const heat=[[247,245,234],[211,231,216],[142,202,180],[65,153,139],[23,97,96],[7,52,63]];
  const low=[[247,245,234],[183,198,230],[101,115,176],[52,51,113]];
  const high=[[247,245,234],[252,191,136],[223,103,57],[130,39,26]];
  const disk=[.19,.03,.1];
  function ramp(colors,t) {
    const a=Math.min(1,Math.max(0,t))*(colors.length-1);
    const i=Math.min(colors.length-2,Math.floor(a)), u=a-i;
    return colors[i].map((x,j)=>Math.round(x*(1-u)+colors[i+1][j]*u));
  }
  function frame(canvas,zoom=false){
    const width=canvas.width;
    const span=zoom ? .43 : 2, ox=zoom?disk[0]-span/2:-1, oy=zoom?disk[1]-span/2:-1;
    const scale=width/span;
    const ctx=canvas.getContext("2d",{alpha:false});
    ctx.save(); ctx.fillStyle="#f7f5ea"; ctx.fillRect(0,0,width,width);
    return {width,span,ox,oy,scale,ctx,x:v=>(v-ox)*scale,y:v=>width-(v-oy)*scale};
  }
  function mark(f,style) {
    const {x,y,ctx,scale,width}=f;
    ctx.save(); ctx.beginPath(); ctx.arc(x(disk[0]),y(disk[1]),disk[2]*scale,0,Math.PI*2);
    ctx.lineWidth=width*.009;ctx.strokeStyle="rgba(255,250,239,.91)";ctx.stroke();
    ctx.lineWidth=width*.004;
    if(style==="error") {
      ctx.strokeStyle="#152331";ctx.setLineDash([width*.013,width*.009]);
    } else ctx.strokeStyle="#c73e18";
    ctx.stroke();ctx.restore();
  }
  function layer(f,field,other=null,alpha=1){
    const {ctx,width,x,y}=f, n=Math.sqrt(field.length);
    const step=f.scale*2/n;
    ctx.save();ctx.globalAlpha=alpha;
    for(let row=0;row<n;row++){
      const top=y(2*(row+1)/n-1);
      if(top>width || top+step<0) continue;
      for(let col=0;col<n;col++){
        const left=x(2*col/n-1);
        if(left>width || left+step<0) continue;
        const i=row*n+col;
        const v=other?field[i]-other[i]:field[i];
        const t=Math.log1p(Math.abs(v)*n*n)/Math.log1p(other?6:14);
        const rgb=ramp(other?(v<0?low:high):heat,t);
        ctx.fillStyle="rgb("+rgb.join(",")+")";
        ctx.fillRect(Math.round(left),Math.round(top),Math.round(left+step)-Math.round(left),
                     Math.round(top+step)-Math.round(top));
      }
    }
    ctx.restore();
  }
  function map(canvas, field, {other=null,zoom=false}={}) {
    const f=frame(canvas,zoom);
    layer(f,field,other);
    mark(f,other?"error":"map");f.ctx.restore();
  }
  function samples(canvas, points, {zoom=false,field=null,emphasize=true,crossings=[],probes=[]}={}) {
    const f=frame(canvas,zoom), {ctx,width,x,y}=f;
    if (field) layer(f,field,null,.19);
    const dot=width*(zoom ? .005 : .00275);
    ctx.fillStyle="rgba(7,61,69,.50)";
    const hits=[];
    for(let i=0;i<points.length;i+=2){
      const a=points[i], b=points[i+1];
      const u=x(a),v=y(b);
      if(u<0||v<0||u>width||v>width)continue;
      if (emphasize && root.Milano.inside(a,b)) { hits.push([u,v]); continue; }
      ctx.fillRect(u-dot/2,v-dot/2,dot,dot);
    }
    mark(f,"map");
    if(crossings.length){
      ctx.save();
      ctx.strokeStyle="#5e389d";ctx.lineWidth=width*.0045;ctx.lineCap="round";
      ctx.setLineDash([width*.009,width*.006]);
      for(const i of crossings){
        ctx.beginPath();
        ctx.moveTo(x(points[2*i-2]),y(points[2*i-1]));
        ctx.lineTo(x(points[2*i]),y(points[2*i+1]));ctx.stroke();
      }
      ctx.setLineDash([]);
      for(const i of crossings)for(const j of [i-1,i]){
        ctx.beginPath();ctx.arc(x(points[2*j]),y(points[2*j+1]),width*.005,0,Math.PI*2);
        ctx.fillStyle="#fff";ctx.fill();ctx.lineWidth=width*.0028;ctx.stroke();
      }
      ctx.restore();
    }
    const r=dot*(hits.length<25?2.2:1.05);
    ctx.fillStyle="rgba(211,54,12,.85)";
    for(const [a,b] of hits){
      ctx.beginPath();ctx.arc(a,b,r,0,Math.PI*2);ctx.fill();
    }
    for(const p of probes){
      const [a,b]=p.mapped_midpoint,u=x(a),v=y(b),d=width*.011;
      ctx.beginPath();ctx.moveTo(u-d,v);ctx.lineTo(u,v-d);ctx.lineTo(u+d,v);ctx.lineTo(u,v+d);ctx.closePath();
      ctx.fillStyle="#1454c8";ctx.fill();ctx.lineWidth=width*.0028;ctx.strokeStyle="#fff";ctx.stroke();
    }
    ctx.restore();
  }
  function cell(x,y,zoom,n) {
    const span=zoom ? .43 : 2;
    const px=(x-.5)*span+(zoom?disk[0]:0);
    const py=(.5-y)*span+(zoom?disk[1]:0);
    return [Math.max(0,Math.min(n-1,Math.floor((px+1)*n/2))),
            Math.max(0,Math.min(n-1,Math.floor((py+1)*n/2)))];
  }
  root.Maps={map,samples,cell};
})(globalThis);
