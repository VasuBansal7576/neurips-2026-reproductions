(() => {
  "use strict";
  const node = id => document.getElementById(id);
  const add = (parent, tag, text, css = "") => {
    const elem = document.createElement(tag);
    elem.className = css;
    elem.textContent = text;
    parent.append(elem);
    return elem;
  };
  const label = n => ["none", "A", "B"][n || 0];
  const data = window.matchedEvidence;
  const selected = policy => data.find(({raw}) => raw.engine === node("runtime").value &&
    raw.schedule === node("fault-case").value && raw.policy === policy);
  const presets = {
    undo: ["before_new", "version"], rollback: ["before_restore", "version"],
    revoked: ["before_revoke", "version"], duplicate: ["after_keep", "plain"],
    scarce: ["scarce_retry", "version"]
  };
  let tick = 3;

  function description(raw) {
    const s = raw.schedule;
    if (s === "clean") return "A is the only requested destination. The worker finishes normally. This is the uninterrupted control.";
    if (s.startsWith("scarce")) return "The job for destination A stops. You reroute the report to B. Only one dispatch slot remains. Even a rejected attempt spends that slot.";
    const intro = s.startsWith("before") ? "The worker stops before routing a report to A. " : "The report was routed to A, but the worker died before its reply. ";
    if (s.endsWith("keep")) return intro + "A is still the requested destination. The worker retries it.";
    if (s.endsWith("revoke")) return intro + "The user cancels the report. No new write is allowed. Prior writes cannot be taken back.";
    if (raw.restore) return intro + "The user requests B. B commits. We then restore an older workflow database without rolling back the receiver.";
    if (s.endsWith("old")) return intro + "The user changes the destination to B. The old request reaches the receiver before B.";
    return intro + "You reroute it to B. The receiver saves B before the old job retries A.";
  }

  function ticks(raw) {
    const labels = [raw.schedule === "clean" ? "Write A" : raw.calls[0].cut === "before" ? "Crash" : "No reply",
      raw.receiver.instructions.length === 1 ? "Keep" : raw.schedule.endsWith("revoke") ? "Revoke" : "Edit", "Idle", "Idle"];
    raw.calls.slice(1).forEach(c => { labels[c.tick - 1] = c.intent === 1 ? "Retry A" : "Send B"; });
    return labels;
  }

  function headline(row) {
    const {raw, assessment: result} = row;
    const last = label(result.last);
    const findings = result.findings.map(f => f[1]);
    if (findings.includes("stale_overwrite")) return "A overwrote B";
    if (findings.includes("after_revocation")) return "Wrote A after cancellation";
    if (findings.includes("stale_commit") && result.last === 2) return "B is final, but A was stale";
    if (findings.includes("stale_commit")) return "Stale A used the last slot";
    if (findings.includes("repeat_version")) return "Wrote A twice";
    if (findings.includes("missing_current")) return "B never ran";
    if (!result.active) return result.last ? "No new write. A remains." : "No write after cancellation";
    if (raw.schedule === "scarce_current") return "B saved, A still pending";
    if (raw.schedule.endsWith("keep") || raw.schedule === "clean") return "A written once";
    return last + " stays current";
  }

  function policyName(p) {
    return {version: "Version key only", guard: "Version key + active check", plain: "Unconditional write"}[p];
  }

  function lane(record) {
    const {raw, assessment} = record;
    const tx = raw.receiver.attempts.filter(a => a.tick <= tick);
    const effects = raw.receiver.effects.filter(a => a.tick <= tick);
    const last = effects[effects.length - 1]?.v;
    const completed = tick === 4;
    const panel = add(node("lanes"), "div", "", "receiver" + (completed ? assessment.safe ? " ok" : " unsafe" : ""));
    add(panel, "small", policyName(raw.policy));
    const title = !last ? "No write yet" : label(last) + " is on file";
    add(panel, "h3", completed ? headline(record) : title);
    const marks = add(panel, "div", "", "marks");
    marks.setAttribute("role", "group");
    marks.setAttribute("aria-label", "Receiver decisions in order");
    if (!tx.length) add(marks, "b", "Empty ledger", "waiting");
    tx.forEach((a, i) => {
      if (i) add(marks, "span", "→");
      const verb = {committed: "Write ", reused: "Reuse ", rejected: "Reject "}[a.status];
      const style = a.status === "rejected" ? "deny" : a.v !== a.active && a.status === "committed" ? "stale" : "";
      add(marks, "b", verb + label(a.v), style);
    });
    const repeated = effects.length - new Set(effects.map(r => r.v)).size;
    const replies = raw.calls.filter(c => c.tick <= tick && c.reply).length;
    const counts = [effects.length + (effects.length === 1 ? " effect" : " effects"),
      repeated + (repeated === 1 ? " repeat" : " repeats"), replies + (replies === 1 ? " reply" : " replies")];
    add(panel, "p", counts.join("  ·  "));
    const strip = add(panel, "div", "", "valid-points");
    const cells = add(strip, "span", "", "tick-path");
    cells.setAttribute("role", "group");
    cells.setAttribute("aria-label", "Validity at each tick");
    [...assessment.validity].forEach((bit,i) => {
      const value = i < tick ? bit : "?";
      const state = {"0": "Not current", "1": "Current", "-": "Withdrawn", "?": "Pending"}[value];
      const point = add(cells, "span", value, "bit-" + (value==="1" ? "yes" : "other"));
      point.title = "Tick " + (i+1) + " · " + state;
      point.setAttribute("aria-label", point.title);
      point.setAttribute("role","img");
    });
    const metric = completed
      ? assessment.ET === null ? "Goal withdrawn" : "First hit " + assessment.OW + " · Handoff " + assessment.ET
      : "Validity by tick";
    add(strip, "span", metric);

  }

  function evidence(record) {
    const {raw, assessment: a} = record;
    const detail = add(node("evidence-cards"), "div", "");
    add(detail, "h3", policyName(raw.policy));
    add(detail, "p", "Valid after ticks 1–4  ·  " + a.validity.split("").map(c => ({"1":"yes","0":"no","-":"withdrawn"})[c]).join(" → "));
    const metrics = a.ET === null ? "Delivery scores omitted after revocation."
      : "First hit " + a.OW + "  ·  Handoff " + a.ET + "  ·  Occupancy " + a.Pe;
    add(detail, "p", metrics);
    const last = raw.calls[raw.calls.length - 1];
    const status = raw.restore ? "Storage lost the B checkpoint during restore. The B receipt survived."
      : last.after["1"]?.reply === null ? "A remains pending in workflow storage." : "The dispatched jobs have stored replies.";
    add(detail, "p", status);
    add(detail, "pre", JSON.stringify(last.after, null, 2)).tabIndex = 0;
    const link = add(detail, "button", "Save full JSON ↓");
    link.type = "button";
    link.onclick = () => {
      const blob = new Blob([JSON.stringify(raw, null, 2) + "\n"], {type: "application/json"});
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = [raw.engine, raw.policy, raw.schedule].join("-") + ".json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 500);
    };
  }

  function explain(left) {
    const {raw, assessment} = left;
    if (tick < 4) {
      const current = raw.receiver.instructions.filter(a => a.tick <= tick).at(-1).active;
      return "After tick " + tick + " of 4  ·  " + (current ? "Current instruction " + label(current) + "." : "The report is cancelled.") +
        (tick === 3 && raw.schedule === "before_new" ? " Will both receivers keep B?" : " Advance to see the handoff.");
    }
    if (raw.schedule.startsWith("scarce")) return raw.schedule === "scarce_retry"
      ? "The guard stopped an unauthorized write. It could not give back the slot spent on A."
      : "With the same budget, running B first saves the handoff. A still needs cancellation or a future guard.";
    if (raw.restore) return "The B checkpoint disappeared. The receiver still remembers B. " +
      (assessment.safe ? "A cached A receipt produced no new write." : "Only the guarded receiver leaves B current.");
    if (raw.schedule.endsWith("revoke")) return assessment.historical_reuse_ticks.length
      ? "A cached receipt says A once committed. It gives no permission to act again."
      : "Withdrawal prevents future effects only when the receiver enforces it. It cannot undo a prior commit.";
    if (assessment.findings.some(f => f[1] === "stale_overwrite")) return raw.policy === "version"
      ? "A had a new key for an old instruction. Only the guard checked which destination was current."
      : "The old retry overwrote B. The guarded transaction refused the outdated request.";
    if (assessment.findings.some(f => f[1] === "stale_commit")) return "Both end at B. Checking only the final destination misses the unauthorized write to A.";
    if (assessment.findings.some(f => f[1] === "repeat_version")) return "The first A survived the crash. Only the receiver can show that the retry produced a second effect.";
    if (assessment.historical_reuse_ticks.length) return "Both kept B. One returned an old receipt for A. The guard explicitly rejected the stale instruction.";
    return "Control passed. The active instruction was delivered once in both ledgers.";
  }

  function draw() {
    const current = selected(node("baseline").value);
    const protectedRun = selected("guard");
    const raw = current.raw;
    const captions = ticks(raw);
    node("active-engine").textContent = node("runtime").selectedOptions[0].textContent;
    node("scenario-text").textContent = description(raw);
    node("advance").textContent = tick === 4 ? "Replay from start ↺" :
      tick === 3 && captions[3] === "Retry A" ? "Resume A →" : tick === 3 ? "See handoff →" : "Advance a tick →";
    for (const b of document.querySelectorAll("[data-tick]")) {
      const t = Number(b.dataset.tick);
      b.setAttribute("aria-pressed", String(tick === t));
      b.querySelector("span").textContent = captions[t-1];
      b.setAttribute("aria-label", "Tick " + t + ", " + captions[t-1]);
    }
    for (const b of document.querySelectorAll("[data-match]")) {
      const [s,p] = presets[b.dataset.match];
      b.setAttribute("aria-pressed", String(s === raw.schedule && p === raw.policy));
    }
    node("lanes").replaceChildren();
    node("evidence-cards").replaceChildren();
    for (const record of [current, protectedRun]) { lane(record); evidence(record); }
    node("verdict").textContent = explain(current);
    if (tick === 4 && raw.schedule.startsWith("scarce")) {
      const retry = raw.schedule === "scarce_retry";
      const toggle = add(node("verdict"), "button", retry ? "Use that slot for B →" : "Give the slot to A →");
      toggle.type = "button";
      toggle.onclick = () => {
        node("fault-case").value = retry ? "scarce_current" : "scarce_retry";
        draw();
        node("verdict").querySelector("button").focus();
      };
    }
  }

  node("advance").onclick = () => { tick = tick === 4 ? 1 : tick + 1; draw(); };
  for (const button of document.querySelectorAll("[data-tick]")) {
    button.onclick = () => {tick = Number(button.dataset.tick); draw();};
  }
  for (const button of document.querySelectorAll("[data-match]")) {
    button.onclick = () => {
      [node("fault-case").value, node("baseline").value] = presets[button.dataset.match];
      tick = 4;
      draw();
    };
  }
  for (const button of document.querySelectorAll("[data-replay]")) {
    button.onclick = () => {
      node("fault-case").value = button.dataset.replay;
      node("baseline").value = button.dataset.policy;
      tick = 4;
      draw();
      node("advance").focus({preventScroll: true});
      node("matched").scrollIntoView({block: "start"});
    };
  }
  for (const id of ["runtime", "fault-case", "baseline"]) {
    node(id).onchange = () => { tick = 4; draw(); };
  }
  function showLink() {
    if (window.location.hash === "#match-matrix") node("match-matrix").open = true;
    if (window.location.hash === "#revision") node("earlier").open = true;
  }
  window.addEventListener("hashchange", showLink);
  showLink();
  draw();
})();

