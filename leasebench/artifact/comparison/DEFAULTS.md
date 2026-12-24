# Descriptive follow-up · Can the default checkpoint be used?

This small follow-up was defined **after** the matched results and initial capability probes. It does not revise either. An initial LangGraph default timing probe found only a start checkpoint before a write. A stored start can be enough for a replay. Treating it as an unrecoverable job would be premature.

Keep the original LangGraph and SQLite pins. Leave durability unspecified. Execute exactly one fresh before-cut and one after-cut for the initial A request. Clone the resulting local workflow and receiver state into two branches. Apply a version key or a transactional guard on recovery. For the after cut, issue the initial A through the version key so its cached receipt has the same key in both branches. That initial authorized write would also pass the guard. There is no initial transaction in the before cut. These two pairs probe recovery-time application policy. They are distinct from the 117 rows.

- Before the initial commit, apply the user edit and have B arrive first, then give A a single explicit native resume with no input.
- After the initial commit, keep A active and retry once. Require reuse of the receipt when a retry reaches the receiver.
- Record the checkpoint observed from a fresh process. If the durable input is absent or an SDK request cannot be replayed, record it as unavailable along with the surviving history. Do not synthesize input or impute a stale effect. Record a failed implementation separately from unsupported recovery. Report the realized checkpoint and receiver sequences, including changes under repeat. A single successful recovery cannot establish reliable default durability.

Mastra in the matched experiment already uses the default workflow engine and default workflow lease with explicitly configured file storage. The separate immediate probe distinguishes an ownership refusal from an effect. No rapid retry loop or lease bypass is part of this follow-up. The minimal executor has only its one application-defined durability mode.

