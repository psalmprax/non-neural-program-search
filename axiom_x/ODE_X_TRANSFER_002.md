# ODE-X cross-problem obstruction inheritance — development 002

This is a new public development experiment, not a modification of experiment 001, not independent preregistration, and not a novelty or superiority claim. Stage 3–7 remain blocked.

## Mechanism and hypothesis

Given raw integer observations (x,y) with four coordinates, form a typed feature grammar consisting of a constant, four primitive coordinates and all ten pairwise products (including squares). The full quadratic model has fifteen coefficients. For each source problem, eliminate the five affine columns in the augmented exact-rational design. The remaining rows encode linear combinations that annihilate the affine basis. A nonzero target residual is an obstruction to an affine explanation. A candidate product feature is a single-feature repair if its residual column is proportional to the entire target residual with nonzero scale. Exactly one such feature is required to record a repair. Rank-deficient, affine-consistent or ambiguous/multi-feature failures do not vote.

Acquire a library using at least two distinct source datasets per feature; keep at most two, ordered by vote count then lexicographic feature ID. The library is fixed before target synthesis. This is a bounded feature construction procedure within a supplied quadratic meta-grammar, not autonomous invention of arbitrary operators. The affine-obstruction mechanism is mathematically related to residualization and feature selection; no claim to novelty.

Each event records source digest and evidence. A hash chain is persisted to a temporary JSON file, reloaded and verified by recomputing acquisition on the original sources. The full memory is preserved in the benchmark artifact; no external anchor or production append-only storage is claimed. No target/evaluation values enter acquisition. Exact arithmetic avoids numerical tolerance choices.

## Five matched input arms

- Direct exact full quadratic Gaussian elimination.
- Incremental exact full quadratic echelon solver.
- Static sparse grammar (first two products), with full quadratic fallback.
- Successful-expression library: fit full quadratic source models, vote on their nonzero product coefficients, same two-vote/two-feature selection policy and fallback.
- Obstruction library: use source residual repairs, same voting policy and fallback.

All receive the same target training data. Only the two learning arms receive the same six source datasets. The static sparse control uses the same feature cardinality, without sources. Sparse solutions have uniqueness only within their selected basis; they are not certificates of uniqueness in the full grammar. This distinction is explicitly tested. Verification uses a separate exact expression evaluator and disjoint public evaluation points. There is no APEDP-X promotion. Full direct and incremental solvers are checked for agreement on shuffled and inconsistent cases. The benchmark does not include a reused-design-factorization baseline, highly optimized integer algebra, or general symbolic search.

## Experimental design and decision

Six hand-designed source datasets, eleven distinct public target tasks, five rotated rounds, five arms, 275 task records. Eight in-grammar tasks include previously unseen coefficients, unrelated features, affine and mixed terms. A cubic alias intentionally agrees with quadratic training data but fails at evaluation; two negative controls exercise rank deficiency and out-of-grammar evidence. The source and target designs are small and deliberately full-rank except for the rank-deficiency control. All repeated rounds reuse the same tasks and are not independent samples.

Measure acquisition including JSON write/read and replay, task search, exact evaluation, total process CPU/wall time and fallback count; retain all raw records and source/evidence digests. Source data generation, external review, interpreter startup, RSS and energy are excluded. The common logical work cap is not a matched physical CPU budget. Compare total acquisition-inclusive CPU and matched evaluation coverage first; never select an arm solely on a cheaper search path. A failure to beat the successful-expression library is negative evidence for a specifically obstruction-driven advantage. No speed claim from five public rounds; a future independent frozen test must set a precommitted improvement threshold and confidence intervals.

Phase 2.5B now has a development persistence/replay path across tasks; 2.5C has bounded product-feature synthesis; 2.5D has typed exact evaluation but no Lean certificate; 2.5E measures cross-task acquisition-inclusive costs. Independent verification, unrestricted representation invention, frozen generalisation, resource isolation and recursive strategy synthesis remain outstanding.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_obstruction_transfer.py' -v
python -m scientia_x.axiom_obstruction_transfer_benchmark
```

## Measured result — first implementation run, 2026-12-12

Code/workflow commit: `efb15d27f92728e319c5b786535b895aaf0f9e99`.
AXIOM-X CI #56: https://github.com/psalmprax/non-neural-program-search/actions/runs/48925288236 .
The five new regression tests passed (including 12 seeded shuffled-data trials with full and partial designs); the summary below is from the actual workflow job log.

| Arm | Matches | Mismatches | Abstentions | Fallbacks | Median acquisition wall ns | Median total CPU ns |
|---|---:|---:|---:|---:|---:|---:|
| Direct | 40 | 5 | 10 | 0 | 274 | 19011617 |
| Incremental | 40 | 5 | 10 | 0 | 317 | 15663931 |
| Static sparse | 40 | 5 | 10 | 40 | 269 | 18751095 |
| Successful library | 40 | 5 | 10 | 25 | 16712580 | 30177155 |
| Obstruction library | 40 | 5 | 10 | 25 | 8234947 | 21730427 |

No training mismatches were reported. Counts repeat eleven public tasks five times, not 55 independent tasks per arm. Both acquired libraries selected zero-based coordinate products (0,2) and (1,3), and each used fallback on five of eleven tasks per round. The obstruction approach had approximately 50.7% lower median acquisition wall time and 28.0% lower total CPU than the successful-expression acquisition control, but approximately 38.7% higher total CPU than the incremental full solver and 14.3% higher than direct elimination. These are descriptive point estimates for this run, not statistical significance or proof of general improvement. The learned language is identical for both learned arms; this does not demonstrate a uniquely obstruction-derived mathematical representation. The fastest method in this experiment is the incremental exact solver.

Follow-up hardening: source IDs are now invariant to row permutation for duplicate detection, while ordered-input digests still bind replay. A distinct digest does not establish independent scientific provenance; affine translations of a common synthetic family can still count as different datasets. Do not equate this vote threshold with independent replication.

**Decision:** keep Stage 3–7 blocked. The next comparison must test larger independently frozen task streams and a reused-design-factorization/preconditioned exact baseline. Measure cumulative acquisition-inclusive CPU across stream prefixes, with equal predictive coverage, and precommit a threshold before observing new evaluation results. Distinguish a faster way to acquire known features from an actual discovery of an otherwise unavailable representation. Reject the proposed mechanism if it fails these gates; do not hide the present negative comparison with the incremental solver.
