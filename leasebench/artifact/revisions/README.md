# When a pending write outlives the user's instruction

Try the [stale overwrite](fixtures/before_new_first_version.json) and the [matched guarded run](fixtures/before_new_first_guarded.json). Open either JSON in a text editor or download it from the dashboard. Each has a logical process history and a separately persisted receiver ledger. No live reports were sent.

**A** is destination version 1. **B** is version 2. The workflow for A exits just before writing. The instruction changes to B. The B workflow commits first. When the A workflow resumes, its own request ID is new to the receiver. A version-specific key lets it overwrite B. A receiver that checks the current instruction in the same transaction rejects A. Both ledgers contain zero duplicate versions. Only one ends at the right destination.

## CI quick start

From the tool root, run individual commands with the Python standard library.

```sh
python3 -B revisions/audit.py revisions/fixtures/before_new_first_version.json
python3 -B revisions/audit.py revisions/fixtures/before_new_first_guarded.json
python3 -B revisions/audit.py --suite revisions/results.json
python3 -B revisions/test_audit.py -v
```

The first fixture is deliberately unsafe and returns **1**. The second returns **0**. Invalid or inconsistent input returns **2**. Suite mode returns zero when all 21 evidence records match their specified outcomes, including the intentional failures. Use single-record mode to block on unsafe behavior. Suite success alone does not certify safety. This auditor accepts the finite schemas and schedules below. It checks exact records, so adapt your test harness to emit normalized IDs in order. Arbitrary production logs or traces outside these schedules need separate review.

```python
from pathlib import Path
from revisions.audit import load, audit

r = load(Path("revisions/fixtures/before_old_first_version.json"))
print(audit(r))  # final_current is True even though stale_writes is 1
```

## Use a ledger from your own application

For an arbitrary number of versions or arrivals, use [check_log.py](check_log.py). The fixed-case oracle above checks exact LangGraph and receiver histories. This second command checks the actual receiver contract alone. It does not need an expected sequence or framework imports.

```sh
python3 -B revisions/check_log.py revisions/fixtures/before_new_first_version.json
python3 -B revisions/check_log.py revisions/fixtures/before_new_first_guarded.json
python3 -B revisions/test_log.py -v
```

Use the receiver object from either fixture as your input, standalone or nested under `receiver`. One file describes one logical report, with at most one intended effect per version. Keep the authority log independent from write decisions. Use strictly increasing positive integer instruction versions, 1-based attempts and receipts in commit order, and replace request tokens with nonidentifying labels. Record each instruction change after exactly `after_attempt` receiver transactions. Multiple changes before one attempt take effect in listed order. Include the initial instruction at offset 0. A committed attempt creates a new receipt, a reused attempt references an earlier one, and a rejection references 0.

The command returns 0 for a clean ledger, 1 for a contract violation and 2 for malformed or inconsistent evidence. Diagnostics pair each issue with its attempt ID, or 0 for a final-state issue. Tests cover all 21 observed cases and a three-version input including missing delivery and an accidental repeated effect. [Results](check-log.log). The check trusts the exported authority and receipt logs. It cannot detect omitted writes without an independent source or infer concurrent ordering from timestamps.

## What failed

| Receiver policy | Revised schedules | Any stale write | B never committed | Wrong receipt returned | Final destination B | All checks safe |
|---|---|---|---|---|---|---|
| One key for the report | 4 | 1 | 3 | 4 | 1 | 0 |
| One key per version | 4 | 2 | 0 | 0 | 3 | 2 |
| Version key and transactional stale rejection | 4 | 0 | 0 | 0 | 4 | 4 |

Counts overlap. Every policy passed its three unchanged controls. No run committed a version twice. These are complete deterministic cases. Fractions of cells do not estimate field failure rates.

- **Suppressed correction.** In the [lost replacement](fixtures/after_old_first_slot.json), A committed before the crash. Both requests receive A's receipt. The valid replacement never reaches the ledger. B requires a new key.
- **Hidden stale effect.** In the [apparently current case](fixtures/before_old_first_version.json), the old retry makes a stale commit, then B succeeds. Checking only the final value misses A.
- **History is not a violation.** In the [post-commit guarded case](fixtures/after_new_first_guarded.json) the first A was authorized at commit time. The receiver preserves it in history and rejects the later retry. This does not undo earlier work.

## Design and independent checks

[Protocol](PROTOCOL.md) was written before these runs. The three receivers cross two exit boundaries and three recovery schedules plus one uninterrupted control per receiver. There are 21 runs, 18 deliberate exits and 12 revised cases. For each case a fresh single-slot instruction table and separate effect and attempt tables live in one SQLite file. LangGraph checkpoints live in another. The injected worker exits with code 87. The new interpreter must see a pending dispatch and saved v1 request before invoking the graph with no input. A v2 workflow uses a different checkpoint thread. The receiver reads authoritative version inside a write transaction. Its guarded version checks staleness before receipt reuse.

The auditor has no dependency on LangGraph or the execution implementation. It derives expected records from a separate hand-coded table of operation sequences, verifies pending nodes, acknowledgments, effect order and instruction boundaries, then computes safety from the actual receiver records. It was implemented by the same research agent. The [tests](test_audit.py) include dropped effects, duplicate cases, bool/integer confusion, fabricated receipts, changed revision timing and an invalid checkpoint. [Validation output](audit.log) · [first run](run.log) · [repeat](repeat.log) · [full evidence](results.json).

In the [fixtures](fixtures/before_new_first_version.json), `cut` is none, before the receiver, or after its commit. `order` is unchanged, old_first or new_first. `mode` is slot, version or guarded. In `logical` the cumulative counts are separate observer measurements at process exit. Only `reply` records a response actually observed by the workflow. A failed process stops without a reply. `receiver.instructions.after_attempt` marks how many receiver attempts preceded the change. Attempt and receipt IDs start at 1, are scoped to one case, and use 0 for rejection with no receipt. `active` is the receiver's version at the transaction. An applied receipt can point to an older authorized effect.

## Repeat locally

The optional process test uses CPython 3.12.12, SQLite 3.50.4 and the same [pinned environment](../restart/requirements.txt) as the original crash study. Once installed in a separate virtual environment, run from the tool root.

```sh
python -B revisions/run.py
python -B revisions/export.py
python -B revisions/test_audit.py -v
```

The export writes one input fixture per observed run and regenerates the offline dashboard table. The comparison covers serial delivery orders, immutable versions and one retry. It makes no claim about concurrent writers, cross-service transactions, network partitions, untrusted version sources or lost wall time. All decisions are scripted. This original supplement is separate from the finite paper witness and from the 864 simulated conditions.
