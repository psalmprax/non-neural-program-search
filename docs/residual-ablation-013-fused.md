# RESIDUAL-ABLATION-013 — fused projection-group search

## Limitation addressed

012 provides an exact optimum over the original ordered one-retained-index execution model, but repeated vector materialization, histogram construction and retained-index building leave its total cost higher than fixed indexing. 013 introduces a distinct optional complete-search action space: reorder final-layer queries by partition and observation support, construct an actual lookup index once per useful group, and use that index immediately to enumerate compatible candidates. There is no separate target-hit profiling pass or retention DP. This is not a faster implementation of the same ordered schedule; it changes the execution order and action model. No first-fit, arbitrary scheduling or end-to-end global optimum is asserted.

Each prepared lower-layer polynomial is evaluated once per workload. For every final partition (A,B), generate each of the four operation/direction queries for every left factor. Additive queries share full support; multiplication uses nonzero factor coordinates. A zero factor paired with a nonzero target coordinate rules out that target; when all targets are impossible, skip the query. Otherwise preserve all distinct feasible inverse keys. Group queries with identical support in the partition. Empty support must scan, and capacity below partner count prevents an index. For a group of q queries and n partners, even a zero-hit index costs n+q (construction plus probes) while complete scanning costs nq. If n+q >= nq, an index cannot improve this group's cost even with selective probing; skip its construction. This is a safe dominance bound, not a proof that building is always beneficial when the inequality reverses. Otherwise build the projected lookup once, serve the group, and release it before the next group. Distinct inverse keys correspond to disjoint buckets, so their union preserves every matching partner without duplicate partner visits. All indexed hits are checked against actual observed values before accepting. All scanned combinations are evaluated exactly.

Completeness follows because every declared partition, operation and left factor is visited; scan enumerates all partners, and exact inverse keys enumerate all compatible partners. The query ordering can alter which AST represents an equivalent polynomial, but the complete normal-form set is invariant. Distinct polynomials with equal observed columns are retained. The API exposes no partial fit set on LIMIT. The memory capacity is a bound on one retained index's entry count, not total process bytes, grouping arrays, hit arrays or lower-layer memory.

The charged work uses the continuation model's vector, setup, index insertion, batch probe and candidate units, plus one explicit group decision per group. Query setup includes inverse-key construction, as with 011; one batch probe may look up several keys. Sorting, exact arithmetic, hash cost, allocations, catalog opening and physical storage are not individually charged. The fused API currently operates in memory on a validated lower-layer CatalogSession, and does not checkpoint its target-specific group traversal. Thus physical CPU comparisons with SQLite-backed continuation include different persistence overhead and cannot establish a matched durability speedup.

## Local evidence and prior CI verification

Prior head 4a3f4053a32be57d57b9a73ecec010090860a356 passed Core #539 and reasoning #74, including all three reasoning jobs. The actual validate log (job 150725645111) reproduces the six previous planned execution and compilation counts in 012 exactly.

Direct Git access failed DNS resolution in the local runner. The exact newly committed fused_residual.py blob 63c8fba7d6469fe521c3bac8f6c1574e6c9fcf2a was executed locally using the independent 012 grammar/evaluator adapter, not the installed repository. The adapter independently enumerates all ordered final candidates and checks complete normal-form sets. Forty seeded sparse/rational workloads with varied capacities passed, including 80 budget-limited controls. Six further dense/sparse workloads at 7,9,11 nodes passed exact-set checks and 12 restricted-budget controls. No incorrect compatible sets were detected. The actual repository tests cover zero/small/full capacity, dense/rational/sparse observations, cap exhaustion and invalid configuration. They have been committed but not run locally; CI integration remains necessary.

## Development comparison

Same grammar, three target functions and six grids as 012. Prepared lower-layer catalog creation is shared and omitted for every arm. The fixed-index column is the prior independent model; planned total is planning + execution and reproduced by prior CI. Fused counts are actual execution of the new module using the independent adapter, not full installed-repository measurements. No CPU improvement is claimed.

| AST ceiling | Grid | Fixed index | Ordered optimum execution | Ordered planning + execution | Fused total |
|---:|---|---:|---:|---:|---:|
|7|dense|846|711|2088|663|
|7|sparse|1406|1144|2408|1072|
|9|dense|3316|2692|5848|2442|
|9|sparse|5863|4606|7783|4261|
|11|dense|19246|15517|32179|13518|
|11|sparse|38238|30099|47295|26461|
|total||68915|54769|97601|48417|

Aggregate fused static work is 29.74% below fixed indexing and 50.39% below ordered planning plus execution. It even costs 11.60% less than the earlier ordered optimal execution alone because reordering expands the action space; this does not contradict the ordered optimum. Full eleven-node dense/sparse results retain [1,1,1] and [1479,299] hypotheses respectively. Peak index entries on either eleven-node workload are 2474. These are bounded public development tasks, not independent holdouts.

For the six fused runs, the charged counters (vectors, setup, groups, insertions, probes, candidates) are:
- 7 dense: (112,100,7,147,85,212)
- 7 sparse: (112,100,11,207,96,546)
- 9 dense: (555,100,7,704,85,991)
- 9 sparse: (555,100,11,965,96,2534)
- 11 dense: (3029,448,11,4151,374,5505)
- 11 sparse: (3029,448,19,5741,436,16788)

The lower-bound index rule may still choose a high-collision group whose actual indexed cost exceeds scanning. There is no universal dominance guarantee. Further improvements must explicitly account for the cost of obtaining selectivity information rather than claim zero overhead.

## Reproduction and remaining gates

Run PYTHONPATH=src python scripts/bench_fused_residual.py and python -m pytest src/test_fused_residual.py -q. CI compares the actual complete result sets with shared forward search and the scan/index/planned persistent modes, verifies charged counters and reproduces the six local model totals. It records process CPU but the persistence boundaries differ, so timings are diagnostics only. Stage and production defaults unchanged.

Next: persist the grouped worklist, partial group index, probe hits and candidate cursor; support exact resume with identical accounting, and compare equal persistence semantics. Develop certified selectivity bounds or a shared execution/measurement policy for high-collision groups; lifetime budget, multiple-index/byte constraints, and independent physical-cost validation remain unresolved. Integrate analytical bounds, cost profiles and meta strategy selection under the unified counter model. Correlated scientific noise, persistent verified operation knowledge, autonomous representations, APEDP-X boundary and OMLE-X 015 remain gated. No scientific superiority or unrestricted global optimality claim.
