# What actually ran

Local, serial CPU work on one Apple M4 with 16 GiB unified memory and macOS 26.2 arm64. Reference CPython 3.12.12 with SQLite 3.50.4, Node 26.13.0 and npm 11.20.0. No model, external tool effect, hosted worker or paid compute. Clocks gate real leases and record timings. The schedule itself uses integer time. There is no random environment, seed, training or sampled error bar.

## Evidence chain

1. The first feasibility check used a small echo step without a receiver. A forced process exit left a running Mastra snapshot. A live-ownership refusal and subsequent successful restart are preserved in [the first log](logs/mastra-probe-1.log) and [the later log](logs/mastra-probe-2.log). It was a pilot. Previous LangGraph results were already known.
2. The [study design](PROTOCOL.md), [schedule file](schedules.json) and dependency locks were hashed locally at **2026-12-12 00:15:32 UTC** before the matched run. [Hashes](logs/design.sha256) · [time](logs/design.time). These are local integrity records without external timestamp guarantees.
3. Six real SIGKILL exits per executor cover the two initial boundaries and three receiver policies. A local supervisor withholds the reply and kills the blocked child at the prescribed boundary. It reads the committed external ledger and workflow IDs after process death. SQLite backups fork the same prefix into seven before-cut or five after-cut schedules. Each branch has a fresh workflow process per dispatch. Nine additional clean controls complete the 117 records. The 279 tabulated dispatches include shared prefixes repeated across branches.
4. The supervisor logs the native state on process entry and on normal completion. The SDK-specific fields are LangGraph's next nodes, Mastra's workflow status and active step path, or the minimal loop's stored state. It also retains the prepared version, actual receipt, exit code and directly observed stored job IDs. A rollback records the job IDs before and after and the receiver hash at both points. These are normalized observations. Random SDK identifiers, database blobs, ownership expiries and timestamps are excluded. The real databases were temporary and were never deployed.
5. [The independent checker](audit.py) uses a hand-enumerated table of dispatches and expected receiver decisions without importing the runner, SDKs or transaction code. It reconstructs the entire expected record and checks all fields and types. It verifies the four observation points by forward summation against a separate backward calculation. [Tests](test_comparison.py) include all 16 binary paths, altered checkpoint payloads, forged rollback evidence, malformed receipts, budget edits, CLI statuses and a new real minimal crash. This algorithmic cross-check was developed in the same research session. No independent human replication is claimed.
6. A fresh extraction of the comparison sources was installed in a separate environment using previously downloaded public dependencies. Local cache only, 41 Python packages and 159 installed npm packages on this platform. All nine matched JSONL files were byte-identical. The combined wall time of the seven separately timed repeat invocations was **349.03 s**. The first minimal group was not timed. Timings include interpreter startup and ownership waits and are unsuitable for performance rankings. [Record hashes and times](logs/verified.log) · [validator and tests](logs/comparison-tests.log) · [small replay](logs/quickstart.log).

### Complete matched records

Each JSONL line is one full case. Order follows [the schedule file](schedules.json). The table links the initial record and both logs. The repeat records have identical hashes and are stored once.

| Executor | Policy | Records | First log | Repeat log |
|---|---|---|---|---|
| Minimal | plain | [13 cases](records/minimal-plain.jsonl) | [all modes](logs/first-minimal.log) | [all modes](logs/repeat-minimal.log) |
| Minimal | version | [13 cases](records/minimal-version.jsonl) | [all modes](logs/first-minimal.log) | [all modes](logs/repeat-minimal.log) |
| Minimal | guard | [13 cases](records/minimal-guard.jsonl) | [all modes](logs/first-minimal.log) | [all modes](logs/repeat-minimal.log) |
| LangGraph | plain | [13 cases](records/langgraph-plain.jsonl) | [first](logs/first-lg-plain.log) | [repeat](logs/repeat-lg-plain.log) |
| LangGraph | version | [13 cases](records/langgraph-version.jsonl) | [first](logs/first-lg-version.log) | [repeat](logs/repeat-lg-version.log) |
| LangGraph | guard | [13 cases](records/langgraph-guard.jsonl) | [first](logs/first-lg-guard.log) | [repeat](logs/repeat-lg-guard.log) |
| Mastra | plain | [13 cases](records/mastra-plain.jsonl) | [first](logs/first-mastra-plain.log) | [repeat](logs/repeat-mastra-plain.log) |
| Mastra | version | [13 cases](records/mastra-version.jsonl) | [first](logs/first-mastra-version.log) | [repeat](logs/repeat-mastra-version.log) |
| Mastra | guard | [13 cases](records/mastra-guard.jsonl) | [first](logs/first-mastra-guard.log) | [repeat](logs/repeat-mastra-guard.log) |

All 39 matched schedules per executor pair had equal receiver histories. There are 29 distinct complete ledgers across 117 records. Identical histories reflect expected dependencies. The 18 newest-first vs restored pairs had equal ledgers despite all 18 restorations losing B's stored workflow result. Rollback here did **not** cause an extra physical overwrite relative to the same order without rollback. The before-cut order alone suffices. All required matched operations were supported in these pinned profiles. None was dropped. [Summary](results.json) · [rebuild script](summarize.py).

