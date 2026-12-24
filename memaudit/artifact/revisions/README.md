# The stop that vanished on restart

A repeated old route can undo a revocation when the record holding its version has been evicted. This experiment starts from an empty subscription list, separate from the chronological immutable-profile model and the MemAudit reproduction.

## Two cases you can run

In the Afterwrite repository, run

```sh
python3.12 -B revisions/recovery.py revisions/rollback.json --policy tagged --budget 2
python3.12 -B revisions/recovery.py revisions/rollback.json --policy resident --budget 2
python3.12 -B revisions/recovery.py revisions/eviction.json --policy resident --budget 2
python3.12 -B revisions/recovery.py revisions/eviction.json --policy resident --budget 3
```

[Smallest rollback](rollback.json) · [Eviction case](eviction.json) · [Fixed protocol](PROTOCOL.md) · [Implementation](recovery.py) · [Tests](test_recovery.py)

1. Receive A v2 STOP, restart, then receive A v1 Oak. Truth is STOP, since 2 > 1. A last-arrival reader sends to Oak. Checking a saved version prevents it. This is minimal by number of delivered revisions. With only one valid delivery, no older revision can contradict a previously seen one. The restart lets us test persistence and is unnecessary for the logical contradiction.
2. Insert B v1 Bay before the restart. With two units, the one-unit stop and two-unit Bay record cannot coexist. Evicting the stop loses A's version. A v1 now looks new and evicts B. The writer makes one stale send and misses the active job. **One extra unit repairs this case** by retaining both records. It does not guarantee safety on arbitrary streams.

Both fixtures are illustrative and excluded from the estimates. Run `python3.12 -B revisions/study.py` to regenerate the full paired study. The top-level rerun also includes it.

## Newest known, not last received

Six job keys have a trusted, immutable version history. Every job receives an activation then a stop. Three receive a restoration. The route labels are random. In each of 128 paired seeds, we persist only charged state across a JSON serialization boundary. Every arm has the same highest delivered version on each key at both ticks. The grader tracks that maximum, including records lost to eviction. Version validation of the source is performed outside the writer. A contradiction at the same key and version rejects the input. The writer never receives the validation map or grading state.

- Ordered delivers a complete history then restarts with no new messages.
- Delayed postpones each key's penultimate revision until restart.
- Replay delivers everything and then repeats the penultimate revisions.
- Duplicate repeats the newest revision of each key. This checks idempotence separately from rollback.

All figures below concern the second tick in the replay arm unless stated otherwise. The primary condition uses eight storage units, one per version and one per route. A keyed field includes its position and key. We charge no additional bytes for serialization, the known key registry, algorithm code or temporary work. This is a normalized storage model. A wider version costs two in sensitivity runs. Ticks are scored independently of the number of memory fields.

| Policy | What gets charged | Billed | Correct sends ↑ | Stale sends ↓ | Active misses ↓ |
|---|---|---:|---:|---:|---:|
| Arrival | Only live routes, delete on stop | 3.000 | 0 | 3.000 | 3.000 |
| Tagged | Version on every record, accept in arrival order | 7.445 | 0 | 2.445 | 3.000 |
| Resident | Same cost, reject revisions ≤ resident version | 7.828 | 1.656 | 2.031 | 1.344 |
| Directory | Six version fields reserved, remaining two for live routes | 8.000 | 2.000 | 0 | 1.000 |
| Reserved | Four fixed keys with worst-case room for version and route | 8.000 | 1.984 | 0 | 1.016 |
| Silent | No writes or sends | 0 | 0 | 0 | 3.000 |

Tagged and resident use the same oldest-accepted eviction policy. Directory keeps every highest version, even for an evicted payload. It cannot distinguish an evicted active route from a revocation just by looking at an empty payload slot. It safely withholds both. Reserved rejects all keys outside the fixed prefix. This is deliberately conservative and can ignore useful work. `used` counts populated fields and `billed` includes dedicated capacity. Directory cells too small for the version table are marked **infeasible** and abstain. Exclude these rows from rankings.

### What changed under matched interventions?

Relative to ordered delivery, resident validation added 2.031 stale sends [1.898, 2.172] and lost 1.344 successful sends [1.156, 1.539]. Comparing resident with tagged on replay isolates the validation check. It reduced stale sends by 0.414 [0.234, 0.586]. Comparing directory against resident prevented 2.031 stale sends and recovered 0.344 successes [0.156, 0.539]. The directory's small completion advantage over reserved was inconclusive at +0.016 [−0.094, +0.125]. Intervals resample the 128 paired seeds, 5,000 draws each. The 61,440 policy-tick rows are not independent trials.

For resident validation, delayed and replay agree on the primary second-tick counts for every seed. Both deliver the same obsolete suffix after enough history to displace the same stops. This design makes them related interventions. Duplicating only the latest revision caused zero stale sends, yet correct sends fell from 3.000 to 2.820. A duplicate for a forgotten key can trigger a new eviction. Simply comparing version numbers on retained records does not ensure an unchanged store.

| Replay, width 1 | B=6 | B=8 | B=10 | B=12 | B=16 |
|---|---:|---:|---:|---:|---:|
| Resident stale |1.984|2.031|0|0|0|
| Directory correct |0|2|3|3|3|
| Reserved correct |1.563|1.984|2.516|3|3|

At width two the directory needs twelve units just for versions and makes no sends at twelve. At sixteen it completes all three active jobs. The resident writer at twelve and width two averages 2.469 stale sends. Availability depends on accounting. More retained data can also enable a wrong action. The slight increase in stale sends from six to eight units at width one is descriptive, without a monotonicity claim.

[All cells](results/recovery_means.csv) · [Paired contrasts](results/recovery_summary.json) · [Raw ticks](results/recovery.csv.gz) · [Original streams](results/recovery.jsonl) · [Execution](../logs/10-recovery.log)

This is a controlled simulation of checkpoint restoration. It assumes the checkpoint survives, events are authenticated by construction, and each numbered revision has one meaning. It tests neither real crash durability nor concurrent version conflicts. All generated wrong sends here go to revoked jobs. Same-version conflicts, version wraparound, actual service costs and unobserved user intent are outside the model.
