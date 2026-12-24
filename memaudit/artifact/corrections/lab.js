'use strict'
const byId = id => document.getElementById(id)
mountTwins(byId('twins'))
const scenarios = {
  late: ['late', 'version', '3'],
  code: ['wide', 'fuzzy', '3'],
  order: ['wide_inverted', 'arrival', '3'],
  gate: ['late', 'priority', '3']
}
const rules = {
  version: 'Each job keeps its highest revision. Earlier letters get space for a tray first.',
  compact: 'Keep a bitmap and the trays. Replace each job on arrival. A cancellation removes the tray.',
  arrival: 'Pay for a revision number on every job but accept each message, including older versions.',
  fuzzy: 'Advance the version but reuse a saved tray if only one character changes.',
  confirm: 'Keep the version-checked store. Act only if the job had an accepted update this window.',
  recent: 'Check versions. Give fresh routes priority over untouched ones, then prefer earlier letters.',
  priority: 'Give fresh routes priority. Also hold any job with no accepted update this window.',
  silent: 'Hold all jobs. No memory cost. No successful deliveries.'
}
const fieldIds = ['arm', 'writer', 'tick']
const buttons = Array.from(document.querySelectorAll('[data-example]'))
const scenario = () => fieldIds.map(id => byId(id).value)
function textElement(tag, value) {
  const node = document.createElement(tag)
  node.textContent = value
  return node
}
function show() {
  const [arm, writer, number] = scenario()
  const index = Number(number) - 1
  const d = demo.arms[arm]
  const r = d.runs[writer][index]
  const {inbox, issued} = d.ledgers[index]
  const messages = d.case.inbox[index]
  const cap = d.case.budget[index]
  byId('rule').textContent = rules[writer]
  for (const b of buttons) {
    b.setAttribute('aria-pressed', String(scenarios[b.dataset.example].every((v,i) => v === scenario()[i])))
  }
  const letters = byId('letters')
  letters.replaceChildren()
  for (const [k, n, tray] of messages) {
    const slip = textElement('span', k + ' v' + n + ' · ' + (tray || 'STOP'))
    if (!tray) slip.className = 'stop'
    letters.append(slip)
  }
  if (!messages.length) letters.textContent = 'No new messages.'
  const jobs = byId('jobs')
  jobs.replaceChildren()
  const ref = ([rev, code]) => 'v' + rev + ' · ' + (code || 'Stopped')
  for (const key of 'ABCD') {
    const sent = r.actions[key]
    const expected = issued[key][1]
    const result = sent ? (sent === expected ? 'Valid' : expected ? 'Wrong tray' : 'Revoked')
                        : expected ? 'Missed' : 'Correct hold'
    const record = r.entries[key]
    const saved = (record.revision ? 'v' + record.revision + ' · ' : '') + record.value
    const tr = document.createElement('tr')
    tr.dataset.tone = sent && sent !== expected ? 'bad' : !sent && expected ? 'miss' : 'good'
    const values = [key, ref(issued[key]), ref(inbox[key]), saved, sent || 'Hold', result]
    const labels = ['Job', 'Issued', 'Received', 'Saved', 'Action', 'Outcome']
    values.forEach((value,i) => {
      const cell = textElement(i ? 'td' : 'th', value)
      if (!i) cell.setAttribute('scope', 'row')
      if (i === 3 && record.revision) {
        const touched = textElement('span', record.fresh ? 'Receipt this window' : 'Earlier receipt')
        touched.className = 'receiptTime'
        cell.append(touched)
      }
      cell.dataset.label = labels[i]
      tr.append(cell)
    })
    jobs.append(tr)
  }
  byId('receipt').textContent = r.bytes + '/' + cap + ' bytes · ' + r.valid + ' valid · ' +
    r.stale + ' stale · ' + r.held + ' held · ' + r.inbox_stale + ' stale by inbox'
  let tip = 'Compare the stored version with the action. A missing tray can force a hold even after a correct update.'
  if (writer === 'silent') tip = 'Silence avoids stale actions and forfeits every valid delivery.'
  else if (index === 3 && (writer === 'confirm' || writer === 'priority'))
    tip = 'No active route was refreshed this window. A receipt rule also withholds valid saved routes.'
  else if (index === 2 && writer === 'fuzzy' && r.actions.D === 'D44C')
    tip = 'D has a current v4 tag but still uses D44C. The last character should be 2. Compare Version check.'
  else if (index === 2 && arm.includes('inverted') && ['arrival','compact'].includes(writer))
    tip = 'Older messages arrive last. Check the cancellation for A and restoration for C, then try Version check.'
  else if (index === 2 && issued.B[1] === null && inbox.B[1] && r.actions.B)
    tip = 'The inbox supports tray 2343. The customer has revoked B.' +
      (['late','wide'].includes(arm) ? ' Switch to No stop at the same capacity to see the identical memory.'
                                     : ' Compare the Late stop and No stop cases at 12 bytes for identical inboxes.')
  else if (index === 2 && arm.includes('steady') && r.actions.B)
    tip = 'Here B is a valid completion. A stop still in transit would produce the very same inbox.'
  else if (index === 2 && writer === 'priority' && arm === 'late')
    tip = 'C and D take both payload slots. Now move to dispatch 4 to see what a receipt rule costs.'
  byId('tip').textContent = tip
  byId('bill').textContent = 'The store uses ' + r.overhead + ' metadata + ' + (r.bytes-r.overhead) +
    ' tray bytes. Peak ' + r.peak + '. This window changed ' + r.edits + ' byte positions across writes.'
  byId('hex').textContent = r.state ? r.state.match(/../g).join(' ').toUpperCase() : 'Empty state'
}
for (const id of fieldIds) byId(id).onchange = show
for (const button of buttons) button.onclick = () => {
  scenarios[button.dataset.example].forEach((value, i) => { byId(fieldIds[i]).value = value })
  show()
}
byId('download').onclick = () => {
  const arm = byId('arm').value
  const blob = new Blob([JSON.stringify(demo.arms[arm].case, null, 2)], {type:'application/json'})
  const anchor = document.createElement('a')
  anchor.href = URL.createObjectURL(blob)
  anchor.download = 'afterwrite-31008-' + arm + '.json'
  anchor.click()
  setTimeout(() => URL.revokeObjectURL(anchor.href), 1000)
}
show()
