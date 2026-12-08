# SCIENTIA-X-ALLOC-REAL-001: actual-proposer allocation results

**Protocol:** SCIENTIA-X-ALLOC-REAL-001  
**Core Actions run:** 48005826098  
**Commit:** 84fabe733ae275dc8731e3130c5700e652f69e85  
**Date:** 8 December 2026  
**Artifact:** scientia-x-real-allocation-benchmark-001

## Acceptance

**Software and resource acceptance passed.**

The run completed all 144 paired tasks for each policy across six synthetic equation families:

- 144 adaptive-thompson tasks and 144 fixed-equal tasks.
- Both policies reserved exactly 72,000 static-work units.
- Every proposer call stayed within its 500-unit work cap and 1,000-evaluation safety cap.
- Every adaptive family allocator met its two-chunk minimum exploration floor.
- All 288 proposer calls returned at least one valid candidate.
- No selected candidate was undefined on the forward-test set.
- Adaptive and fixed policies were evaluated on the same task IDs and holdout dataset digests.

This is an implementation/resource acceptance pass. It does not imply a performance win.

## Primary outcome

| Policy | Forward-test passes | Forward-test success rate | Mean normalized holdout MSE |
|---|---:|---:|---:|
| Adaptive Thompson | 11 / 144 | 7.64% | 0.76179 |
| Fixed equal allocation | 8 / 144 | 5.56% | 0.76322 |

The paired adaptive-minus-fixed success-rate difference was **+2.08 percentage points**. Its paired 95% bootstrap interval was **−2.78 to +6.94 percentage points**.

The paired task outcomes were:

- 7 tasks passed only under adaptive allocation.
- 4 tasks passed only under fixed allocation.
- 4 tasks passed under both policies.
- 129 tasks passed under neither policy.

The confidence interval includes zero. This experiment therefore does **not** establish that adaptive allocation improves actual proposer performance. The observed three-pass advantage is a promising but statistically uncertain signal.

## Results by equation family

| Equation family | Adaptive passes | Fixed-equal passes |
|---|---:|---:|
| Difference | 2 / 24 | 2 / 24 |
| Product | 4 / 24 | 4 / 24 |
| Product plus one | 1 / 24 | 0 / 24 |
| Square | 2 / 24 | 0 / 24 |
| Square plus y | 0 / 24 | 0 / 24 |
| Sum | 2 / 24 | 2 / 24 |

The per-family table is descriptive. These are small groups of 24 tasks each and should not be read as evidence that adaptive allocation is better for any particular equation family.

## Work accounting

Both policies reserved 72,000 static-work units. Actual measured static work was:

| Policy | Reserved work | Actual static work | Unused reserved work |
|---|---:|---:|---:|
| Adaptive Thompson | 72,000 | 69,830 | 2,170 |
| Fixed equal | 72,000 | 70,190 | 1,810 |

Adaptive allocation shifted reserved work away from exhaustive symbolic enumeration in some families and toward random/evolutionary search. The actual work values are based on the registered AST-node-by-training-row proxy; they are not wall-clock CPU time, energy, or total proposer overhead. The benchmark does not silently reallocate unused per-call work.

## Secondary outcomes

- Exact generating-expression emission: adaptive 3 / 144; fixed equal 2 / 144.
- Empty/inconclusive proposer batches: 0 in both policies.
- Undefined selected candidates on holdout: 0 in both policies.
- Mean normalized holdout MSE differed by only about 0.00143 in favour of adaptive; this small difference is descriptive and not independently established as an improvement.

## Interpretation

This is the first test in this sequence that used the actual proposer implementations and independent forward-test scoring rather than simulated Bernoulli rewards. It demonstrates that the allocator can steer real proposer calls, ingest task-family-scoped validation receipts, and respect matched reserved-work budgets.

It does **not** yet demonstrate a reliable improvement over fixed equal allocation. The paired interval crosses zero, forward-test success is low for both policies, and the 500-unit chunk cap is restrictive for size-ordered exhaustive enumeration. Each allocation tranche launches a fresh proposer call; no evolutionary population is checkpointed and resumed between tasks. Thus this experiment tests allocation across independent task replicates within each family, not uninterrupted evolution on one long-running problem.

## Next experiments

1. Increase the independent task sample and repeat with new frozen seeds before drawing a conclusion about adaptive allocation.
2. Add proposer checkpoint/resume so an evolutionary population can continue across multiple tranches on a single task; compare that against fresh-call allocation.
3. Test larger and more diverse grammars, with dimensional constraints and domain-specific operators, while maintaining identical task and data boundaries.
4. Measure CPU time and proposer-generation overhead in addition to the static AST-work proxy.
5. Diagnose the low exact-target emission and forward-pass rates. Improve the search representation/grammar only through preregistered ablations, not by using the held-out results to tune candidates.

The allocator should **not** be promoted as superior on the basis of this run. Fixed equal allocation remains the defensible default until a larger, independently generated study demonstrates repeatable gains.
