# Which approval woke the agent?

## Question and scope

A workflow has one job. When an editorial review closes, deliver at most one report to the then-approved destination, if any. An editor may revise or withdraw an approval while the workflow waits. An earlier restart experiment covered the side effect. This one covers the preceding decision to wake. It tests application code on two real workflow runtimes. No real destination, model, email, inference, hosted scheduler, company account or cloud job is involved.

The null we intend to challenge is that persisting both the waiting workflow and the current instruction is sufficient for reliable completion through an application-managed, coalescing wake queue. A counterexample requires (1) a committed approval at review close, (2) no delivery after the dispatcher drains on recovery, (3) an intact native waiting checkpoint and (4) successful explicit recovery of the same run without changing its instruction. We predict a dirty bit cleared after a stale read can lose approvals. We also predict a separate failure when a worker consumes a notification and exits before resuming the workflow. We expect the two protections to interact. This is an implementation test and an exact enumeration of constructed histories. There is no estimate of incident probability.

## Clock and authority

Start one distinct run per history, application policy, restart condition and runtime. Each run has a durable authority row at revision 1 marked pending and an initially set work bit for admission. Each subsequent instruction is a new revision. It transactionally updates the authority and sets that bit, even for the same value. The workflow reads revision 1 in its first node. Each native waiting checkpoint must preserve the run ID and observed revision. Inject edits at three precisely ordered gaps, each by a committed transaction on the application database, isolated from the native storage database.

1. G occurs inside the waiting node after its last read and before it asks the engine to suspend.
2. S occurs after the driver observes a native suspension and before the driver finishes its initial acknowledgment.
3. P occurs after that acknowledgment in a separate process, with the native run still asleep.

The review then closes. The authority never changes after that point. These are controlled interleavings with separate persistent stores. No real network scheduler, physical power failure, concurrent writes or clock drift. The dispatcher may inspect only the work bit to choose whom to wake, except the poll-all control. A wake is permission to check, never permission to deliver. The resumed handler consults current authority inside the receiver transaction. An approved A or B requires exactly one corresponding effect. Pending or revoked requires none. The receiver records actual requests and enforces one effect per job. Draining a quiet or revoked run can be unnecessary work even if effects are correct.

## Native challenge set

Sixteen histories per cell. Quiet, then one event at each of G, S and P for each of A, B and revoked. Then six multi-edit histories, in order, as follows.

- A at G, revoke at S
- A at S, revoke at P
- Revoke at G, B at S
- A at G, B at P
- A at G, B at S, A at P
- A twice at S

Two restart conditions share a cold native store reopen. In clean runs the dispatcher drains at review close. In the interrupted condition a dispatcher enumerates and claims all eligible interrupted jobs, commits, then exits with a fixed nonzero code before any native resume. A fresh dispatcher drains the visible work. Use one controlled exit per runtime for this condition. No failed library call is an intended interruption. Verify the saved data and native state of every run before issuing any resume. Check the closed state of each resumed workflow. Then scan again with no new edit and check no extra work for closed runs. Freeze the primary observation before diagnostic rescues. In a separate process, force-resume every still-waiting run including quiet controls without changing authority. Preserve the prior observation.

## Six application policies

- **Blind, early** clears the work bit after native suspension without checking the observed revision. It also clears the bit at claim before native resume.
- **Blind, late** uses the same park behavior and keeps claimed work visible until native success.
- **Revision, early** clears the initial work bit only if the stored revision still equals the one read by the waiting node. It clears claimed work at claim.
- **Revision, late** uses that same conditional park acknowledgment and keeps claimed work visible until native success.
- **Clear first, late** atomically clears the initial bit immediately before the node reads current authority. There is no later park acknowledgment. It uses late claim acknowledgment. This tests whether, with a single worker and no crash during admission, a different ordering can use just a bit.
- **Poll all** resumes every waiting run at the close, even a quiet one. It ignores queue bits and uses the persisted native state to discover unfinished work.

Retaining a bit without a lease is only suitable with one consumer at a time. A failure during admission, an update after review close, an acknowledgment gap after final delivery, a concurrent worker and the need to replay every intermediate approval are outside this test. Earlier work separately tested a lost delivery receipt. Applying the findings to those cases would require additional work.

## Scoring and reconstruction

Use the installed, pinned Mastra workflow and LangGraph JS APIs and local stores described in the parent replay instructions. For 16 histories × 6 policies × 2 restart conditions there are 192 unique native runs per engine. Count successful exact jobs, missed approved reports, misdirected reports, duplicates, primary resumes, unnecessary resumes on histories without an approved end state and successful manual recoveries of misses. Retain ordered authority edits, bit values, stage receipts, actual writes and status checks by logical job. Normalize away native IDs and wall times only when comparing stable ledgers. Algorithms share the same set of histories. The independent Python grader must reconstruct the expected operation sequence, not just read a summary.

Extend separately with a finite model that enumerates all ordered histories of length 0 through 4 over A, B, revoked and pending, assigned to nondecreasing G/S/P slots with repeats allowed. Cross each with the six policies and two restart conditions. Report exact disagreements and include the empty history. Seek a minimal indistinguishable pair at the queue, and test a prospective lower bound on blind selection. Any additional exploration must be labeled. Do not optimize the native matrix after seeing outcomes. Record deviations and failed trials.
