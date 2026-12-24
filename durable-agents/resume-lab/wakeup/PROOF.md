# How small can a wake-up record be?

A reviewer approves a report, then cancels it. A retry delivers the first approval again. A worker that sees the approval last may wake for the wrong reason. A newer approval can also be hidden by an old cancellation. We want to decide which kind of check to run after any sequence of delivered updates.

This is a separate mathematical investigation motivated by [the workflow experiment](README.md). It targets a particular interface. **The result concerns state counts for a decision.** It offers no guarantee of exactly-once delivery, minimal database size or end-to-end latency.

## Contract

* One job has immutable numbered updates. A message gives its integer revision j from 1 through N and a symbol from 0 through K−1, for K at least 2. The bound N and alphabet are known. Revisions are globally comparable for this job. There is no wraparound.
* Messages may arrive out of order, repeat, or have gaps. The same revision always carries the same symbol. The receiver answers after **any** prefix of the delivered messages. It must return the symbol at the greatest revision it has seen. Its initial answer is 0.
* The receiver is deterministic. All information carried between observations counts toward its state. There is no external query, clock, history, separate prefix length or revision counter to consult. Computation during an update is free.
* A streaming receiver reads one full message at a time. A mergeable receiver can also combine two states for compatible histories and correctly answer on their union. Compatible histories agree wherever their revision numbers overlap. A merge receives only the two states.
* In the binary example 0 means no check due and 1 means wake and inspect. For more symbols a third action might be to request clarification. **The record contains no authorization.** The workflow must still check who is approved, whether the action is due and whether it already occurred.

## Exact bounds

| Symbols | Stream input only | Supports merging states |
|---|---:|---:|
| Two | N + 1 | N + 1 |
| K, even N | KN / 2 + 1 | 1 + N(K − 1) |
| K, odd N | K(N + 1) / 2 | 1 + N(K − 1) |

The cost of supporting merges is exactly (K−2) floor(N/2) extra states. For N = 2 and K = 3, four stream states suffice but merging needs five. Bits require taking the ceiling of the base-2 logarithm. At N = 1,000, the ordinary binary register storing either empty or the exact last revision and value has 2,001 possibilities. A decision-only record has 1,001. This saves **one logical bit**. Database engines may allocate exactly the same space for both. Keep a full revision if it is needed elsewhere.

## The binary rule

For an approval use the largest odd integer at most j. For anything else use the largest even integer at most j. Begin at zero and keep the maximum, including when merging two records. Odd means wake, even means wait.

| Delivery | Revision | Message | Encoded number | Stored maximum | Decision |
|---|---:|---|---:|---:|---|
| First | 2 | Approved | 1 | 1 | Wake |
| Second | 3 | Cancelled | 2 | 2 | Wait |
| Delayed | 1 | Approved | 1 | 2 | Wait |
| Repeated | 2 | Approved | 1 | 2 | Wait |
| Last | 4 | Approved | 3 | 3 | Wake |

Each revision j maps to j−1 or j. An earlier revision can tie the newer code only for the same status, since every code has a unique parity. The maximum has the correct answer in either case. Every integer 0 through N is reachable. A 64-bit signed integer suffices when N is no greater than 2⁶³−1. The [implementation](latest.py) uses integer arithmetic. Avoid rounding these revisions through JavaScript Number.

**Why fewer states cannot work.** Take the empty history and each alternating prefix ending at revision j with status j modulo two. Histories with different answers need different states. For same-answer prefixes of lengths i and j, i < j, append the next alternating message i+1 to both. It changes the shorter answer. It is an old duplicate in the longer history. A shared state would have to answer both ways after the exact same input. Thus all N+1 states are necessary.

**Even when duplicates are forbidden**, use just the single message at revision i or j in place of each nonempty prefix. A same-answer pair has a gap of at least two. Appending i+1 is legal for both and distinguishes them. This version uses arbitrary delivery order and queries on incomplete prefixes. With strictly increasing arrivals and no duplicates, simply retain the last symbol.

