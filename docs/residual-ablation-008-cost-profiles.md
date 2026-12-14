# RESIDUAL-ABLATION-008 — persistent exact computational cost profiles

Development extension of the meta-planner. No production defaults or stage changes.

## Addressed limitation

007 repeatedly calibrated strategies before choosing a schedule; its development calibration alone cost 1,468,376 attempts. 008 introduces a persistent local SQLite store for exact action observations. It avoids measuring an already observed action again, including failed attempts at the same cap, and treats the first ordinary solve as a calibration observation. Incremental calibration executes only missing requested actions whose reserved cap plus dispatch fits the remaining budget. A database close/reopen does not lose completed calibration progress.

A profile is bound to the exact ordered observation rows, ordered target columns, exact integer/rational values and types, AST node ceiling, strategy and action cap. It also binds the Python version and hashes of the six source modules implementing the profile and portfolio. Changed input order, target order, numeric type, engine version or cap never silently inherits another action's measured cost. Only static attempt counts and compatible-set digests are cached, not expressions or scientific verdicts. The selected arm always reruns the mathematical search. Result vectors are checked against observations and complete normal-form set digests must agree across measured arms. Conflicting deterministic replay, identity mismatch, incompatible expressions or changed row checksums fail closed. SQLite transactions protect the insert-and-conflict check. Hashes detect inconsistent data, not malicious tampering; a trusted local database and execution environment are assumed. Concurrent callers may duplicate calibration before the write transaction; their costs are not hidden.

The observed-action minimum is exact only over the supplied, budget-eligible, fully measured finite action set for that exact workload and engine, assuming deterministic replay. Partial coverage is labeled BEST_MEASURED_ACTION. Unknown workloads use an explicitly labeled unmeasured baseline (prefer separate fixed inverse) or exploration; they receive no transferred optimality certificate. No inferred success threshold is used for cap-sensitive adaptive actions. A known incomplete action is not rerun at the same cap. A result without complete search exposes no fits. This is profile reuse, not generalization, a proof of solver completeness, or a cache of mathematical results.

## Local validation

Four tests passed on extracted exact source dependencies from the prior PR revision: incremental calibration across database reopen; cap-sensitive failure isolation and budget limits; engine fingerprint invalidation, checksum corruption, deterministic replay and mathematical disagreement rejection; exact workload identity. Local Git blob IDs: cost_profiles.py 3079bc5ad12f7d2cacd23493af958328781b8b22, test_cost_profiles.py 3d86ffc77a2558138f51c58fceec7719f7fd0486, bench_cost_profiles.py 688e3f0c95ebf34e08adaf3da907a97f7b7741f3.

Three public development workloads, all five strategies at action cap 200,000, cold solve followed by incremental calibration and database reopen. Search attempt totals include one unit per actual launch. The first cold solve is reused as one of the five action observations.

| Workload | Cold solve | Additional calibration | Initial full cost | Warm solve | Repeat calibration |
|---|---:|---:|---:|---:|---:|
| single7 | 822 | 7347 | 8169 | 822 | 0 |
| pair9 | 10635 | 51502 | 62137 | 6989 | 0 |
| sparse7 | 3294 | 14975 | 18269 | 2688 | 0 |
| total | 14751 | 73824 | 88575 | 10499 | 0 |

All 15 distinct action observations completed. Complete compatible-set signatures matched across all five arms in each workload. Reopened stores served all 15 repeat calibration requests with zero new search launches. All three altered-row-order workloads were classified as unmeasured and used the fixed baseline. This is intentional conservative invalidation, not cross-workload transfer. The warm solver still reruns a search; it costs 10,499 attempts versus 14,751 for the cold fixed baseline (28.8% reduction). The initial cost including calibration is much higher than a direct solve. Under the illustrative assumption of identical repeated workloads and no profile invalidation, at least 18 further three-workload cycles after initial calibration (19 cycles total) are needed to break even against repeated cold fixed search. Zero repeat calibration attempts excludes database I/O, hashing, signature verification, and reads; these costs are not zero. CPU measurements are diagnostics from one local run, not a physical speedup claim. No independent frozen targets, calibration transfer, or runtime optimality claim follows.

## CI and remaining gates

Reproduce: PYTHONPATH=src python scripts/bench_cost_profiles.py; python -m pytest src/test_cost_profiles.py -q. CI checks the exact attempt matrix, cache reuse, cap-specific failures, and provenance/conflict regressions; publishes cost-profiles.json. Local tests used the extracted dependency modules, not a full installed repository.

Outstanding: reduce initial calibration by analytic cost bounds and independently tested transfer; calibrate uncertainty for unfamiliar workloads; maintain persistent resumable search states rather than only cost observations; authenticated external provenance, concurrent calibration deduplication, database size and physical resource limits; integrate persistent profiles with the full finite-scenario meta-policy compiler; first-fit scheduling, dynamic memory eviction, parallel reasoning, correlated noise and scientific uncertainty; verified mathematical operation knowledge and independent cross-domain representation invention. OMLE-X 015 remains gated. The store is optional and cannot establish general computational optimality or scientific superiority.
