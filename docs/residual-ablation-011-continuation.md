# RESIDUAL-ABLATION-011 — target-specific continuation

## Scope and implementation

010 checkpoints target-independent canonical grammar construction. 011 adds a separate trusted local SQLite checkpoint for target-specific complete search using a validated lower-layer CatalogSession. It retains ordered observation vectors, compatible normal-form representatives, the next final-layer query and candidate ordinal, the active phase, partial retained index keys, pending indexed hit ordinals and cumulative charged counters. Every successful advance commits one atomic snapshot. A process killed before commit may lose that chunk; committed progress remains.

The engine supports forward scan and exact indexed search. A requested mode switch takes effect at the next query boundary, after finishing any active scan, index construction, probe or hit enumeration. The shared ordered traversal means earlier completed queries are not restarted. One retained projected index is shared across queries with the same partition and support; changing that group evicts it. An index that is evicted and later required must be rebuilt. A partially constructed retained index resumes at its committed insertion ordinal. Restoring a retained index reconstructs its in-memory hash buckets and checks persisted projected keys against stored vectors. This restoration is not free, and is reported separately from newly charged insertions.

Indexed addition, subtraction in both directions and multiplication use exact arithmetic and retain every compatible partner. Multiplication with a zero factor and nonzero target coordinate cannot match; all-zero support with a compatible target requires scanning. Multiple targets share the union of indexed hit ordinals, each checked against the actual observation columns. Sparse observation collisions preserve distinct exact polynomial identities. Index capacity is a retained-entry limit (0–4096), not a physical memory limit. The current policy uses a single index, not the global allocation algorithm of 005/006. No global optimum is asserted.

## Integrity and resource accounting

Checkpoint identity includes ordered workload identity from cost_profiles, grammar and actual ordered catalog ASTs, retained-entry capacity, relevant engine fingerprint and continuation source hash. The snapshot uses a SHA-256 checksum, size cap 32 MiB, SQLite BEGIN IMMEDIATE transaction, basic cursor/counter and phase checks, fit AST and observation verification, and index projection checks. This protects against accidental corruption and wrong configuration in a trusted local environment, not malicious re-signing or an independent proof of enumeration completeness. Persisted vectors and hit lists are not independently replayed to establish completeness. The snapshot stores compatible hypotheses internally but the public result exposes them only at complete termination. Each call accepts a cap of 1–200000 newly charged actions; cumulative work may exceed a single-call cap. It does not impose a global lifetime or physical resource budget.

Counters separately charge vector materialization, query setup, index insertion, batch probe and candidate evaluation; one batch probe may look up several target keys. These are not the exact same counter semantics as 009 or a CPU cycle model. Restoration, hashing, serialization, validation and SQLite work are measured in process CPU but not charged to the static cap. No completed query or vector is recharged merely because a checkpoint is reopened. Index eviction/rebuild and uncommitted crash work can repeat. The existing cost profiles and meta-planner are not silently reused for this different cost model.

## Local verification

Seven pytest cases passed (7 passed in 3.08s) on locally extracted source dependencies. Three parametrized cases cover 3, 7 and 9 AST nodes, two observation grids each and scan/index/mixed chunk schedules: 18 chunked complete searches compared with the existing shared forward engine, with 12 uninterrupted same-mode counter/result comparisons. Tests explicitly resume a partially constructed index (one entry committed, then a second), switch at a query boundary, verify zero-capacity scan fallback, reject mismatched workload/configuration and corrupt checksums, and verify that completed checkpoints spend zero new search work. An actual subprocess exits abruptly during the next chunk before commit; the previous checkpoint remains intact. Two concurrent subprocesses advance the same database with separate 40-action chunks and produce cumulative counters 50 and 90 in either order; the result and counters match uninterrupted execution. The initial local assertion expected 88 queries instead of the correct 100 for the seven-node partition geometry; it was corrected before the final passing run.

Local final source blobs match GitHub: continuation.py dceac77b05122bb6bd46bcc41911f582c0ed7eed; test_continuation.py 65229c83ff69f9b766b6cc2c85e6d8a51774006d; bench_continuation.py 5a32d139962293912155b7ea218cbdc4a53bdead.

## Development experiment

Six workloads, dense and sparse at 7,9,11 nodes, all compared with complete shared-forward search. Four complete execution paths per workload: uninterrupted scan, uninterrupted indexed, interrupted then resumed indexed, scan prefix then indexed continuation. Each interrupted run first commits a prefix of vector count + 200 charged actions, and then completes with a second budget. All 24 completed paths agreed with the reference compatible hypothesis sets. The restart comparator is the measured prefix cost plus the independently executed full indexed cost (not a separate timed restart worker). All alternatives use the same prepared catalog; its one-time build cost is not included in the following per-query comparison.

| Size | Grid | Direct scan | Direct indexed | Resumed indexed | Switch scan→index | Discard prefix + restart indexed |
|---:|---|---:|---:|---:|---:|---:|
|7|dense|3552|895|895|1149|1207|
|7|sparse|3552|1406|1406|1643|1718|
|9|dense|16475|3403|3403|3845|4158|
|9|sparse|16475|5863|5863|6262|6618|
|11|dense|118673|20188|20188|22661|23417|
|11|sparse|118673|38238|38238|40495|41467|
|total||277400|69993|69993|76055|78585|

The resumed same-mode engine saves exactly the committed prefixes (8592 charged attempts; 10.93% vs discard-and-restart). Switching saves 2530 (3.22%) vs discard-and-restart on this sample, but is more expensive than beginning indexed (76055 vs 69993). This is preservation of prior work, not an optimal strategy-choice guarantee. For 11-node sparse observations, 299 and 1479 distinct compatible polynomials remain.

Single local in-process process-CPU totals across the six paths per arm: direct scan 1623.98 ms, direct indexed 1327.44 ms, resumed indexed 1487.42 ms, switched 1526.46 ms. These include checkpoint I/O, restoration and validation, exclude shared catalog build and independent post-result scoring, and are not matched isolated repeats. Resume consumes approximately 12.1% more CPU than direct indexed despite identical charged work. No reliable physical speedup over restarting is established. The snapshot design trades simpler transactional consistency for repeated serialization and restore overhead.

## Remaining gates

The target-specific state is resumable for the two new modes, but existing globally planned and adaptive portfolio searches still have independent execution paths. Integrate exact global plan execution checkpoints, 009 bounds and 008 cost profiles with a common action accounting scheme; avoid applying old certificates to the new counter model. Optimize partial index eviction and restoration, checkpoint only deltas, support immediate mid-query mode changes where sound, verify byte/CPU limits and cross-process physical timings. Independent frozen workloads, calibrated noise, verified operation invention, APEDP-X boundary and OMLE-X 015 remain gated. No scientific superiority or unrestricted global optimality claim. Stage and production defaults unchanged.

Reproduce: PYTHONPATH=src python scripts/bench_continuation.py; python -m pytest src/test_continuation.py -q. CI publishes continuation.json and checks deterministic counts, complete-set parity and resume accounting. Full installed-repository CI remains necessary.
