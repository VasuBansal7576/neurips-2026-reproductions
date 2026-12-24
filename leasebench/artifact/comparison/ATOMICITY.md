# Can the worker check once and trust the result?

Exploratory two-connection SQLite test, specified after the matched study and before its own runs. This is a developer check of the transaction boundary. Keep it outside the paper verdict, the matched count and all dataset partitions. No new framework processes, worker threads, model calls or remote writes are involved.

Use the original [receiver](receiver.py) unchanged. Begin with A authorized and no previous effect. A separate editor withdraws permission. Test a single dispatch at tick 2 with a three-tick audit window. Compare a key alone, a worker that checks once before sending to the version-key receiver, and a receiver that checks authority inside the same immediate transaction as the effect. Record the same worker read for every arm, with only the worker-check arm conditioning on it. The worker can skip the request entirely. A receiver can return a rejection.

For each arm use four deterministic orderings of a single withdrawal attempt.

1. Commit withdrawal before the worker reads authority.
2. Commit it after the worker reads but before the receiver transaction starts.
3. Try it from a second connection just after the receiver reads authority but before its key lookup. Use SQLite tracing on the unmodified transaction, a zero busy timeout, and a second connection. If the edit cannot acquire the write lock, record the refusal and retry it once after the effect commits.
4. Commit it only after the receiver completes.

The external ledger dates withdrawal by its actual commit, at tick 1 for a completed early edit and tick 3 for a later one. Record the editor attempt phase separately. An attempted withdrawal does not retroactively revoke a committed effect. Do not claim that a failed editor attempt protected the user.

Expect a key alone to write stale A in orderings 1 and 2. Expect a worker-only check to prevent the first but miss the second. Expect the transactional guard to prevent both. In ordering 3 expect all three immediate transactions to block the editor, leaving one effect followed by a committed withdrawal. Ordering 4 should produce the same physical ledger with no lock conflict. A stale commit in the guarded arm, missing intervention, missing writer refusal in ordering 3, absent final withdrawal, or extra effect contradicts an expectation. Preserve and report deviations. Independently check dispositions, the two observations, the withdrawal attempt and commit, the external ledger and the terminal state. Repeat from a fresh directory. This is a serial interleaving on one local database. It does not measure network races or provide a general concurrency proof.
