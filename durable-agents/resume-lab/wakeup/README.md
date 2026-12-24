# Which approval woke the agent?

An editor approves a report while its agent is parking. Both the approval and the agent's checkpoint survive a restart. The dispatcher still sees no work. This [interactive replay](index.html) shows where the request went. [The earlier experiment](../README.md) asked what happens when an agent retries an effect. Here the worker may never try.

**A useful regression test.** Hold the worker just after its last read. Commit an approval. Let it checkpoint and acknowledge the old request. Reopen its store and drain the queue. There should be one delivery. Repeat with an interruption just after claim. Then try a revocation before review closes. Inspect both the queue and the receiver. Checking only that resume works misses the central failure.

## Results per runtime

Each policy faced the same 16 histories under each restart condition. Ten ended with an approval and six with no report due. The two engines produced byte-identical normalized logs. They are paired controls and share the same application. Each cell reflects designed schedules. These counts cannot estimate production failure rates.

| At suspension | When the worker clears a claim | Delivered after clean reopen / 10 | Delivered after worker exit / 10 | Total resumes / 32 | Resumes without work due | Misses recovered manually |
|---|---|---:|---:|---:|---:|---:|
| Clear the flag blindly | On claim | 4 | 0 | 6 | 2 | 16 |
| Clear the flag blindly | After success | 4 | 4 | 12 | 4 | 12 |
| Check the observed revision | On claim | 10 | 0 | 15 | 5 | 10 |
| Check the observed revision | After success | 10 | 10 | 30 | 10 | 0 |
| Clear before reading | After success | 10 | 10 | 30 | 10 | 0 |
| Check all paused runs | After success | 10 | 10 | 32 | 12 | 0 |

* **Handoff.** Clearing the work flag after saving an old observation can consume an approval the agent never read. With the acknowledgment after success held fixed, checking the revision prevented six misses out of ten approvals in each condition.
* **Claim.** The interrupted dispatcher committed its claims and exited before invoking any resume. An early acknowledgment made the work invisible. With revision checking held fixed, deferring acknowledgment recovered all ten approved jobs.
* **Diagnosis.** Every missed report was delivered after forcing the original paused workflow to resume, using the unchanged instruction. This separates dispatcher loss from checkpoint recovery. The primary ledger was saved first. There were no incorrect or duplicate recipient effects in either primary ledger.
* **Cost.** The protected revision policy woke 15 of 16 workflows per setting, saving just the one quiet check relative to polling. The matrix deliberately includes edits. A larger benefit on quiet workloads would require a different distribution. Counting only successful outcomes would conceal the cost.
* **A small alternative.** Clearing the initial request in the same transaction as the first read also worked with late acknowledgment. This assumes admission completes and no other worker races it. A crash during admission needs its own recovery design. A reliable implementation should also recheck the current instruction and any prior receipt before committing an effect.

## What actually ran

[Plan](PLAN.md) · [Version record](plan.lock) · [Process receipt](evidence/receipt.json) · [Timeline data](evidence/results.json)

The local worker used [Mastra workflow suspension](https://mastra.ai/docs/workflows/suspend-and-resume) with LibSQL and [LangGraph JS interrupts](https://docs.langchain.com/oss/javascript/langgraph/interrupts) with its SQLite checkpointer. The latter re-enters the interrupted node when resumed. A separate first node performs the initial read in both implementations. The harness injects the edit only once. The runtime itself saves and restores the observed revision and job ID.

Each runtime created **192 distinct suspended workflows**. A second process committed remaining edits, claimed eligible interrupted cases and exited with code 87. This was one batch interruption per engine. A third process verified all native waiting states before the first recovery, drained available work, checked completion and exported the results. A fourth performed the manual rescue. Sixteen histories × six policies × two restart conditions make 192 jobs, with 2,862 observed entries per engine. Stable logs are compressed in the evidence directory. Native database digests and peak process sizes are in the receipt. The SQLite files can be generated afresh.

The application-managed queue, intervention times and simulated report receiver are ours. No product scheduler, hosted service, model inference or real recipient was used. Mastra's [native signal handling](https://mastra.ai/docs/signals/running-across-processes) is a separate system. The experiment supports conclusions about application acknowledgment order only. The two frameworks were configured to suspend and resume deliberately. No simultaneous writers, leases, hardware power cuts or edits after review close were tested. The single coalesced flag in this experiment orders initial admission before later edits.

A [separate finite model](grade.py) enumerates 4,589 histories through four edits, covering 55,068 policy and interruption combinations. Among 2,294 histories ending in approval, blind clearing with late acknowledgment missed 796 per condition. Revision checking, clearing first and polling each missed zero with late acknowledgment. These are logical implications of a bounded model. They add no native runs.

## When event delivery is out of order

[Short proof and limits](PROOF.md) · [Minimal code](latest.py) · [SQLite integration](receiver.py) · [Tests](validate.py) · [Measured checks](evidence/supplement.json)

Suppose the system sees immutable revisions in arbitrary order. It must answer what the newest delivered decision is after every message. For a binary decision through revision N, exactly **N+1 distinct states** are necessary and sufficient. With more decisions, requiring independently built records to merge can strictly increase the minimum. The proof and checks cover this narrow question. The practical payoff is understanding which information a scheduler can discard. Most applications should keep the full revision for debugging.

This separate follow-up was planned **after** the native findings. The [binary rule](ORDER-PLAN.md) matched the latest-revision oracle at 386,926 delivered prefixes of 66,037 histories. Acting on the last arrival missed 13,140 approvals and made 13,140 unnecessary wake decisions. The small-machine proof excludes 3,099,381,326 candidate tables in groups. The [multi-symbol extension](MULTI-PLAN.md) checked 14,966 reachable combinations with 116,084 transitions and 133,562 binary partitions. The SQLite example checked 48 jobs with 30 authorized effects. All 30 retry attempts were deduplicated after the first effects committed. These logical checks and local SQL examples are separate from the Mastra and LangGraph runs.

## Reproduce

To check the included evidence offline, from this folder use Python 3.12 with only its standard library.

~~~sh
python3 -BS validate.py
python3 -BS build.py --check
~~~

The first command checks all versioned execution inputs, process statuses, saved payloads, expected event sequences, model formulas, database examples and 26 deliberate edits to the semantic records. Recomputed outcomes must match the saved report. The second checks every byte of the interactive view.

For a fresh native run follow the [parent install instructions](../REPLAY.md) in the parent directory. Then return here. The study used Node 26.13.0 with pinned Mastra 1.89.0, LangGraph 1.8.0 and local storage. No API key is required. Choose a new output directory each time.

~~~sh
../node_modules/.bin/tsc --noEmit -p tsconfig.json
node --v8-pool-size=1 --no-warnings study.ts ../local/wake-replay
python3 -BS validate.py --new-run ../local/wake-replay
~~~

The verifier checks the native store's run IDs, reads the final application database and compares each job and each phase to the original. Machine times, native database bytes and checkpoint identifiers can change. The canonical ledgers omit those fields. Scope, process controls and deterministic inputs are fixed in the original plan. A local time and hash record is evidence of sequence without an independent timestamp authority. The native study completed on its first run. The extra analytical artifacts have their own dated protocol records.

For a browser exercise run `python3 -BS build.py --review` and open `../local/wake-ui/checked.html`. Its console tests every history selection, the two interruption conditions, five message prefixes and the state-count controls.