## General streaming construction

For even N put revisions (1,2), (3,4), and so on in pairs. Reserve one separate state for empty. For odd N start with (0,1), where 0 represents empty and has symbol 0. Follow with (2,3) and so on. Keep only the current pair and symbol.

* A message from a higher pair replaces the state. Ignore one from a lower pair.
* In the same pair, take the upper member's symbol and ignore a message from the lower member. If the current maximum is already the lower member, a second message at that revision must have the same symbol. An upper member overrides a lower member or repeats the same immutable update.

This uses the stated number of states. To see it is optimal, take all single-message histories for every other revision ending at N, for all K symbols. If N is even also take empty. Any two of different symbols already disagree. For identical symbols at different revisions, insert one intervening revision with a different symbol into both histories. Only the older history changes its answer. These histories are therefore pairwise distinguishable.

## General merge construction

For revision j and symbol x, let E = j(K−1). Encode the message as

    E − ((E − x) mod K)

with remainder in 0 through K−1. Store zero for empty, merge by maximum, and decode by the stored value modulo K. The K possible codes for j occupy the interval from (j−1)(K−1) to j(K−1), inclusive. Adjacent intervals meet at one endpoint, which decodes to just one symbol. All earlier intervals lie below or touch the later one. Thus the maximum over any compatible set returns its latest symbol. Maximum is associative, commutative and idempotent. The union of intervals contains precisely 1 + N(K−1) integers. Check integer capacity before multiplying.

## Why merging needs the extra states

Consider only empty and the NK singleton histories. Two different symbols cannot share a state. Neither can two equal symbols separated by at least two revisions, by the intervening-message argument. Treat empty as revision zero carrying symbol 0. Any shared state can cover at most two neighboring revisions of the same symbol.

Suppose neighbors i and i+1 shared a state X for symbol x and a state Y for a different symbol y. Compare these two legal requests to merge, preserving even the order of the two operands.

| Left input | Right input | States presented | Required latest symbol |
|---|---|---|---|
| Revision i, symbol x | Revision i+1, symbol y | X, Y | y |
| Revision i+1, symbol x | Revision i, symbol y | X, Y | x |

No deterministic merge can answer both. At the first boundary with empty there is only one possible symbol to share. So each of the N boundaries can save at most one of the original NK+1 states. This proves the lower bound 1 + N(K−1), even if the implementation only promises a correct answer for one merge of disjoint singleton summaries. The max construction works for overlapping histories and repeated merges too.

## What breaks

1. **An unseen change.** A delivered approval looks identical whether or not a cancellation is still in transit. No record of delivered messages can distinguish those worlds. The [SQLite example](receiver.py) waits for a separate check that the head of the authority log arrived before closing.
2. **Conflicting authority.** Different statuses attached to one revision make the desired answer undefined. A reset from revision 3 to 1 can leave an older approval in force. Keep eras separate or order them explicitly.
3. **Loss of identity.** Approval at version 1 and approval at version 2 both encode as 1. The code cannot serve as a revision, deduplication key or count. It cannot distinguish recipients or tell if a report already went out.
4. **Different contract.** Replaying every approved intermediate revision, proving delivery or resolving concurrent approvals without a total order requires more information. This construction deliberately computes only the most recent delivered symbol.

## Checks and related work

[Binary enumeration](order.py) checks every order up to five messages and every order with one extra identical copy. The small machine count groups possible transition tables by their behavior on a fixed alternating path. A contradiction on that path and one common continuation excludes every table in a group. It does not iterate billions of tables. [Multi-symbol checks](multi.py) explore all compatible reachable states for N = 0…5 and K = 2…5. The proof above carries the unbounded claim.

The design builds on established work on [conflict-free replicated data types](https://pages.lip6.fr/Marc.Shapiro/papers/CRDTs-Springer2018-authorversion.pdf) and [mergeable summaries](https://users.cs.utah.edu/~jeffp/papers/merge-summ.pdf). The restricted bounds and experiments are derived here. No claim of historical priority is made.
