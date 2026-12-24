# A pending write meets a new instruction

Fixed locally before the first run. Post hoc extension to the earlier crash test, independent of the paper verdict. No training, hosted services, external writes or random draws. Test a single logical report slot whose requested destination changes from A to B. SQLite stores three things separately from the graph checkpoint file: current instruction version, attempted transactions and committed effects. Every effect is retained. Last commit determines the displayed destination.

## Design

For each receiver mode, run a clean uninterrupted original as a negative control. Then cross two forced exits with three recovery schedules (six cells per mode), for 21 cases total.

1. Pause by terminating a real LangGraph worker process either just before the original write or after the receiver commits but before the result returns. Require a persisted pending node in both cases. Recovery uses a fresh interpreter, same checkpoint thread, no new input.
2. In unchanged controls leave v1 active and recover. Otherwise install v2 while the old operation is unresolved. Either resume the old request then run v2 in a separate workflow thread, or complete v2 before resuming the old request. This tests both arrival orders without scheduler randomness. Never use the workflow's own version as the receiver's authority.
3. Receiver modes are slot (one reusable key per report), version (one key per report and instruction version), and guarded (version key plus current-version check inside the same write transaction, before lookup). A matching cached request returns its historical receipt. A slot collision can therefore return a different version. Stale attempts in guarded mode get a rejection even when a historical receipt exists. Each workflow records the actual status and receipt returned. The original post-commit cut leaves a physical effect but no logical reply until recovery.

## Predictions and falsifiers

A clean or unchanged run must finish with exactly one v1 effect in all modes. Revised runs must maintain two independent goals. Do not commit an out-of-date effect after the change. Do apply the requested v2 and leave it current at completion. Also report wrong-version acknowledgments and repeated commits per version. Earlier authorized writes remain historical facts. No claim of undoing them.

Expect a slot-only key to suppress some valid v2 requests. Expect version-only deduplication to accept a delayed stale v1 if it never committed before the change. Even a final B can hide the stale effect. Guarded mode should satisfy both goals on every schedule. A contrary cell falsifies its prediction. A missing crash, pending node, or wrong event ordering invalidates the run. Independently validate raw event sequences, ledger, receipt linkage, checkpoints, and counts with a separate standard-library implementation and adversarial mutations. Compare complete paired schedules with no averaging over unobserved outage frequencies. Confirm deterministic rerun. Scripted, serial orderings at logical times only. No parallel writers, remote effects, model calls, real users or estimates of production failure rates.
