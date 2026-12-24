# Inputs and audit trail

## Source boundary

[Assigned claim](https://neurips-2026-mlintern-repro-papers.static.hf.space/index.html#2605.06145) · `neurips2026-arxiv-2605.06145/claim-finite-incompatible-goal-objectives`

[arXiv:2605.06145v2](https://arxiv.org/abs/2605.06145v2), version stamp 22 October 2026, by Alireza Modirshanechi, Benjamin Eysenbach, Peter Dayan and Eric Schulz. The relevant definitions appear in Sections 3–4. Appendix D.1 proves the symbolic witness. The post-transition convention also follows Eq. 2. The optimality requirement for all state-goal pairs means that a conflict at even one pair excludes a common optimum. Appendix G.1 discusses goal priors. No claim is made about the rest of the paper, learning performance, author training code or alternative terminal semantics.

| Material inspected | SHA-256 |
|---|---|
| Assigned JSON supplied to the run | `b96269a3664167681c26d3de8d583988072b6118a41ec8b5a0f6af816202574f` |
| v2 PDF | `5bcff1dc3c9c2f2172887fda7d72e80edd5fa7a34fada346583bf3e72bc474a8` |
| Supplied text extraction | `f817a00c51fd455f916bdf49da269b39aeebc97970b79df7203f4d47d61a2272` |
| Local pre-run protocol, 2026-12-11 20:52:41 UTC | `c54d5c579efb149a7800246179abb0f306eaed34bec07a8cbbcdd1163177959e` |
| Subsequent exploratory plan | `2399630aea1a21141e6c7bc3c8c9115c08fcd514629b4177c979633bd454e578` |

Only the numerical and structural inputs needed to rerun are distributed here. The source card and paper are linked, not relicensed. The card reference to a poster was not used as source code. A prior exploratory pilot existed in a separate workspace. The assignment exposed the known target and pilot location. No pilot implementation, results or user interface were imported or consulted. The independent verifier and solver were both written in the same Codex session. Their independence is algorithmic, with shared task assumptions. The local protocol hash documents intent without an external timestamp guarantee.

Codex wrote and executed the original code locally and drafted technical materials. This package includes manual design choices made within that session, in particular the absorbing completion required by the task, the factorial extension, the tie convention and the choice of diagnostic examples. The two plots are deterministic transformations of the raw simulation. They are new figures. The assigned claim is a proposition, with no author curve or uncertainty band to digitize. The companion tools use original HTML, CSS, JavaScript and SVG. MIT applies to original software and synthetic data only.

## Files

- `inputs/fixture.json` defines the graph. `inputs/targets.json` is read by the audit after solving, never by the solver. The certificate stores optimal Bellman tables separately from an example start-optimal policy. Unlisted absorbing actions are forced. Finite-horizon decision rows exist only before the cutoff. At s3 after step two ET and OW have no decision remaining.
- `results/regions.csv` gives the joint maximizers and gaps, with plus signs denoting tied routes. Probe labels include equality and two-sided changes of 1/100000. A lattice point and a probe can coincide.
- `results/grid.csv` has one row per cell and policy. H is the handoff tick, B the token budget, L the lease, h the block probability, d the revision probability and revision the possible change tick. The durable and key flags control evidence survival and a per-version lock. All exact outputs can be read with Python `Fraction`. ET_min and ET_max bound handoff probability among all primary ties for planners. For fixed rules they coincide. Repeat counts any extra accepted send on a version. Tokens is an expectation. `groups.csv` averages the six budget × discount cells per stratum.
- `results/paths.csv` checks all horizons, lease lengths, lock and storage combinations at B=3, h=1/4, d=1/2 and γ=13/20. Leaves count histories under each selected policy, not independent samples. `histories.py` receives the chosen action function but implements event dynamics separately.
- `results/deadline.csv` joins to grid cell IDs and reports distinct frozen and updated outcomes after an unexpected shortening. `results/adaptive.csv` uses the signed pre-clipping estimation error and the actual clipped estimate. `results/boundary.csv` contains the rate sweep and local two-action values.
- `results.json` records the comparison, inputs, paired effects and exact summaries. For example, `durable regret OW ET_max` means the deadline optimum minus the highest deadline success among all first-hit maximizers in durable cells. `OUTPUTS.sha256` hashes the regenerated results. Logs preserve machine-specific timing outside these hashes.

## Replication scope

The independent forward evaluation checks policy values, event mass conservation and the performance-difference identity. It shares dynamics with planning. The separate history expansion checks the shared transition assumptions on a subset. The scheduler has perfect knowledge of observed state, including past acceptance, and the revision and block processes have no hidden correlation. Durability is costless in the model. The two handoff times are explicitly disclosed to the updated scheduler at the intervention. The study cannot rank real systems or identify rates from one trace.
