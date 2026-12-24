// Separate direct exhaustive enumerator for the static Space. Each terminal
// selection is evaluated from the clipped unit totals. No stored optimum enters.
function certify([weights,rows]) {
  const groups=Array.from({length:7},()=>[])
  for(const [g,cost,flag,units] of rows) groups[g].push({cost,flag,units})
  const full=Array(17).fill(0), restricted=full.slice()
  const state=weights.map(()=>0)
  function visit(g,left,banned) {
    if(g===7) {
      let value=0
      for(let j=0;j<weights.length;j++) value+=weights[j]*Math.min(1,state[j])
      full[16-left]=Math.max(full[16-left],value)
      if(!banned) restricted[16-left]=Math.max(restricted[16-left],value)
      return
    }
    visit(g+1,left,banned)
    for(const row of groups[g]) {
      if(row.cost>left) continue
      for(const [id,f] of row.units) state[id]+=f
      visit(g+1,left-row.cost,banned||row.flag)
      for(const [id,f] of row.units) state[id]-=f
    }
  }
  visit(0,16,false)
  return [2,4,8,16].map(b=>{
    const f=Math.max(...full.slice(0,b+1)),r=Math.max(...restricted.slice(0,b+1))
    return [f,r,r/f]
  })
}
