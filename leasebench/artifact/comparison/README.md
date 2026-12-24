# One retry, two destinations

**A unique key can authorize the wrong outcome.** A worker preparing A dies. The user asks for B. B commits, then the original worker resumes. No duplicate version occurs. Yet A becomes the final destination. The version key answers “Have I written this instruction before?” The missing question is “Is this instruction still authorized?”

[Interactive replay](../index.html#matched) · [Minimal failure](fixtures/minimal-version-before_new.json) · [Guarded control](fixtures/minimal-guard-before_new.json) · [Matched outcomes](matched_runs.csv) · [Every dispatch](dispatches.csv) · [Design](PROTOCOL.md) · [Run evidence](EVIDENCE.md)

## Run a failure locally

From the directory containing this README, use Python 3.9+ on a POSIX host. No SDK, service or model is required. The first command creates two short-lived SQLite workers with a simulated report receiver. It intentionally kills each blocked child, reopens its state in fresh processes and compares the resulting histories with the shipped fixtures.

```sh
python3 -B replay.py
```

Add `--restore` to restore an older workflow database after B commits. Add `--save my-fixtures` to save the two verified records in a new directory. To inspect existing Mastra or LangGraph evidence without running an SDK, run `python3 -B replay.py --recorded --engine mastra` or change `mastra` to `langgraph`. Changing the engine here selects an actual recorded pair. The interactive page works from local files and plays back recorded runs.

### Put the receiver in CI

```sh
python3 -B ledger.py fixtures/minimal-version-before_new.json
```

That deliberate failure returns **1**. Run the matching control separately.

```sh
python3 -B ledger.py fixtures/minimal-guard-before_new.json
```

The passing control returns **0**. Malformed or unverifiable evidence returns **2**. For your own records pass a single JSON ledger in the [receiver schema](LEDGER.md). The [Python function](ledger.py) works without the supervisor or SDK. The validator checks the supplied history. It cannot witness an omitted external effect.

For the complete experiment run `python3 -B audit.py --suite records`, `python3 -B summarize.py` and `python3 -B -m unittest -v`. The suite checks whether the intended positive **and negative** controls really occurred. A conforming suite includes unsafe cases. Use `audit.py --case FILE` for strict validation of one supplied fixture and `ledger.py FILE` for a custom receiver.

## What changed the outcome?

Each executor produced the following counts. The core comprises one uninterrupted control and ten two-slot recoveries. The two diagnostic one-slot schedules are reported below. Classifications overlap. There are nine active delivery cases and two revocations in the core.

| Application receiver | Safe / 11 | Repeated version | Stale write | Overwrote correct B | Stale but ended at B | Active handoff / 9 |
|---|---:|---:|---:|---:|---:|---:|
| Unconditional | 2 | 5 | 8 | 4 | 2 | 5 |
| One key per version | 7 | 0 | 4 | 2 | 1 | 7 |
| Version key + transactional authority | 11 | 0 | 0 | 0 | 0 | 9 |

The contrast between unconditional and version-key delivery removes all five duplicate schedules. The second contrast removes four stale schedules even though there are no duplicates left to remove. Two of the four are the same arrival order with different checkpoint histories. A third is a masked stale write, and the fourth occurs after revocation. A guard can prevent subsequent effects. It cannot recall a report that was lawfully written earlier.

| Schedule | What a weaker check would miss | Decisive evidence |
|---|---|---|
| `before_new` | Each version committed exactly once | The receiver shows B then A. The current instruction was B at both commits. |
| `before_old` | The final destination is correct | A committed after the edit. B later concealed that stale write. |
| `before_restore` | Only A appears in the final workflow database | The operator restored a pre-B store. The external B receipt remained. |
| `after_keep` | One successful logical reply | An unconditional retry left two A effects. The version key reused the first. |
| `after_revoke` | A cache hit looks like permission | The version key can return a historical receipt. The guard explicitly rejects the stale request. |

[All-schedule figure](matrix.svg) · [Interactive row-by-row replay](../index.html#match-matrix). Run `python3 -B matrix.py` to check both views from raw data. Add `--write` to regenerate them.

### The counterexample to relying on a guard

One dispatch slot remains after the edit. Trying A first consumes it, even if the receiver rejects A. In `scarce_retry` **all three policies missed B on all three executors**. Spending the same slot on B instead delivered B in every `scarce_current` branch. A remained pending. This is an improvement at the four-tick handoff, with a future cleanup obligation. A scheduler can prioritize current work before consuming the slot. A receiver still needs an authoritative check because scheduling information can become outdated.

### What if permission changes after the worker checks it?

Run `python3 -B atomicity.py`. This [separate SQLite test](ATOMICITY.md) uses the same receiver and a second local editor connection. The worker reads permission, the editor commits a withdrawal, then the request arrives. A worker-only check still writes A. The guard reads the current authority inside its transaction and rejects A.

| When the editor tries to withdraw A | Key alone | Worker precheck | Transactional guard |
|---|---|---|---|
| Before the worker reads | Stale write | Skipped | Rejected |
| After the worker reads, before transaction | Stale write | Stale write | Rejected |
| While the write holds the database lock | A then withdrawal | A then withdrawal | A then withdrawal |
| After the receiver commits | A then withdrawal | A then withdrawal | A then withdrawal |

In the third row the second connection actually returned a busy error. The editor retried once after the write. Its eventual ledger equals the fourth row even though its initial intent arrived earlier. The guard enforces **committed authority**, with no protection against a withdrawal that has yet to acquire the lock. [All 12 interleavings](boundary.jsonl) · [independent checks](test_atomicity.py) · [first log](logs/atomicity-1.log) · [second installation](logs/atomicity-2.log). This follow-up is outside the matched totals.

### The paper connection

[Proposition 4.1 of Modirshanechi et al.](https://arxiv.org/abs/2605.06145v2) motivates keeping three ways of scoring the same trajectory separate. In the assigned **absorbing** two-step specialization, the verified winners are FFF for discounted occupancy (169/400), FJ for success at step 2 (1/2) and J for discounted first arrival through step 2 (9/25). Those are the organizer's derived numerical inputs and an independent exact proof. The workflow experiments are an original application with four ticks, changing authority and **nonabsorbing** intermediate validity.

Let `x` be current validity after each transition, with the final state held fixed thereafter. Use γ = 13/20. The first valid tick earns γ raised to its zero-based index. The deadline score is x₄. Occupancy is (1−γ)(x₁ + γx₂ + γ²x₃) + γ³x₄. For `before_new` the recorded paths are

| Receiver | Path | First hit | Deadline | Occupancy |
|---|---|---:|---:|---:|
| Version key | `0010` | 169/400 | 0 | 1183/8000 |
| Guard | `0011` | 169/400 | 1 | 169/400 |

The first-hit reward is identical even though one run undoes the correction. The occupancy difference is γ³ = 2197/8000. In the old-first order both receivers instead score `0001`, yet one committed stale A. Even these three validity objectives cannot replace a separate side-effect audit. Revocation has no delivery score. Earlier LeaseBench simulations use a different finite normalization. Discounted occupancy describes reward over states, with no claim about operating an always-on service.

## What belongs to the executor?

| Executor and local store | What actually persisted | Intervention and limits |
|---|---|---|
| LangGraph 1.3.2, SqliteSaver 3.2.0 | Thread values, next node and reply | We set `durability="sync"` and explicitly invoked with `None`. The default is asynchronous. [Separate probes](DEFAULTS.md) address it. |
| Mastra core 1.89.0, libSQL adapter 1.34.0 | Workflow snapshot, active step, prepared input, terminal output and run ownership | File storage is configured. The default workflow engine uses native `run.restart()` after lease expiry. A separate immediate request was refused by the live lease. |
| Minimal durable loop | SQLite pending row and eventual receipt | Application-owned reference implementation. No built-in lease, distributed owner fencing or background recovery. |

Each pair agreed on all 39 receiver ledgers. That agreement is expected when the same inputs reach the same receiver. The study tests whether each pinned executor actually restores the required inputs and what a common application policy then does. It does not rank runtimes, benchmark latency or assert SDK defects. Framework ownership of a run does not tell the receiver whether a separate v2 instruction superseded v1.

All starts use explicit durable storage. The supervisor triggers restart, orders requests, enforces the budget and injects the rollback. Native time-travel APIs, automatic discovery after restart, concurrent ownership, distributed network partitions and automatic revocation of a remote side effect are untested. There is no evidence here for a hosted service, LLM policy, autonomous task discovery or real-user failure frequency.

## Re-run the SDK cases

Use a fresh copy on POSIX with CPython 3.12.12, SQLite 3.50.4, Node 26.13.0 and npm 11.20.0. The Python [pins](requirements.txt) and [npm lock](package-lock.json) include the transitive versions. Only dependency installation needs public registries or populated caches. Run `npm ci` here, never in the release folder you intend to upload. The private environment and package binaries stay out of a public release.

```sh
python3.12 -m venv env
env/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts --no-audit --no-fund
env/bin/python -B run.py --out fresh
env/bin/python -B audit.py --suite fresh
env/bin/python -B summarize.py --records fresh
```

The last command compares regenerated CSV, fixtures, summary and all UI data byte for byte. Each new file is opened exclusively. Set `--engine langgraph --policy version --schedule before_new` on `run.py` for one condition, then use `audit.py --group fresh/langgraph-version.jsonl`. For individual installed pairs use `env/bin/python -B replay.py --engine mastra`. A Mastra retry waits for the default ownership lease to lapse. Tests use a local writable temporary directory, one worker at a time. The Node worker is started without network permission. Child processes receive only a small environment allowlist, with tracing disabled. Use a local disk supporting SQLite locking.

For the timing probes, `env/bin/python -B run.py --capabilities --out observed` checks default readiness. `env/bin/python -B defaults.py --out observed/native.jsonl` attempts native LangGraph recovery. Timing-sensitive outcomes may differ. They are excluded from the matched evidence. See the [evidence notes](EVIDENCE.md) for observed states, log paths, known failures and limits.

## Rights and attribution

[MIT](../LICENSE) covers the original code and synthetic data. Built with Codex. The SDKs and their binaries are not redistributed. See [LangGraph persistence](https://docs.langchain.com/oss/python/langgraph/persistence), [Mastra workflow recovery](https://mastra.ai/docs/workflows/overview), [Mastra license including separate enterprise terms](https://github.com/mastra-ai/mastra/blob/main/LICENSE.md), [libSQL](https://github.com/tursodatabase/libsql) and [Zod](https://github.com/colinhacks/zod). Only local workflow and storage interfaces are used. The paper and all third-party materials remain under their respective terms.
