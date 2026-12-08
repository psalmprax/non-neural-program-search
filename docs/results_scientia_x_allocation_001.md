# SCIENTIA-X-ALLOC-001: refreshed confirmatory simulation results

**Protocol:** `SCIENTIA-X-ALLOC-001`  
**Core Actions run:** 48003421520  
**Commit:** `8fdd9591c4406388967e5fa11c9f1d0189154f6c`  
**Date:** 8 December 2026  
**Artifact:** `scientia-x-allocation-benchmark-001`

This report supersedes the earlier allocation-simulation summary. The only policy implementation change between the two runs was to make Thompson random draws deterministic per decision index so a restart can reproduce the next choice from the seed, context, posterior evidence and allocation history. The preregistered seed and simulation parameters remained unchanged.

## Acceptance

**Software/resource acceptance passed.**

All 1,800 policy runs passed the registered acceptance criteria:

- 600 adaptive, 600 fixed-equal, and 600 oracle runs across three environments and 200 replicates per environment.
- Every policy allocated exactly 12,000 static-work units per run.
- Every adaptive run allocated at least three 100-unit exploration tranches to every proposer.
- The benchmark completed deterministically and the CI artifact was uploaded.

This confirms policy execution and resource accounting. It is not a scientific-discovery acceptance test.

## Outcomes by environment

| Synthetic environment | Policy | Mean validated discoveries | 95% bootstrap CI |
|---|---|---:|---:|
| Near-equal | Adaptive Thompson | 24.275 | 23.615–24.925 |
| Near-equal | Fixed equal | 23.820 | 23.215–24.420 |
| Near-equal | Oracle | 26.070 | 25.425–26.715 |
| Random-dominant | Adaptive Thompson | 33.870 | 33.025–34.760 |
| Random-dominant | Fixed equal | 26.210 | 25.560–26.825 |
| Random-dominant | Oracle | 40.970 | 40.205–41.675 |
| Symbolic-dominant | Adaptive Thompson | 34.675 | 33.835–35.505 |
| Symbolic-dominant | Fixed equal | 26.490 | 25.885–27.110 |
| Symbolic-dominant | Oracle | 41.285 | 40.520–42.005 |

## Paired policy differences

The paired differences use the same seeded per-proposer outcome streams across policies within each replicate.

| Environment | Adaptive minus fixed | 95% paired bootstrap CI | Oracle minus adaptive |
|---|---:|---:|---:|
| Near-equal | +0.455 | +0.060 to +0.895 | +1.795 |
| Random-dominant | +7.660 | +6.975 to +8.410 | +7.100 |
| Symbolic-dominant | +8.185 | +7.455 to +8.910 | +6.610 |

## Compute allocation

Mean allocated work units per 12,000-unit run:

| Environment | Symbolic proposer | Random proposer | Evolutionary proposer |
|---|---:|---:|---:|
| Near-equal | 4,721 | 3,787 | 3,492 |
| Random-dominant | 1,611 | 7,936 | 2,453 |
| Symbolic-dominant | 8,122 | 2,268.5 | 1,609.5 |

The policy moved most of the available budget toward the proposer with the highest pre-specified synthetic success probability in the two clearly separated environments. In the near-equal environment, allocation remained more distributed and the gain was small.

## Interpretation and limitations

The experiment supports the following narrow conclusion: the sequential Beta-Thompson implementation can learn which arm has higher Bernoulli reward probability in these seeded, stationary simulations and redirect a fixed work budget accordingly.

It does **not** show that any real proposer has the simulator's success probability, that the policy will outperform fixed allocation on scientific data, or that more discoveries will be scientifically meaningful. The oracle is an unattainable diagnostic because it is given the true synthetic rates.

Each 100-unit block produces exactly one binary simulator outcome. The static AST-work proxy excludes proposal generation, mutation/crossover, population management, deduplication, sorting, CPU time, and energy. This benchmark therefore isolates allocation-policy behaviour and does not measure total wall-clock efficiency.

The next validation must use real proposer batches on prospectively matched scientific tasks, with one preselected candidate per allocation tranche, frozen external validation protocols, explicit task-context stratification, independent evaluator receipts, and paired comparisons against fixed equal allocation. The policy should be retained only if that study demonstrates repeatable benefits without damaging candidate diversity or replication quality.