## Default behavior and follow-up

The [initial readiness log](logs/first-native.log) and [fresh repeat](logs/probe_repeat-native.log) are outside the matrix. The [LangGraph probes](records/langgraph-capabilities.jsonl) used the unmodified asynchronous durability setting with a registered saver. Before the initial transaction, the observed next node was `__start__`. After the initial commit, it was `dispatch`. Those observations say where the checkpoint was, not whether restart was impossible.

The [Mastra immediate probe](records/mastra-capabilities.jsonl) returned `WORKFLOW_RESTART_RUN_OWNED` and no receiver transaction. Exit 75 is the wrapper's explicit classification. The framework did not automatically apply a write. Primary retries wait at least 16 seconds since the observed death for the pinned default 15-second lease. The tool does not infer absence of recovery from a live owner's refusal. Direct workflow resumes and server boot recovery are different operations.

A separate [two-cut follow-up](DEFAULTS.md) was specified at **00:29:05 UTC** after seeing those initial checkpoints. [Hash](logs/defaults.sha256) · [first observations](records/defaults-1.jsonl) · [fresh observations](records/defaults-2.jsonl) · [first log](logs/defaults-1.log) · [repeat log](logs/defaults-2.log). From the earlier start checkpoint, `invoke(None)` did restore the request. The version-key branch overwrote B while the guard rejected A. After the commit both variants reused the old receipt on an unchanged instruction. Each pass had two kills shared by four continuations. Both passes happened to match. This does not estimate the default checkpoint-loss rate or guarantee future behavior. [Checks](test_defaults.py).

## Extra receiver boundary test

The [local design](ATOMICITY.md) was fixed at 00:45:47 UTC after the matched outcomes. [Hashes](logs/atomicity.sha256) · [time](logs/atomicity.time) · [observations](boundary.jsonl). A worker read and a separate editor connection bracket real calls to the unchanged `receiver.commit`. The SQLite trace callback attempts the competing write immediately before receipt lookup, following the authority read. The test uses the same connection factory implementation for all three arms with instrumentation to observe that boundary. It is a deterministic interleaving without parallel threads.

The [first run](logs/atomicity-1.log) used CPython 3.9.6 and SQLite 3.51.0. A [fresh copy](logs/atomicity-2.log) with CPython 3.12.12 and SQLite 3.50.4 matched all twelve normalized records. [Validation](logs/atomicity-test.log) checked event order, actual withdrawal commits, receipts, stale-write attribution, and seven altered records. It is a controlled implementation check for this database contract. It does not enter the 117-case study, the dataset partitions or the mathematical claim.

## Corrections and limits

[Recorded setup error lines](logs/preflight.log) are filtered excerpts with private paths removed.

- A preliminary attempt to read Mastra's native serialized snapshot as plain JSON failed to decode its binary payload. The runner uses the supported workflow state API and a separate SQL query for stored IDs. No fabricated state or manual snapshot edit was used.
- The [first interface check](logs/ui-01.log) evaluated classic scripts in separate JavaScript scopes, losing a lexical binding and breaking the earlier grid. Running the scripts together in the DOM test corrected the harness. [Retest](logs/ui-02.log) and [interaction check](logs/ui-03.log) exercised 312 states and 156 downloads in a network-disabled DOM. [The extended check](logs/ui-06.log) also tested all 39 executor selections in the matrix. A narrow-screen preview exposed a clipped caption and hidden columns. The mobile layout now fits the three outcomes under each schedule. The [last test](logs/ui-07.log) includes direct links into the matrix and the earlier study. These are functional tests, without a human usability study. The public Space and mobile devices were not exercised.
- A local hash check launched from the wrong working directory could not open its relative inputs. The [corrected check](logs/design-check.log) ran in this directory. One repeat-probe log redirection pointed at an absent folder and failed before starting its worker. The corrected invocation is retained. No experimental record was replaced by a guessed value.
- A fresh installation on this same computer is a reproducibility check only. Reader permissions, networked storage, other SDK versions, different lock semantics, third-party APIs, concurrent delivery and unattended operation remain outside the evidence. Scores are exact for these finite paths. They are not forecasts.

## Repeat the interface checks

The [DOM test](ui-test/check.mjs) runs the shipped JavaScript in happy-dom 21.0.4 and parses the styles with css-tree 3.2.1. Use Node 26.13.0. From a disposable copy of this directory run the commands below. Only run this check on the trusted files you intend to test. The program evaluates those local scripts. It opens no browser and performs no publication.

```sh
cd ui-test
npm ci --ignore-scripts --no-audit --no-fund
node --permission --allow-fs-read="*" --no-warnings check.mjs ../..
```

The test covers the first action, a different one-slot allocation, every engine, scenario, baseline and time selection, all exported JSON payloads, keyboard focus targets, control labels and the schedule replay buttons. Visual review used local renders of the isolated panel and matrix at narrow and desktop widths. The DOM test alone does not check pixel geometry, a real screen reader or the hosted iframe.
