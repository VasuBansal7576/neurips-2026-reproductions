# After the interruption

A short engineering study on how persistent agents should deliver work when instructions change. Open [the interactive receipts](index.html) locally. Start at **Lost receipt** and switch **One report** to **Each approved revision**. The same two writes go from a mistake to the right answer. [The short comparison](comparison.html) isolates that choice.

This independent experiment uses pinned Mastra and LangGraph JS workflows, local databases, fabricated routes A and B and a deterministic planner. It uses no language model, service account, API spend or live delivery. It is separate from the NeurIPS entries. The findings concern application contracts. No product defect is alleged.

## What an engineer can take away

**Define the unit of “once” before choosing a key.** The first version reaches A. The application exits after writing, before recording success. A new instruction approves B before recovery. A one-off delivery owes nothing further. An update subscription now owes B. A stable job key and a version key have the same overall score, 732 of 864, with 24 errors unique to each. Looking only at the total would hide the most actionable result.

**Validate decisions to skip.** Reading the latest instruction before sending, checking versions at the receiver and choosing a key by agreement still missed 108 required effects. In 72 cases a revoked state became approved after the read. In 36 a pending state became approved. The sender stopped before the receiver could observe the change. An offline follow-up crossed reading strategy with checking a skip, preserving the recorded order of changes. Checking skips closed the gap for both reading strategies on these schedules.

**Know what the receiver can do.** A receiver that already owns the latest consent and route can resolve both at commit. In the offline control it used 1,188 receiver requests and no separate lookups for 864 exact cases, compared with 2,180 requests for the measured optimistic strategy. If a provider cannot condition an effect on a revision or recognize a replay, a local checkpoint cannot supply those guarantees on its own.

## Measured results

Both engines produced identical canonical event and delivery evidence. Each row below covers the same 144 timelines × two business contracts × three context representations in **one** runtime. The second runtime is a paired portability check. Report exact histories and separate counts of effects. A single case can have two deliveries, or both a stale delivery and a missing one. The scripts deliberately include difficult cases. These counts cannot estimate production risk.

| Application strategy | Exact / 864 | Stale effects | Repeated keys | Required effects missing |
|---|---:|---:|---:|---:|
| Saved instruction | 164 | 784 | 252 | 426 |
| Saved + job key | 214 | 552 | 0 | 426 |
| Also reject stale, no retry | 458 | 0 | 0 | 426 |
| Read again + job key | 384 | 360 | 0 | 336 |
| Read, validate and retry with a job key | 732 | 0 | 0 | 132 |
| Same with a revision key | 732 | 0 | 24 | 108 |
| Same with a key chosen by agreement | 756 | 0 | 0 | 108 |
| Check even a saved skip and choose key by agreement | 864 | 0 | 0 | 0 |

Shortening a saved journal to the first instruction plus two latest events lost 160 exact results relative to the full journal, with no wins across the 2,304 matched comparisons. A typed register with the latest version, route and status tied the full log case for case. Its median JSON was 36 bytes, compared with 171.5 for the journal and 86 for the tail. Those are payload sizes. Each real batch included all three views. This experiment establishes neither a physical checkpoint size reduction nor a general recipe for compressing arbitrary conversation.

## What reached disk

[Mastra suspension and resumption](https://mastra.ai/docs/workflows/suspend-and-resume) used a LibSQL store. [LangGraph interrupts](https://docs.langchain.com/oss/javascript/langgraph/interrupts) used [synchronous persistence](https://docs.langchain.com/oss/javascript/langgraph/persistence) and a SqliteSaver. The gate stores the serialized plan. Resuming the gate permits a check of consent. The signal never grants consent. Each framework actually persisted four batch runs. We restored the same logical workflow in a new Node process and exercised its native restart path. In this experiment recovery is explicitly requested by the driver.

- The first batch resumed in process and the second resumed in a new process.
- For the third batch the child process exited with code 85 after planning and before the receiver commit. The parent observed no commit. For the fourth, exit 86 followed the committed receiver transaction and preceded node return. The parent observed 2,592 logical dispatch records at this boundary.
- The recovery child received a run identifier and a digest manifest. The saved payload was available from the engine store. The two native calls were Mastra run.restart() and LangGraph graph.invoke(null, config). The harness checked the payload digest, running step or status, return and committed rows. Every arm has its own logical receiver key.
- The planning edits are deterministic. A separately committed SQLite transaction changes the instruction between the read and the effect. The receiver can validate an immutable revision and insert a unique effect atomically. We did not physically interrupt power, race independent concurrent writers or exercise an external email service. Two batch exits per engine impose the same interruption on many policies.

The [run receipt](evidence/receipt.json) binds the plan, runtime inputs, process markers, inventories, original native database digests and portable compressed evidence. The public-size package omits rebuildable engine databases. The replay can produce a new pair. Native run metadata need not be byte-stable. Compare the canonical receiver digest. The [Python verifier](grade.py) independently derives the edits, requests, exact effects, byte counts and control flow. [The follow-up](follow_up.py) replays two measured strategies before testing the additional combinations. It also gives 12 pairs of schedules with the same saved business view and current authority at recovery, yet incompatible required actions at a receiver unable to deduplicate. Eight pairs are one-off and four are subscriptions. This conclusion assumes the caller has no delivery receipt or failure-location signal and cannot use fixture IDs to infer it.

## Limits and falsifiers

One extra change during the one permitted retry causes two successive version conflicts. [The test](test.ts) confirms no stale write and an undelivered report until a new wake-up. Approval that arrives **after** the final transaction requires a new trigger. The positive result relies on immutable versions, a transactional receiver, stable logical job IDs, access to the newest instruction on conflict and the stated bound on edits. The simulator cannot infer the user's intent when they have not chosen a contract. A revoked instruction cannot undo a previously authorized effect. If every approved intermediate version must be delivered even between wakes, this oracle is the wrong one.

[Locked plan](PLAN.md) · [Run notes](PROTOCOL-NOTES.md) · [Replay instructions](REPLAY.md) · [Raw summaries](evidence/summary.json) · [Follow-up data](evidence/follow-up.json)
