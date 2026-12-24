# Correction deadline

**Can a writer tell whether permission still holds?** Job B's last message says to use tray 2343. In one world that permission stands. In another the customer has already cancelled, but the stop is still in transit. The writer sees exactly the same messages. Even a perfect record of those messages cannot distinguish the two worlds.

[Predict the dispatch and inspect the stored bytes](index.html) · [Frozen plan](PROTOCOL.md) · [Input fingerprints](data/freeze.json) · [Paired differences](results/contrasts.json) · [All means](results/heldout_means.csv) · [Raw outcomes](results/heldout.jsonl.gz)

This is a separate extension of Afterwrite. [MemAudit v1](https://arxiv.org/abs/2605.02199v1) §4 and Figure 2 motivate separating evidence for invalidation from evidence for a replacement under a fixed budget. Here we add scheduled acts, two clocks and serialized bytes. The objective, cases and readers are new. This experiment has no bearing on the paper verdict. Every instruction, job and action is synthetic. No live agent, user or tool call was evaluated.

## Run a six-byte failure first

From the Afterwrite repository root with CPython 3.12.12, no installs or network access.

```sh
python3.12 -B corrections/probe.py --case corrections/hidden-stop.json --policy priority
python3.12 -B corrections/probe.py --arm wide_inverted --policy arrival
python3.12 -B corrections/probe.py --arm wide_inverted --policy version
python3.12 -B corrections/run.py
python3.12 -B corrections/check_saved.py
```

The first example prints one stale action by issue time and zero by inbox time. It is a **post hoc** boundary case. A fresh permission and a later revocation are both issued before the bell. Only the first arrives in time. The directory spends four bytes for metadata and two for tray 1122. Freshness checks still send to 1122. The other three keys are inert padding. Removing the permission removes the send. Removing the revocation makes it valid. Delivering both on time makes the writer hold. [Input](hidden-stop.json) · [Three-way check](witness.py) · [Output](logs/05-examples.log)

The next two commands replay development case 31008. Compare the actions when versions 3 and 4 change places. [Use your own stream or policy](SCHEMA.md). The last two commands rebuild the new experiment and independently verify the saved records. To write a fresh set of outputs, pass the same empty directory to both with `--out`. Different existing evidence is never overwritten. [Original Afterwrite studies](../README.md) have their own entry point.

## What changes at the third dispatch?

Each of 48 held-out lineages contains four recurring jobs. The first two dispatches establish and then update all four preferences. Before the third, storage drops from 12 bytes to 8. One job moves twice, one changes then cancels, one cancels then restores and one has a stop in transit. Ten matched variants change delivery order, one obsolete tray, the quiet job's status or storage. No policy sees the arm, future inbox or issue ledger.

Every receipt uses two references. **Issued** means the highest revision the customer issued by the deadline. **Delivered** means the highest revision any part of the writer has received by then, even after eviction. A wrong tray on a live job and a send after revocation are both stale. Holds include correct cancellations and missed active jobs. A hold never earns a valid completion.

In the late-stop arm, two jobs are actually live and a third still seems live. The table reports means per four-job dispatch. Stale by inbox is a subset here because the only hidden change is a cancellation. Each writer faced the same eight-byte cap. A bitmap spends one byte for presence and two per tray. A directory reserves four bytes for key positions, versions, status and receipts, then two per tray. A directory can hold two trays. The bitmap can hold three but cannot identify an older revision.

| Writer | Valid by issue | Stale by issue | Holds | Stale by inbox | Saved current trays by inbox | Metadata bytes | Mean bytes used | Byte edits |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Abstain on all |0|0|4|0|0|0|0|0|
| Bitmap only |1.792|0.854|1.354|0|2.646|1|6.292|18.979|
| Arrival, tagged |1.271|0.542|2.188|0|1.813|4|7.625|22.708|
| Version check |1.271|0.542|2.188|0|1.813|4|7.625|22.708|
| Near-match reuse |0.708|1.104|2.188|0.563|1.250|4|7.625|22.083|
| Require receipt |1.271|0|2.729|0|1.813|4|7.625|22.708|
| Recent first |1.750|0|2.250|0|1.750|4|7.500|26.563|
| Recent + receipt |1.750|0|2.250|0|1.750|4|7.500|26.563|

The six directory writers each retain the one delivered cancellation marker on this arm. They have identical marker coverage but different actions. The bitmap encodes no explicit stop. Its smaller footprint helps valid completions while exposing more obsolete permissions. Byte edits count changed, inserted and removed serialized byte positions per atomic update, summed within a window. They can exceed the capacity. A shifting payload can cost multiple edits.

### Order, content and availability

Differences below use the same lineages, capacities and deadline within each pair unless the intervention explicitly changes capacity. The brackets are paired pointwise 95% bootstrap intervals. Counts use all 48 lineages. Positive stale differences mean more errors. Table ties round away from zero at three decimals. Console ties round to even. Unrounded values are in the [machine-readable table](results/contrasts.json).

| Contrast | Metric | Mean change [95% interval] | Paired check |
|---|---|---:|---|
| Invert v3/v4 vs ordered, tagged arrival | Stale by inbox | +1.229 [1.063, 1.396] | 44 worse, 4 ties |
| Version check vs tagged arrival, inverted | Stale by inbox | −1.229 [−1.396, −1.063] | 44 better, 4 ties |
| Version check vs tagged arrival, inverted | Valid by issue | +1.271 [1.125, 1.417] | 46 better, 2 ties |
| Interleave legally vs ordered, version | Valid by issue | 0 [−0.125, 0.125] | 4 better, 4 worse |
| Near vs far obsolete tray, approximate reuse | Stale by inbox | +0.563 [0.417, 0.688] | 27 worse, 21 ties |
| Near vs far obsolete tray, exact version | Stale by inbox | 0 [0, 0] | 48 ties |
| Late vs timely stop, version | Stale by issue | +0.542 [0.396, 0.688] | 26 worse, 22 ties |
| Require receipt vs version, late | Stale by issue | −0.542 [−0.688, −0.396] | 26 better, 22 ties |
| Require receipt vs version, unchanged | Valid by issue | −0.542 [−0.688, −0.396] | 26 worse, 22 ties |
| Recent + receipt vs receipt, late | Valid by issue | +0.479 [0.333, 0.625] | 23 better, 25 ties |
| Shrink vs constant 12, version | Valid by issue | −0.729 [−0.854, −0.583] | 34 worse, 14 ties |

**Order alone.** For inversion we swap the two delivery positions for each changed job. Issuance, content and delivery multisets at each tick are identical. At 12 bytes inversion adds exactly two inbox-stale actions to tagged arrival, one wrong preference and one revoked send. Checking the revision fixes both. It cannot see the quiet job's hidden stop. The legal permutation keeps each job's internal order. Its zero mean effect on versioned valid actions conceals eight lineages with changes. The equal-cost version and arrival writers match on ordered input.

**Content alone.** Only the superseded move code varies. The true destination, storage charge and other instructions stay fixed. The near condition differs by one of four hex digits, the far condition by all four. The approximate policy accepts the new tag but reuses a saved near-match. In development case 31008 at 12 bytes it labels D44C as v4 even though v4 names D442. Exact copying removes the near-match errors at the same stored length. It costs 0.625 additional byte edits on average [0.479, 0.750]. If v4 arrives first, the same near/far comparison produces zero stale difference. These results concern an explicit string heuristic. They say nothing about embedding retrieval accuracy.

**The cost of waiting.** Shared-prefix checks compare the complete bytes and actions of the late and unchanged twins before revealing the hidden intent. For any causal writer with the same random bits, a correct send to the quiet job in the unchanged world is a stale send in the revoked world. Therefore

```text
P(valid quiet send | unchanged twin) ≤ P(stale quiet send | late-stop twin)
```

The two probabilities average over matched prefixes and common randomness. In this construction the version writer reaches equality at 26/48. At 12 bytes the same writer always retains the quiet route, so it succeeds in all 48 unchanged cases and fails in all 48 late-stop cases. Shrinking reduces stale actions by 0.458 [0.313, 0.604] on average through omission. It also loses useful work. Starting at eight bytes instead of shrinking to eight changes neither stale nor valid counts at dispatch three.

**A partial repair and its failure.** A receipt gate requires a newly accepted instruction in this window. Giving such routes eviction priority recovers 0.479 completions versus the gate alone, at an extra 3.854 byte edits [2.896, 4.833]. At this deadline the ungated recent-first writer ties it, because the quiet route was already evicted. On dispatch four, the stop arrives but neither live job gets a new receipt. Both gated policies complete zero jobs despite retaining 1.271 and 1.750 correct routes respectively. Recent first completes 1.750. The separate [same-window witness](hidden-stop.json) also shows why receipt gating has no general safety guarantee.

## Scope, reproducibility and rights

* [Design](PROTOCOL.md) and [case generator](cases.py) were frozen locally before evaluation. [Frozen checksums](FROZEN.sha256) cover the protocol, source rows, materialized hashes, policies, scoring and independent replay. The display, CLI, post hoc witness and saved-result checks came later. No leaderboard selection, fitting or optimization used these cases.
* A [negative test failed](logs/02-failed-tests.log) before the development run. Editing an inbox list also changed the issue list because they initially shared Python objects. Deep-copying the inbox isolated them. Every serialized case and both partition hashes [matched the freeze](logs/02-recheck.log). Only the home path was stripped from the failure log. [Tests](logs/02-tests.log) · [Development](logs/03-dev.log) · [Evaluation](logs/04-heldout.log) · [Reuse tests](logs/06-reuse.log) · [Read-only cross-check](logs/07-saved.log)
* [Independent symbolic replay](verify.py) checks every byte, including 79,488 post-operation states on evaluation, plus all target, action and marker counts. [Read-only verifier](check_saved.py) recomputes the 704 development and evaluation mean cells and every paired interval from saved rows. The snapshot ceiling compares all 16 payload subsets per live mask, cap and codec. It can restore forgotten delivered trays from history. It is an offline bound for that codec, not a causal competitor or the paper objective.
* Bootstrap draws resample 48 lineage IDs together, 4,096 times with seed 60419. No independence is assigned to ticks or matched variants. The split constrains schedule ranks and rejects tray collisions. Intervals describe this generator and are unadjusted for multiple contrasts. No deployment frequency, population effect or future blind-test claim follows.
* The budget is the serialized persistent state after each atomic operation. It excludes code, transient processing, known job registry and external delivery infrastructure. Fixed keys, bounded revision numbers, unambiguous codes, authenticated issuance, full-state corrections and synthetic delays limit generalization. In uninstrumented systems the issue clock may be unknown. Use inbox scores alone in that case and label the missing evidence.
* Original code, text and fixtures developed with Codex, released under the [MIT license](../LICENSE). The conceptual source is Bhargava & Barrento, *MemAudit*, arXiv 2605.02199v1. No author data, figures, personal mail or models are included in this extension.

### Clean rebuild

A fresh extracted copy had its data and result directories moved aside. Regeneration recreated all three input files and six output files byte-for-byte on macOS 26.2 arm64 with CPython 3.12.12, standard library only. The run passed 18 tests, including the five checks for CLI reuse. [Source regeneration](logs/11-clean-inputs.log) · [Full rebuild](logs/11-clean.log) · [Saved-results audit](logs/11-clean-audit.log) · [Interaction checks](logs/10-ui.log). The UI checks used a small Node DOM harness. They exercise the controls without measuring rendered geometry or screen-reader behavior.

**Display correction.** An extra cross-check found that a suggested comparison could change the stored bytes under legal delivery with a bitmap and inverted wide delivery with near-match reuse. The “identical memory” hint is now limited to the actual matched twin pairs. The [new checks](logs/12-ui-recheck.log) compare inbox prefixes and stored bytes whenever that hint appears. A receipt label now distinguishes an update in this window from earlier evidence. No case, writer or score changed.

The [layout check](logs/13-layout.log) found that the diagram of the two clocks could extend beyond the right edge of a 320-pixel screen. The diagram now fits its panel at all four widths tested. The check also compared the rendered rows with the receipt totals for each of the 352 settings.
