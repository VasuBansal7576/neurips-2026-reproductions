# Bring a versioned receiver log

Use this contract for a single mutable destination with immutable instruction versions. Examples include the routing target of one report or the published revision of one document. The benchmark receiver is local. Never use a real production destination in a replay.

## Inputs

The command `python3 -B ledger.py path.json --horizon 4` reads one JSON object. Pass just the three arrays below or a complete replay object containing them under `receiver`. Nested keys are strict. Use one event order certified by the service. A timestamp from each client alone is insufficient. Replace private payloads, addresses, IDs and receipt keys with synthetic labels preserving equality. A larger integer horizon up to 128 is supported for local diagnostics.

```json
{
  "instructions": [
    {"tick":0,"version":1,"active":1},
    {"tick":2,"version":2,"active":2}
  ],
  "attempts": [
    {"id":1,"tick":3,"v":2,"active":2,"status":"committed","receipt":1},
    {"id":2,"tick":4,"v":1,"active":2,"status":"committed","receipt":2}
  ],
  "effects": [
    {"id":1,"attempt":1,"tick":3,"v":2,"active":2,"token":"report/2"},
    {"id":2,"attempt":2,"tick":4,"v":1,"active":2,"token":"report/1"}
  ]
}
```

The ledger above is the receiver object from [the minimal failure](fixtures/minimal-version-before_new.json). It is expected to fail. The [matched control](fixtures/minimal-guard-before_new.json) rejects the last attempt, sets its receipt to 0 and omits the second effect.

- `instructions` starts at tick 0. Ticks and positive version numbers strictly increase. An active row sets `active` to its own version. A revocation increments the version and sets `active` to 0. Keep the change before any attempt at the same tick. A renewal gets a fresh version.
- `attempts` contains at most one transaction per tick from 1 through the horizon. The ID counts upward from 1. `v` is the originally requested version. `active` comes from the receiver authority at transaction time. `committed` creates the next receipt, `reused` cites a past one and `rejected` has receipt 0. A crash before the transaction creates no attempt. A crash after commit still has an attempt.
- `effects` includes exactly one row per newly created physical effect, in receipt order starting at 1. Keep `attempt`, `tick`, `v` and `active` from the matching transaction. `token` is the pseudonymous key, at most 128 characters. Do not collapse repeated physical writes into one row.
- A closed horizon and complete ledger are required. Unknown commits, concurrent writes with no service order, retriable partial updates, multi-slot transactions and reused version identifiers need a richer contract. Resolve those before normalizing.

## Exit codes and Python integration

```python
from pathlib import Path
from ledger import check_receiver, parse

record = parse(Path("fixtures/minimal-version-before_new.json").read_text())
report = check_receiver(record["receiver"], horizon=4)
assert report["validity"] == "0010"
assert [4, "stale_overwrite"] in report["findings"]
```

**0** means the supplied contract passed. **1** means a physical duplicate, stale write, wrong-version receipt, missing current version or wrong final destination was observed. **2** means invalid or incomplete evidence. A historical reuse appears in `historical_reuse_ticks` even if it causes no new effect. `safe` is scoped to this write contract and window. A historical reference is not authorization to do anything next. No earlier effect is deemed undone by a revocation. Delivery scores are omitted for paths containing a revoked state.

## Where to instrument

At a LangGraph node or Mastra step, keep the original instruction version stable across retries. Record the workflow's observed reply separately. At the receiver, within a single serialization boundary, compare the authoritative instruction, look up the immutable key, and apply and log the state change. The example [transaction](receiver.py) uses `BEGIN IMMEDIATE` on the same database as the authority and receipt ledger. The guard precedes even a cache lookup. A read in the worker followed later by a remote write leaves time for another edit. Run [the two-connection check](atomicity.py) with `python3 -B atomicity.py` to exercise that interval on the local database.

The test's receiver is itself the simulated effect. A transaction in an application database does not make an external email, purchase or publication atomic with that database. A remote service needs its own appropriate conditional operation or durable protocol. Reconcile uncertain effects before retry. This harness does not prove end-to-end exactly-once semantics.

The separate [earlier ledger format](../revisions/README.md) uses attempt offsets and no revocations. Its fields differ. Use this version when you need transaction ticks or withdrawal. The [policy simulator](../README.md) has a different state space, including expiring receipts. Never use these normalized ledgers as a substitute for that simulator's observation log.
