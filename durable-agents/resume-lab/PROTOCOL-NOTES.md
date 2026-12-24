# Run notes

Before the first workflow execution, the fresh-read guards short-circuit when the fresh state is pending or revoked. Only the optimistic variant also contacts the receiver for a saved no-op, as specified in the final policy in the plan. Thus the policies differ in how they handle a newly approved revision that arrives after a negative read. A conditional operation validates (job, version) and requires immutability within a version. A conflict permits one additional attempt with the current instruction. Repeated revisions are outside the main matrix.

Time receipts are local records, not externally notarized. All runtime adaptations, including failed or partial executions, will be recorded below.

The first end-to-end execution started at the timestamp in evidence/receipt.json. It used a single local process at a time with one V8 background worker. Both stores completed their native resume and restart checks on the first attempt. No runtime source changes were needed. The two receiver digests matched. The first independent check recovered the full ledger. A TypeScript narrowing fix for literal true and for the interrupt union was made before executing any workflow. No cases were omitted.

## Follow-up after inspecting the scores

Both the saved and the freshly read guards were already visible. The apparent advantage of the optimistic policy confounds when it reads with whether it asks the receiver to check a negative decision. Using the same receiver opportunities, cross both factors and keep the additional treatments separate from the measured runs. Require bit-for-bit agreement on the effects of the two observed corners first. Include a stronger central-authority control in which the receiver gets only a job ID and the contract, then resolves the latest state itself. Count receiver requests and reads separately. Show a second edit on retry as a counterexample outside the bound. Check cases with the same saved business input but incompatible recovery actions if the receiver cannot deduplicate and the sender gets no delivery information. This follow-up is descriptive, not a new workflow run.
