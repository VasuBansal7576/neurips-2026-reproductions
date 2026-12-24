# Joining the five configurations

Every file uses UTF-8 JSON Lines, one JSON object per row. Score files use gzip. The first two configurations share four split names. The last three have separate schemas. Load one config at a time. All numeric counts are integers. Job IDs and route aliases are nonidentifying synthetic strings.

| Config | Grain | Files |
|---|---|---|
| streams | one distinct input | data/streams-{split}.jsonl |
| origins | one original generation occurrence | data/origins-{split}.jsonl |
| waves_scores | one stream × capacity × route price × policy × tick | data/scores-{development,grouped}.jsonl.gz |
| transfer_scores | same grain with 32 ticks | data/scores-transfer.jsonl.gz |
| recovery_scores | one stream × capacity × version price × policy × tick | data/scores-recovery.jsonl.gz |

All configs share `stream_id` (64-character SHA-256) and `group_id` (smallest seed in the connected component). Use stream_id for joining. Use group_id for partitioning. A many-to-one join from origins to streams reconstructs the original sample. A join from origins to scores repeats the evaluation block for every source occurrence. For policy comparisons restrict both sides to the same budget, cost setting and tick before joining. Rows from the same trajectory are dependent.

## Streams and origins

- `suite` is waves, long or recovery. `source_count` counts joined origins. `base` is an array of unique key and route pairs. An empty array means no original routes. `events` is ordered. Each element has kind, key, version and route. Changes have positive integer versions. A null route revokes. Tick and restart have empty key, zero version and null route. Tick is a dispatch opportunity. Restart persists only charged state.
- Canonical digest input is the decoded object with `base` a dictionary, `events` a list of changes without kind, ticks and restarts as literal strings. Hash UTF-8 from Python `json.dumps(trace,sort_keys=True,separators=(",",":"))`. Label, seed, origin multiplicity and policy outputs are excluded. [load.py](load.py) implements this inverse.
- `original_split` is dev, test, long or recovery. `seed` is the original integer draw. `changed` is 2, 5 or 8 in waves, zero otherwise. `arm` is first, mix, last or none in waves, continual in transfer, and ordered, delayed, replay or duplicate in recovery. Original identity is the tuple of these four fields. To select the historical primary stream for one seed filter test, that seed, 5, mix. Some test seeds are in development.

## Scores

`policy` identifies the deterministic writer. `tick` begins at one. `used` is the cost of actual records. `active` counts jobs that require sends. `done` counts correct sends. `miss` counts silent active jobs. `stale` counts all wrong sends on known keys including revoked keys. `markers` counts latest explicit stop records, allowing combined records in waves. `retained` in waves counts current saved replacement routes for revised active jobs. In recovery it counts all latest saved routes, which the direct reader uses. `done` can additionally come from valid fallback in the profile model.

- Waves and transfer have `slots` in 2,4,8,16 and `price` in 1,2. A stop costs one. A live route costs price. A combined update costs both. Only waves have `noise`, the total extra jobs across both waves (0 or 8). `revoked` is the number due for silence. `cancelled` counts correct silence. `changes` counts revised established jobs. `replacements` counts active jobs in that subset. `exposed` counts changed originals with differing current value and absent override. `unknown` counts sends on unseen jobs. `locked` is the fallback suppression flag for guarded policies. [Writer and reader definitions](tools/replay.py) · [Transfer ablation](tools/longitudinal.py)
- Recovery has `budget` in 6,8,10,12,16 and `width` in 1,2 per version. A route costs one more. `feasible` is 0 when the directory cannot fit. Exclude those abstentions from comparisons. `billed` includes reservations. `revoked_sends` plus `wrong_route` equals stale. `stopped` is correct silence on revoked jobs. `version_hits` counts latest version evidence independent of the route. `accepted`, `evicted`, `older`, `equal` and `skipped` count accepted writes, capacity removals, rejected older/equal versions and ignored messages since the preceding tick. Overwriting the same key is not an eviction. [Implementation](tools/recovery.py)
