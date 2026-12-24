# Correction deadline · protocol 1

Written 12 December 2026 UTC before generating these cases or scoring policies. This is a local design freeze, not an externally registered trial. The earlier two-wave, 32-tick and restart experiments informed this design. They remain separate and contribute no rows. Figure 2 and §4 of [MemAudit v1](https://arxiv.org/abs/2605.02199v1) compare coverage under a representation budget. Here a stored invalidation, a usable route and an actual correct action remain separate variables. We change the objective, costs, stream and reader. Nothing here changes the paper verdict.

## Question

Which errors come from delivery order, which from conflating a near-match with the latest instruction, and which remain possible even with perfect memory? Can a rule that waits for fresh evidence lower the last kind of error without sacrificing useful work? All actions are **simulated**. No people, external systems, extraction model or live messages are involved.

## Units and freeze

One lineage generates all interventions on four recurring jobs A–D. Use eight development lineages and 48 evaluation lineages. Candidate integer seeds start at 31000 and increase by one. A local Random(seed) permutes the four jobs for the first two dispatch windows, assigns roles and sets two independent orders for the third window. The zero-based lexicographic rank of window two's permutation relative to window one is in {0,7,14,21} for development, otherwise evaluation. Take the first requested number per partition, skipping any candidate whose 16-bit tray codes collide with an accepted lineage. Use unique codes throughout a lineage, apart from intentional reuse between interventions. All variants stay together.

Before evaluating, freeze canonical JSON SHA-256 digests of both files, each lineage and each materialized case. Check for cross-split collisions in delivered history, issued content and structure after anonymizing jobs by first appearance and replacing tray codes by the fact of a route. Check that no tray ID is shared between lineages. Record actual repetition within the suite. Do not inspect held-out outcomes to select policies or interventions. These partitions will become public regression fixtures, not an unseen future test. The same four role templates are intentionally shared.

## Dispatch model

All four jobs are due at each of four ticks. Each instruction is a complete state, a keyed revision 1–31 and a four-hex-digit tray or a revocation. Only the grader sees issue times, jobs' roles, future events and interventions. It scores both the highest revision **issued** by each deadline and the highest **delivered** by then. There is no profile fallback. Tick 1 establishes preferences. Tick 2 changes each preference. At tick 3 three jobs receive revisions 3 and 4.

* Move changes twice. In the near condition its superseded tray differs from the final tray by one hex character. In the far control all four characters differ. All other pairs of distinct active revisions for a job differ by at least two characters.
* Cancel changes then revokes permission. Restore revokes then restores to a new tray.
* Quiet has permission at tick 2. A revocation issued in window 3 can arrive in window 4. Its unchanged twin has no such revocation. A silent window supplies no certificate of continued permission.

Default **late** uses near codes and budgets 12,12,8,8 bytes. Shrink happens before window 3 arrivals. Ordered delivery has all three v3 updates followed by all three v4 updates in their respective permutations. The quiet revocation is delivered in window 4. Named interventions below vary only the listed factors relative to late. The suite is a set of matched contrasts, not a full factorial sweep.

| Arm | Change |
|---|---|
| legal | Each v3 is immediately followed by that job's v4, in v3 job order. Per-job chronology retained. |
| inverted | Exchange v3 and v4 in the same job's delivery slots. Issuance stays causal. |
| far | Change only the superseded move tray. |
| inverted_far | Both inversion and the far edit. |
| on_time | Move only the quiet revocation to the end of window 3. |
| steady | Remove only the quiet revocation from issuance and delivery. |
| wide | Constant 12 bytes. |
| wide_steady | Constant 12 bytes and no quiet revocation. |
| wide_inverted | Constant 12 bytes and inverted delivery. |
| low | Constant 8 bytes. |

## Writers and accounting

The callback receives only serialized persistent memory, a window boundary or one delivered event, and the current capacity. The read callback sees only that memory. No external state, time, lookahead or hidden persistence. A compact store costs one bitmap byte plus two bytes per saved tray. A directory costs four bytes, one fixed position per job, plus two bytes per saved tray in key order. Each directory byte reserves five revision bits, two status bits (empty, revoked, active without tray, active with tray) and one bit for acceptance this window. All versions, missing-payload indicators, receipts and key identity are paid. Trimming keeps lower letter jobs first unless stated. Evictions cannot be undone without a new delivery. Report byte length at read, window peak after each atomic operation and cumulative byte edits for the window (different byte positions with absent bytes counted). These are serialized-state charges. No claim about physical RAM, transport, transient working memory or command cost.

| Writer | Rule |
|---|---|
| silent | Always abstain. Zero bytes. |
| compact | Last arrival wins, delete on revocation, no stored versions. |
| arrival | Full directory, accept any arrival even when older. |
| version | Same directory, accept only a higher revision. |
| fuzzy | Like version, but recycle the previous saved tray when a new one differs in at most one hex character. Still advance metadata. Revocations always clear payloads. |
| confirm | Same store as version. Send only routes accepted this window. |
| recent | Version with current-window routes ahead of untouched routes when trimming, then letter order. |
| priority | Same store as recent, with the confirm read rule. |

No tuning. Check actual serialized lengths after every operation. Independently enumerate the 16 subsets of current delivered live routes for a **snapshot** ceiling under each active codec. For directory policies the four metadata fields are mandatory. This ceiling allows an offline snapshot to recover a lost route. It cannot see an undelivered change and need not be simultaneously achievable online across ticks. No credit for silence on an active job. Include an abstain-all baseline in every arm.

## Endpoints, falsifiers and uncertainty

At each read, count correct live completions, stale actions (wrong active tray plus revoked sends), abstentions (missed active plus withheld revoked), current saved routes, exact revocation markers, and cost. Both references use the same dispatch. Four decisions per read. Do not count an invalidation as a replacement or an abstention as a valid completion.

Primary read is tick 3. Compute within-lineage differences for these questions.

1. Inverted minus late for arrival, then version minus arrival on inverted, using delivered stale. With matched capacity and events, nonpositive order harm or nonnegative repair difference defeats the respective directional prediction. Legal minus late separates inter-job scheduling. Check that version and arrival agree under ordered delivery.
2. Fuzzy near minus far, using delivered stale. A nonpositive difference defeats the near-match prediction. Version near minus far should be exactly zero. Inverted far is a check on the role of arrival sequence.
3. Confirm minus version on late and steady, using issued stale and issued valid. Any stale action with confirmation defeats its sufficiency on this suite. A loss of valid actions on the unchanged twin defeats cost-free abstention. Priority minus confirm tests reallocation at identical byte caps.
4. Compare late with on_time (visibility), low (history at the same final cap) and wide (capacity). Wide and wide_steady expose the indistinguishable decisions with enough space for every route. A policy must make exactly the same decision on identical prefixes. The fourth tick checks convergence after delivery and continuing omission costs.

Report all arms and ticks, including zeros and reverse effects. Use 4,096 paired percentile bootstrap draws over 48 whole evaluation lineages using Random(60419) and shared resampling indices. Sorted draw indices 102 and 3993, zero-based. Report pointwise intervals and direction counts. No independent resampling of ticks, actions or versions. Directional support requires an interval strictly on the predicted side of zero. These are descriptive, conditional generator contrasts without multiplicity correction. Do not extrapolate their frequencies to real traffic.
