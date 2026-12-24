# A regression test for your dispatcher

## 1. Normalize one isolated recurring schedule

Start with [example.json](example.json). Use one trace per tenant or independent workflow. Keep the original event order. Replace private route and job strings with stable aliases before evaluation. Never record API arguments, people or payloads when aliases suffice.

```json
{"base":{"digest":"channel-a"},"events":[
  {"key":"digest","version":1,"route":null},
  {"key":"summary","version":1,"route":"channel-b"},
  "tick",
  {"key":"digest","version":2,"route":"channel-c"},
  "tick"
]}
```

A key in base starts active at version zero. An unseen key starts with a non-null route at version one. Every event increments that key's version by exactly one. Null means revoked. Repeated stops and later restorations are supported. Strings must be printable, nonempty, trimmed and at most 128 characters. No duplicate JSON keys. Each tick requests all recurring actions simultaneously. Include a final tick to evaluate the final changes. The harness assumes at most one send per key per tick. Reject or separately audit duplicate calls before normalization. Compare only workflows with these semantics.

## 2. Choose a path

**Test a writer in Python.** Copy [example_policy.py](example_policy.py). Implement `store(state, event, base, cap) -> Store` and `act(state, base, cap) -> dict[str,str]`. Store has a tuple of immutable records plus a Boolean lock. A record carries key, version, optional route and Boolean mark. One input can yield the observed record, a stop-only record, a combined record or nothing. Retain only previously resident records or writes from the current event. A source may contribute only once. The harness checks support and capacity at each step. The callback receives neither future data nor gold state. No external scratch state, network calls, clock lookups or hidden history are allowed for a fair comparison. This trusted plugin interface does not enforce process isolation. Return proposed routes as data. Never call an actual tool.

**Audit an existing system in any language.** At each scheduler wake-up, capture the saved state just before reading and what it actually proposed afterward. For example, in a Mastra or LangGraph application, put the capture at your own persistence boundary and dry-run dispatch node. Nothing in this package imports or tests those frameworks. Map any raw record explicitly to one source version and document how you resolved ambiguity. Skip this scoring model for ungrounded free text. Compare with [snapshots.json](snapshots.json). It intentionally injects a stale read at the first tick even though the replacement is present.

```json
[{"at":2,"locked":false,
  "items":[{"key":"digest","version":1,"route":null,"mark":true},
           {"key":"summary","version":1,"route":"channel-b","mark":false}],
  "actions":{"summary":"channel-b"}},
 {"at":4,"locked":false,
  "items":[{"key":"digest","version":2,"route":"channel-c","mark":true}],
  "actions":{"digest":"channel-c"}}]
```

The example above pairs with the two-tick input above. Use `python3.12 -B score_export.py trace.json observations.json --slots 2`. Tick offsets are zero-based event indices. Supply exactly one snapshot per tick. The newest resident write should come last when multiple versions of one key survive. A joint record costs route price plus one. The lock costs one slot. A stop-only record needs a true mark. A snapshot must reference prior observed events. This path cannot establish what happened between snapshots, enforce the absence of hidden history or measure actual storage bytes. Snapshot feasibility alone cannot certify a fair online policy.

## 3. Locate the failure

- `markers / changes` measures explicit latest invalidation evidence on previously established keys, including replacements and repeated stops. `retained / replacements` measures actual current route writes for the active subset. Undefined ratios with zero denominator should be left missing.
- `done` is a correct send, `miss` silent on an active key, `cancelled` silent on a revoked key, `stale` a wrong send on any known key and `unknown` a send on an unseen key. A returned-to-original route can be correct despite outdated provenance.
- `exposed` counts changed originals with a different current route and no resident record, even when the lock is on. This is potential exposure under fallback. Inspect stale sends and the per-key cases too.
- On snapshots, compare `observed` with `simulated_reader` and `action_disagreements`. If the simulated reader would succeed on the same memory, inspect your read path. Correct observed output with no matching record may reflect other context. A disagreement does not establish causation.
- Replay logs include `writes` since the preceding tick, usage, lock state and proposed actions. In CI, check the stale exit code alongside a minimum number of successful jobs and a cancellation target. Treat the original trace as private.

## Built-ins and files

`original` uses the immutable routes. `silent` suppresses every action. `append` never evicts. `fifo` evicts by age. Both may keep multiple versions and the last retained one wins. `latest` coalesces by key. `stops_first` evicts non-markers first. `routes` ignores revocations. `masks` stores only a stop for changes. `joint` pays for both fields on replacements. `protected` evicts non-profile keys first. `closed` keeps only live routes with fallback permanently off. `guard` and `free_guard` differ by lock charge. A route too expensive to retain can cause eviction even if it is eventually discarded. No built-in predicts which operation will arrive next.

The two-wave JSONL stores arrays [seed, number changed, arrival order, trace]. The raw gzip CSV joins on seed, changed and order. Its `noise` column counts total additional tasks over both waves. For long streams each JSONL row is [seed, trace]. Tick numbers in CSV begin at one. Each row is one policy at one tick. Use Python's gzip and csv readers. [Development rows](results/dev.csv.gz) and [development means](results/dev_means.csv) are kept separate from the reported sample.
