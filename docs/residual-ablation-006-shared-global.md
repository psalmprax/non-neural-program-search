# RESIDUAL-ABLATION-006 — amortized global batch planning

Development extension of the exact complete-layer planner, not a production default or an unrestricted global computation guarantee.

## Limitation addressed

The 005 planner paid for lower-layer construction, profiling and index construction for every target. Its globally optimal modeled final-layer execution was not end-to-end economical on the six original single-target development cases. The new shared-batch mode accepts up to 16 distinct exact target columns on the same 1–64 observation rows, the same one- or two-variable grammar and 3–11 AST-node ceiling. It builds lower canonical layers once, routes each scan candidate to all compatible target columns, and shares final-layer indexes across the whole batch. No target AST enters search. Exact normal-form deduplication retains mathematically distinct hypotheses even if observations coincide.

For query set q (one partition, operation and left factor), let n be the number of partners, k_q the number of feasible target queries, and h_qt their exact bucket cardinalities. A shared forward scan costs n charged combinations regardless of target count. With an available index, probing every feasible target costs k_q + sum_t h_qt; choose min(n, k_q + sum_t h_qt). For group g (partition and nonempty support), the shared index costs n_g insertions once, so the exact allocation uses savings between total shared scan cost and n_g plus the sum of those per-query minima. All groups jointly compete under one retained-entry capacity. The same 0/1 dynamic programming proof as 005 applies. A group can be excluded without histogram profiling if it exceeds capacity or n_g + sum_q min(n_g,k_q) is already no better than scanning; this is a provable lower bound even if all buckets are empty. Certificates mark those lower-bound-only group rows, and they cannot be selected. Impossible multiplication targets are omitted; a query set with none costs one skip. Empty support uses shared scanning. Indexed results are checked against the exact target before accepting.

The optimum is for the finite complete-layer action model with no eviction, fixed lower-layer construction and target-independent exact grammar. Profiling and DP attempts are counted before execution and reported separately. They are fixed for a chosen profiling method, not globally minimized over all possible algorithms. The retained-entry cap is not a physical memory bound. Attempt charges do not model every primitive operation (e.g. hash and rational arithmetic costs). No incomplete run receives COMPLETE, even if an allocation certificate exists.

## Local verification and measurements

Three regression tests passed locally: 120 synthetic allocation problems with an independent exhaustive direct-product oracle and executed cost checks; 80 sparse batch comparisons (20 seeded tasks x four capacities) against separate complete forward search; 60 restricted-budget cases; dense parity and insufficient post-planning budget controls. Git blobs match the locally tested planner 10c106bda40ae333af3e7e4504c057dfbf12922b and test eef09738ca122e1af6bc6790ebe4dc81eae2c9d4. The three previous engine dependencies were also verified against their Git blobs. Local execution uses those exact modules, not the full installed repository.

One full isolated benchmark repetition completed all 24 worker runs, with independently evaluated identical complete hypothesis sets and audited allocation costs. The four arms are separate fixed inverse, separate global 005, shared scan without planning, and shared global 006. Same worker-wide ceilings: 2,000,000 charged attempts, 15-second soft/16-second hard CPU, 30-second wall, 512 MiB address space; the separate arms additionally retain the existing 200,000 per-target limit. No run reached those limits in this repetition. CPU below measures search including planning, excluding audit, interpreter startup and result serialization. RSS is whole-process peak, not incremental memory. One local repetition is not a reliable general physical speedup estimate.

| Workload (AST ceiling / targets) | Separate fixed | Separate global | Shared scan | Shared global | Shared planning |
|---|---:|---:|---:|---:|---:|
| 7 / 4 | 3436 | 5599 | 3845 | 2286 | 1091 |
| 9 / 7 | 36998 | 48401 | 19665 | 8335 | 2200 |
| 11 / 10 | 279546 | 372639 | 134861 | 46626 | 13304 |
| 11 / 1 | 29664 | 40821 | 134861 | 35875 | 5962 |
| 11 / 2 | 59327 | 81641 | 134861 | 37070 | 6784 |
| sparse 7 / 4 | 3666 | 5586 | 3845 | 2868 | 1202 |

For the 11-node ten-target workload, shared global includes 19,665 lower-layer, 13,304 planning and 13,657 execution attempts. It reduces aggregate attempts 83.3% versus separate fixed inverse and 65.4% versus shared scan. Single-repetition local search CPU was 247.33 ms versus 1157.52 ms fixed and 746.91 ms shared scan. Peak RSS was 109836 KiB versus 104608 and 106648 KiB respectively, so this is not a memory reduction. Single-target global remains worse than fixed inverse (35,875 vs 29,664 attempts). Shared global is useful for related batch workloads, not a universal replacement. The 005 single-target planner is preserved.

The complete three-repetition local invocation exceeded the local execution window. CI is configured for 72 isolated worker records, non-vacuous completion for each arm/workload, independent certificate audit, exact grid-signature parity, and resource/censored outcome reporting. No three-repeat local timing claim is made.

## Remaining gates

- End-to-end optimality for a single target remains unresolved; avoid forcing profiling where cheaper fixed methods suffice.
- First-fit ordering, alternative lower-layer generation, dynamic index eviction, parallel scheduling and physical CPU/byte-cost objectives are outside the certified action model.
- A guaranteed globally optimal policy across planning algorithms cannot be inferred from this finite allocation proof. Reusable cost profiles across nonidentical grids and independently frozen target families still need validation.
- Sparse uncertainty is retained, but calibrated likelihoods, correlated noise and scientific abstention remain outstanding.
- Persistent verified operation knowledge, autonomous representation invention, independent cross-domain transfer, APEDP-X boundary and OMLE-X 015 remain gated.

Reproduce on Linux: PYTHONPATH=src python scripts/bench_global_batch_plan.py --repeats 1; python -m pytest src/test_global_batch_plan.py -q. Default benchmark runs three repetitions. Stage and production defaults unchanged.
