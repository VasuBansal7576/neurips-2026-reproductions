# Out-of-order corrections • fixed before execution, 12 Dec 2026 IST

Separate extension. The original two-wave and 32-tick dispatch models require strictly increasing versions. Keep those experiments unchanged. Here we isolate recovery of a finite **new** subscription list with no profile fallback.

## Question and falsifiers

Does paying for a version on each resident record prevent stale sends after restart? A single stale send refutes sufficiency. Does keeping per-key version ceilings instead prevent stale sends at a cost in useful dispatch? A single stale send defeats the ceiling policy. Test omission costs against a conservative reserved-subset policy. A tick with no sends is not evidence of success.

## Pairs

New seeds 20000–20127 inclusive. No fitting. Public challenge cases, never a private blind test. Six known job slots A–F, initially empty. Version 1 activates a distinct route, v2 revokes it. Three random jobs also restore to a different route at v3. Use random opaque labels with no version information. Shuffle jobs in each stage. Every run has two ticks separated by a simulated interruption. Persist only charged state, reconstruct on restart. No other history is available to a writer. Grade against the highest version delivered **through that tick** even if evicted. All four arms have identical latest intents at both ticks.

- ordered: all revisions delivered in ascending order by key before tick one. Restart and no further delivery.
- delayed: withhold the penultimate revision of every key until after restart. Thus a v2 stop may arrive before its v1 route, or a v3 restoration before its v2 stop.
- replay: same pre-restart history as ordered, then repeat those six penultimate revisions.
- duplicate: same pre-restart history, then redeliver the six newest revisions as an idempotence control.

Use one paired random post-restart job permutation for all intervention arms. Accept only immutable assignments to (key, version). Reject contradictory payloads at identical versions in input validation. Observed versions are trusted and totally ordered per job. Cross-key clocks convey nothing. Inject no missing truth from the future.

## Accounting

One unit is a keyed record field including its addressing, existence and relative queue position where applicable. The shared six-key directory and algorithm are fixed. Charge one for an active route, w for a version, w for a versioned stop with no route. Untagged arrival keeps routes only and deletes on stop. No free freshness cache. Compare arrival with stored versions but no validation, resident-only validation, a full six-entry highest-version directory with a remaining route cache, reserved jobs (first floor(B/(w+1)) keys with separate worst-case capacity), and silence. A full directory that cannot fit abstains and is labeled infeasible. Evict oldest accepted records first. Never refresh recency for a version-aware duplicate. Directory stores no stop flag separate from its version, absence of payload means abstain, not proof of revocation. Report resident state and billed reservation separately. Budgets 6, 8, 10, 12, 16 and version widths 1 and 2. Unit costs are modeling choices, not byte counts.

Primary contrast on replay, second tick, B=8 w=1. Compare each policy to ordered within seed, and resident validation versus tagged arrival and full directory versus resident validation on stale and correct sends. Count sends to revoked keys, wrong routes on an active key, silent active omissions, correct sends, evictions, rejected older and equal revisions, current version evidence and retained latest routes. Report all conditions. Bootstrap paired seed differences over 5,000 resamples using Random(2605), sorted indices 124 and 4874. Avoid population claims or treating interventions and ticks as independent. Test minimal rollback, eviction, restorations, duplicate idempotence, budget checks and serialization independently.

## Legacy release

A prior independent audit supplied the expected exact-repeat counts. Recompute SHA-256 of sorted compact JSON for the base and ordered event sequence alone, excluding seed, labels and outcomes. Audit all pairs of splits. Keep the original observations. For reuse group all records from one seed and transitively connect seeds that share a complete stream. Assign every connected component touching old dev to development. Keep each distinct stream once with all origins. Report main guard-minus-latest and guard-minus-closed contrasts for the original design, exact development matches removed, and full development-linked groups removed. The original data and its examples have already been inspected. These are sensitivity analyses, not new holdouts.
