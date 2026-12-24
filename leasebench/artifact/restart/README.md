# One logical send can commit twice

This optional integration test uses real LangGraph checkpoints and a separate SQLite receiver on one machine. The workflow is scripted. No model, real service or network request participates in the test. The original exact benchmark and its deadline probabilities are separate from these engineering checks.

**The key finding** is that comparing the restored event sequence to an uninterrupted run missed both duplicate commits. All 12 recovered sequences were identical to their respective uninterrupted controls. The external receiver ledger detected two cases with a second physical effect. Both occurred after the first write committed and before the graph acknowledged it, with no deduplication. A stable request ID and receiver-side reuse prevented those duplicates. The early receipt still expired in every eager run, even with duplicate protection.

| Forced exit | Protected receiver | Attempts per workflow | Physical effects | Eager at 4 | Gate at 4 |
|---|---|---|---|---|---|
| None | either | 1 | 1 | expired | valid |
| Before receiver | either | 1 | 1 | expired | valid |
| Committed, before node returns | no | 2 | 2 | expired | valid |
| Committed, before node returns | yes | 2 | 1 | expired | valid |
| After checkpoint | either | 1 | 1 | expired | valid |

Each “either” row covers both settings. The design has 16 cells, including four uninterrupted controls. A two-tick receipt covers its issue tick and the next tick. Eager sends at 1 and gate sends at 3. Both have one logical send token. A crash does not advance the logical clock. Retries can still cause extra physical work outside this budget.

## Audit your receiver with the standard library

From the restart directory, run these commands separately.

```sh
python3 -B test_receipts.py -v
python3 -B audit_receipts.py protected.json
python3 -B audit_receipts.py duplicate.json
```

The last command should exit **1** despite a valid deadline result. It is a negative control with two effects. The protected example should exit **0** with two attempts and one effect. The tool also flags an acceptance mismatch or no live receipt. Invalid inputs raise an error. [Recorded checks](audit.log).

Use [protected.json](protected.json) and [duplicate.json](duplicate.json) as the schema. Submit the normalized ledger for one stable logical request with no intended renewals. Replace IDs with nonidentifying surrogates consistently. The logical object contains request, handoff tick and the application's accepted flag. Each successful delivery attempt has its own positive integer id, the request, the receipt ID returned and an integer inserted flag, 1 for a fresh commit and 0 for reuse. Effects have an id, request, tick and inclusive expires. Every receipt must have one creating attempt. An attempt here means a successful receiver transaction, even if the caller missed the reply. A rejected request without a receipt falls outside this schema. Missing receiver evidence cannot be recovered from the graph trace alone.

## Reproduce the process exits

The optional environment is CPython 3.12.12, SQLite 3.50.4, LangGraph 1.3.2 and langgraph-checkpoint-sqlite 3.2.0 on Apple M4 macOS 26.2. The [fully pinned packages](requirements.txt) apply to this check only. Install once in an isolated environment outside the source directory. A cold install needs access to public packages. Once installed, the check is offline.

```sh
python3.12 -m venv ../../lease-test-env
../../lease-test-env/bin/python -m pip install -r requirements.txt
../../lease-test-env/bin/python -B check.py
python3 -B export.py
python3 -B test_receipts.py -v
```

The local run used uv for environment creation and installation. A fresh copy with a second environment installed from the pin list using the offline package cache regenerated identical [result.json](result.json) bytes. [First execution](run.log) took 39.67 seconds, [clean execution](clean.log) 43.98 seconds. The result preserves input hashes, cuts, exit status, last completed tick, pending node, events, attempts and committed effects. The export script derives the two fixtures and the browser table from that result.

The graph synchronously checkpoints every step, pauses after steps and uses a fixed thread ID per isolated database. Each fault calls the process exit primitive without unwinding. A fresh interpreter resumes the pending step with no new input. A separate receiver uses a SQLite transaction per attempt. Protection reuses the first receipt under the same request ID. The LeaseBench replay validates the logical event history. The audit checks actual effects independently. [Design fixed before execution](PROTOCOL.md).

These are exhaustive checks of the declared cases with no sampled failure rates. They establish neither production guarantees nor a framework bug. A real outage may consume wall time, and concurrent workers, conflicting payloads for a key, transient receiver errors and recovery after a second failure require additional tests. The original simulator's per-version lock restricts later logical sends. Here the receiver protects retries of one operation even when the scheduler cannot know whether a previous attempt committed.
