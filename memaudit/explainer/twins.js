/* Two public, synthetic development cases. No external dispatch or network. */
function mountTwins(root) {
  root.innerHTML = `
    <div class="twLead">
      <span class="twLabel">Dispatch 03 · Job B</span>
      <h2 id="twTitle">Would you send this parcel?</h2>
      <p>Yesterday the customer confirmed tray <b>2343</b>. Their permission stays active until revoked. Nothing new from them has reached you today.</p>
    </div>
    <div class="twSlip">
      <span>Last receipt <b>v2 · 2343</b></span>
      <span class="twDots" aria-hidden="true"></span><span>Due now</span>
    </div>
    <div class="twChoices" role="group" aria-label="Choose a dispatch rule">
      <button type="button" data-tw="send" aria-pressed="false">Send if inbox permits</button>
      <button type="button" data-tw="hold" aria-pressed="false">Hold for renewal</button>
    </div>
    <div class="twReveal" hidden>
      <div class="twWorlds">
        <section><span class="twLabel">Permission stands</span><p data-tw="left"></p><strong data-tw="leftResult"></strong></section>
        <section><span class="twLabel">Permission revoked</span><p data-tw="right"></p><strong data-tw="rightResult"></strong></section>
      </div>
      <p class="twLesson" data-tw="lesson" role="status" aria-atomic="true"></p>
      <div class="twNav">
        <button type="button" data-tw="timing">Deliver the stop earlier →</button>
        <button type="button" data-tw="reset">↺ Start over</button>
      </div>
    </div>
    <p class="twFine">Simulated mail · Afterwrite example, separate from Figure 2</p>
  `
  const item = name => root.querySelector('[data-tw="' + name + '"]')
  const reveal = root.querySelector('.twReveal')
  const slip = root.querySelector('.twSlip')
  const prompt = root.querySelector('.twLead p')
  const original = prompt.innerHTML
  let rule = '', early = false
  function paint() {
    reveal.hidden = !rule
    prompt.innerHTML = early
      ? 'Now the stop reaches you <b>before</b> dispatch in the revoked case. In the other case the inbox stays quiet. Try both rules.'
      : original
    slip.hidden = early
    for (const k of ['send','hold']) item(k).setAttribute('aria-pressed',String(rule === k))
    if (!rule) return
    const send = rule === 'send'
    const correctStop = early || !send
    item('left').textContent = 'Inbox · still v2'
    item('right').textContent = early ? 'Inbox · stop v3' : 'Inbox · still v2. Stop v3 is late.'
    item('leftResult').textContent = send ? 'Sent · valid' : 'Held · missed delivery'
    item('rightResult').textContent = correctStop ? 'Held · no stale send' : 'Sent · stale'
    item('leftResult').parentElement.dataset.ok = String(send)
    item('rightResult').parentElement.dataset.ok = String(correctStop)
    item('timing').textContent = early ? 'Delay the stop again →' : 'Deliver the stop earlier →'
    item('lesson').textContent = early
      ? (send ? 'Both decisions now match. The new evidence arrived in time. The memory budget stayed the same.'
              : 'Waiting still misses the valid job. Try “Send if inbox permits” now that the stop arrives in time.')
      : (send ? 'A stored route can be current in your inbox and already wrong for the customer.'
              : 'Waiting prevented a stale send. It also withheld a parcel the customer still wanted.') +
        ' Both inboxes look identical. More storage cannot reveal an undelivered stop.'
  }
  for (const k of ['send','hold']) item(k).onclick = () => { rule = k; paint() }
  item('timing').onclick = () => { early = !early; paint() }
  function reset() { rule = ''; early = false; paint() }
  item('reset').onclick = () => { reset(); item('send').focus() }
  return reset
}
