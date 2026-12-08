# SCIENTIA-X-PROP-BENCH-001: first confirmatory run

**Protocol:** \`SCIENTIA-X-PROP-BENCH-001\`  
**Run:** Core CI run 47996496522  
**Commit:** \`76c9cb01035be7962cf901d023679914c8cfa028\`  
**Date:** 8 December 2026  
**Result artifact:** \`scientia-x-proposer-benchmark-001\`

## Resource-accounting acceptance

All 18 paired tasks passed the resource acceptance rules:

- Every proposer stayed within the 1,000-candidate safety ceiling.
- Every proposer stayed within the 4,000 static interpreter-work-unit cap.
- All three proposers reached the work limit on every task, leaving less than 50 units unused.
- The task construction, training-only proposal boundary, forward-test evaluation, and benchmark report completed successfully.

One unit charges one AST node visit for one training row. This is not a measured runtime budget: it excludes proposal generation, mutation/crossover, duplicate detection, population management, sorting, and other search-control overhead.

## Aggregate results

| Proposer | Forward-test success | Exact target emitted | Mean holdout normalized MSE | Mean static work units |
|---|---:|---:|---:|---:|
| Size-ordered symbolic enumeration | 66.7% (12/18) | 66.7% (12/18) | 0.116 | 4,000 |
| Seeded random program sampling | 55.6% (10/18) | 27.8% (5/18) | 4.565 | 3,988 |
| Evolutionary program search | 44.4% (8/18) | 16.7% (3/18) | 0.374 | 3,977 |

The top candidate was selected by training error only. Holdout observations were used only to score its forward performance. No proposer had a non-zero false-fit rate under the protocol-defined definition in this run.

## Interpretation

On this small synthetic benchmark and the current arithmetic grammar, exhaustive enumeration produced the highest top-ranked forward-test success and emitted the exact generating expression most often. Random and evolutionary search still produced alternative expressions that often generalised successfully, including algebraically equivalent expressions with different syntax.

This result does **not** establish that exhaustive enumeration is generally superior. The experiment has only six equation families and three replicates per family; the resource measure is static AST interpreter work rather than total CPU use. No real scientific dataset, noisy measurement process, units, dimensional constraints, causal mechanism, or independent external benchmark was tested.

The next study should broaden the grammar and task distribution, include expression equivalence coverage, add typed/unit-aware representations, include proposer-side search overhead in a separately measured compute comparison, and report paired uncertainty intervals. Each proposer remains a candidate generator, not a scientific referee.
