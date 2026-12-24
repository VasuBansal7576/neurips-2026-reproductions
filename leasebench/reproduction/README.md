---
title: One Goal, Three Optimal Policies
emoji: 🌉
colorFrom: green
colorTo: blue
sdk: static
app_file: index.html
pinned: false
license: mit
short_description: Exact policy certificates and 864 deadline simulations
tags:
  - arxiv:2605.06145
  - neurips-2026
  - reinforcement-learning
---

# One goal, three optimal policies

[LeaseBench lab](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/leasebench-lab) · [LeaseBench dataset](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/leasebench-benchmark) · [River explainer](https://huggingface.co/spaces/Neurips-2026-MLIntern-Repro/same-river-three-answers) · [Agent sessions](https://huggingface.co/datasets/Neurips-2026-MLIntern-Repro/leasebench-trace)

**Verified for the assigned finite specialization.** With the same transitions and starting state, the three objectives have pairwise disjoint sets of optimal routes. Two winners start with the same move. Both the distinction and the qualification matter for checking implementations.

[Modirshanechi, Eysenbach, Dayan and Schulz, *Unifying Goal-Conditioned RL and Unsupervised Skill Learning via Control-Maximization*, v2](https://arxiv.org/abs/2605.06145v2) · Section 4, Eqs. 6–11, Proposition 4.1 and [Appendix D.1, Eqs. 55–58](https://arxiv.org/pdf/2605.06145v2#page=22) · [assigned card](https://neurips-2026-mlintern-repro-papers.static.hf.space/index.html#2605.06145)

## Rerun offline

From the root of a copy, run **`python3 reproduce.py`**. Python standard library only. The static page recomputes the score matrix at hundredth increments. The Python command runs the exact verifier, adversarial checks, unit tests, factorial simulation, follow-up and both SVG plots. It rewrites `results.json`, the generated files in `results/` and `OUTPUTS.sha256`. Save the original manifest elsewhere before comparing. Each result is deterministic. Runtime is logged separately.

Reference environment was CPython 3.9.6, macOS 26.2 arm64, Apple M4 CPU with 16 GiB unified memory. One full run took 22.75 s wall time with maximum resident size 45,154,304 bytes. No GPU, training, datasets, services, package installation, seeds or Modal runs. The optional Dockerfile describes a portable interpreter target and was not executed. [Run history](logs/README.md) · [full output](logs/06-full.log) · [provenance](PROVENANCE.md) · [protocol fixed before extension runs](PROTOCOL.md).

## What was reproduced

The paper gives a symbolic existence argument, with no author measurement at these rational parameters. The event specifies the completion and numerical targets below. The measured column comes from an independent implementation. There is no fitted tolerance, averaging over runs or sampling uncertainty. All nine entries match exactly.

| Objective | Paper route, Eqs. 55–57 | Assigned scores (J, FJ, FFF) | Reproduced (J, FJ, FFF) | Best − runner-up | Max absolute Bellman residual |
|---|---|---|---|---|---|
| Pe(γ) | FFF | .3600, .3250, .4225 | 9/25, 13/40, 169/400 | 1/16 | 0 |
| ET(2) | FJ | .3600, .5000, 0 | 9/25, 1/2, 0 | 7/50 | 0 |
| OW(2,γ) | J | .3600, .3250, 0 | 9/25, 13/40, 0 | 7/200 | 0 |

Start at s1 with commanded goal g. Each F advances one edge along s1 → s2 → s3 → g. J from s1 succeeds with p = 9/25, from s2 with q = 1/2. A miss goes to T. At s3 only F is legal. Both g and T self-loop. The first scored state is S₁. Fix K = 2 and γ = 13/20. This conditional witness is enough to separate the policies for a start and goal with positive support. It does not estimate an average return over all goals.

- **Pe** sums (1−γ)γ^(t−1) times the probability of occupying g over t ≥ 1. A successful arrival at τ contributes γ^(τ−1), by summing its absorbing tail. The scores are (p, γq, γ²). Staying at g gives value one. A failure contributes zero forever.
- **ET** measures P(S₂ = g). An early hit remains there. The scores are (p, q, 0).
- **OW** pays γ^(τ−1) once at the first hit through step two. The scores are (p, γq, 0). No continuation reward follows a hit.

At s2, Pe prefers F since .65 > .50. ET prefers J since .50 > 0. OW jumps at s1 since .36 > .325. Even though OW's Bellman-optimal continuation at s2 is J, the start-optimal OW policy can choose anything legal there. A table that forces that continuation would reject valid certificates.

### Independent checks

`solve.py` backs up the explicit transition graph and eliminates the infinite tail analytically. `verify.py` imports no solver code. It checks the graph, recomputes path scores from first-entry masses, checks every listed action value and argmax set, and tests a submitted policy's start value. Run it separately with `python3 verify.py inputs/fixture.json results/certificate.json`. To issue a new proof use `python3 solve.py > alternative.json`. Edit the probability strings in the policy maps to test alternatives. The input family is deliberately fixed except for p, q and γ.

With jump probabilities a at s1 and b conditional on reaching s2, the route weights are a, (1−a)b and (1−a)(1−b). They form a simplex even for randomized history-dependent behavior because each nonterminal decision has just one reaching history. Maximizing a linear combination permits exactly the mixtures supported on winning routes. Gaps compare the best two **routes**, counting a top tie as zero. Arbitrarily small random deviations can have arbitrarily small regret.

For 0 ≤ p,q ≤ 1 and 0 ≤ γ < 1 the disjoint regime is exactly **γq < p < min(q, γ²)**. ET and OW must choose different jumps, which requires γq < p < q. Then only FFF remains for Pe, requiring γ² > p. These inequalities imply γ > q, giving Eq. 58 when q > 0. With fixed p and q here, .60 < γ < .72. At .60 Pe ties J and FFF. At .72 OW ties J and FJ. At γ = .50 the local comparison at s2 ties for Pe, even though J wins at s1.

[Region audit](results/regions.csv) covers 1,210 rational grid points with 8 disjoint and 170 having a tied best route on at least one objective, plus 18 targeted probes. These counts describe a coarse grid, not the volume of the region. In fact integrating the width min(q, γ²) − γq over q from 0 to γ, split at γ², gives γ³(1−γ)/2. Integrating over 0 ≤ γ ≤ 1 gives **1/40** of the continuous unit cube under independent uniform parameters. The strict boundaries have zero volume. This analytic supplement was derived after the grid check.

`audit.py` tests every pure assignment for each objective, a mixed tie, and ten corruptions including an infeasible unreachable policy, bad gap, false residual and a tiny suboptimal mixture. [Certificate](results/certificate.json) · [exact comparison and aggregates](results.json) · [declared fixture](inputs/fixture.json).

## Original extension · LeaseBench

**Does a saved workflow still deliver a valid result at handoff?** Consider a report requiring evidence and a time-limited receipt. A revision can invalidate both. Interruptions can destroy unsaved evidence while the receipt persists externally. Repeated successful sends may create repeated side effects. This finite simulation has a different state and time model from the paper. It tests scheduler choices. No live agent or framework is measured.

![Handoff and any-hit probabilities for each policy](results/outcomes.svg)

Each cell specifies horizon 4 or 6, action budget 2–4, lease of 2 ticks or the full horizon, block rate 0, ¼ or ½, revision probability 0, ½ or 1, saved evidence on/off, one-success lock per version on/off and γ of .65 or .9. The revision check occurs before the first tick of the second half. A block forces waiting. Collect and send each take one tick and token. Preparation makes acceptance .9 instead of .5. A send consumes preparation. A lease includes its acceptance tick. A repeat is another acceptance for the same version, even after expiry.

The three exact planners know the cell's dynamics. They optimize current validity at handoff, a discounted first hit, or discounted valid occupancy normalized by the finite sum of weights. Ties favor lower expected work then wait, collect, send. The three rules have no hazard estimates. Fast sends on opportunity, eager collects first when feasible, and gate follows eager but delays a send until it could last to handoff. They skip valid or locked versions. Every policy sees the same observations and resource constraints within a cell. Scoring objectives, checkpoint survival and duplicate prevention are separate interventions.

| Scheduler | Valid at handoff | Ever valid | Any repeat | Expected tokens |
|---|---|---|---|---|
| Deadline optimal | 75.30% | 76.20% | 0% | 1.781 |
| First-hit optimal | 30.22% | 81.92% | 0% | 1.669 |
| Occupancy optimal | 48.80% | 80.30% | 6.25% | 2.100 |
| Fast | 46.80% | 80.04% | 5.49% | 2.061 |
| Eager | 46.98% | 80.93% | 2.74% | 2.368 |
| Expiry gate | 65.16% | 74.25% | 0% | 2.223 |

Equal-weight means over the same 864 cells. Cells reuse parameters and some policies ignore γ. Contrasts below are paired changes in handoff probability in percentage points (pp). Win, tie and loss refer to the sign of the stated difference. These are exact design summaries rounded for display. They carry no independent-sample confidence interpretation.

| Contrast | Scope | Mean pp | Min to max pp | Win / tie / loss |
|---|---|---|---|---|
| Deadline − best first-hit tie | 432 durable | +24.89 | 0 to 95 | 400 / 32 / 0 |
| Deadline − best occupancy tie | 432 durable | +28.14 | 0 to 95 | 414 / 18 / 0 |
| Gate − eager | 432 short leases | +36.35 | −0.625 to 95 | 400 / 24 / 8 |
| Gate − fast | 432 short leases | +38.59 | −8.75 to 95 | 404 / 0 / 28 |
| Gate − deadline | 432 short leases | −5.57 | −40 to 0 | 0 / 96 / 336 |
| Durable − volatile, deadline | 432 pairs | +3.43 | 0 to 15.94 | 224 / 208 / 0 |
| Durable − volatile, occupancy | 432 pairs | +0.15 | −7.45 to 11.43 | 32 / 395 / 5 |
| Lock − unlocked, occupancy | 432 pairs | −5.73 | −70 to 40 | 20 / 266 / 146 |
| Updated − frozen, deadline | 432 shortened | +35.63 | 0 to 90 | 344 / 88 / 0 |
| Updated − frozen, gate | 432 shortened | +29.99 | 0 to 95 | 368 / 64 / 0 |

Both prespecified proxy gaps remain positive with deadline-favorable ties. The canonical first-hit planner economizes after success. Its durable-cell gap is 46.29 pp, so over 21 pp depend on tie resolution. Gate's mean gain over eager on short leases comes with 0.289 fewer expected tokens and 5.48 pp less repeat risk. On full leases the two coincide. In the deadline stress test the handoff moves from 6 to 4 immediately before tick 3. Both arms share ticks 1–2, revision stays at 4 and lease length stays fixed.

**Counterexample to equating durability with correctness.** In cells 602 → 606 the occupancy planner's handoff probability drops from 22407/81920 to 3261/16384 when evidence survives blocks. Its own occupancy score increases. The deadline planner improves from 3/4 to 3567/4096. Saving evidence and optimizing the wrong metric can coexist. Similarly the per-version lock prevents repeats and changes how much old work can be renewed. It never changes optimal deadline value on this grid, yet occupancy-driven handoff sometimes rises and sometimes falls. A lock models a service constraint. A repeat could be an intentional renewal.

### A failure boundary and a repair

![Sign of the gate advantage with changing interruption rate](results/boundary.svg)

All eight gate losses to eager have H=4, B=3, L=2, certain revision at tick 3 and h=½. They collapse to a single mechanism. Only when ticks 1 and 2 are both available do the rules enter the new version with different budgets. Eager has one token and sends on the next opportunity. Gate has two and collects on tick 3 if available. If tick 3 is blocked they behave identically. Conditional on all first three ticks being open, gate succeeds with .9(1−h) versus .5. The unconditional difference is **(1−h)³(.4−.9h)**. It changes sign at 4/9 and vanishes at h=1. At ½ it is −1/160.

**Exploratory follow-up.** With two ticks left, no further revision, no valid receipt, an unlocked unprepared send and at least two tokens, L ≥ 2, the alternative is to send now and retry once on failure. Its value .5 + .25(1−h) exceeds .9(1−h) exactly when **h > 3/13**. The adaptive rule uses that switch inside gate. The two thresholds answer different questions. One compares two histories with different remaining resources. The other compares actions with the same budget.

Across 864 cells the switch with the true rate gains 1.18 pp over gate, with 576 wins and 288 ties. Underestimating h by ¼ with clipping gains 1.11 pp on average. Overestimating by ¼ gains 0.54 pp on average but loses in 56 cells, by as much as 15 pp. These are post hoc checks on the same simulator. [Follow-up design](FOLLOWUP.md) · [103 boundary checks](results/boundary.csv) · [every estimate](results/adaptive.csv).

### Reliability and limits

Backward induction uses integer branch masses. To bound handoff scores among all proxy-optimal policies, propagate the smallest and largest handoff continuation over every primary maximizer at each decision, averaging at chance nodes. Induction gives sharp bounds because choices on each observed branch can attain their own extrema. A separate forward pass checks all six metrics and telescopes optimal advantage over visited states for all 5,184 policy-cell pairs. It shares the transition function. A second implementation uses absolute expiry, version ledgers and unmerged histories on a balanced subset of 96 pairs (24,494 leaves). A small exhaustive policy-tree test checks the optimum and tie bounds independently at horizon two.

Checks also cover preservation when h=0, handoff versus any hit for nonexpiring unchanged targets, equal eager and gate outcomes for full leases, zero repeats under locking, and monotonicity of optimal value in tokens and available actions. Every check passed after the [logged initial solver failure](logs/01-fixture.log). Exact evaluation removes sampling error within this model. It cannot establish realistic traffic rates, checkpoint fidelity, partially observed outcomes, true idempotency, calibration or performance on open-ended tasks. Discounted occupancy measures time spent valid. An always-running process is a different property.

[Per-cell scores](results/grid.csv) · [groups](results/groups.csv) · [shortened deadlines](results/deadline.csv) · [history checks](results/paths.csv) · [data dictionary](PROVENANCE.md)

The associated Open Artifact is **LeaseBench**. Its separate LangGraph and SQLite integration test checks whether a retry can duplicate an external effect even when the logical event log matches. The test uses scripted steps and does not enter the paper verdict or simulation estimates. The companion dataset releases all 864 conditions, policy and tie scores, and independent ledgers from 16 recovery and 21 revision cases. The separate teaching demo is **Same river. Three right answers.** This reproduction includes the full executable benchmark independently. Public repository and trace links must be added after publishing.

