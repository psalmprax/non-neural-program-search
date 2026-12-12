# RESIDUAL-ABLATION-009 — analytical cost bounds and bounded portfolio certification

## Scope and limitation addressed

007 paid to empirically calibrate competing strategies; 008 eliminated repeated calibration on identical workloads, but not initial calibration. 009 derives structural bounds without running target-specific searches and uses deterministic, capped challenger trials to certify the cheapest complete action among the five existing portfolio strategies at a declared common cap. It never uses costs measured on the evaluation workloads as input to its selector. The initial strategy order is a heuristic (fixed inverse first for a singleton, shared global first otherwise); the final minimum certificate is not heuristic. A minimum is claimed only when every challenger is measured, structurally dominated, unavailable or ruled out by a cap-stable failure. It is not a globally minimal cost of acquiring that certificate.

## Exact geometry and bounds

For n=1 and n=2 variables, the exact distinct minimal canonical polynomial counts at AST sizes 1,3,5,7,9 are respectively (4,9,23,67,216) and (5,20,87,443,2474). The regression suite regenerates these counts using a separate coefficient-dictionary implementation, all ordered partitions and all three operations. Minimal subtrees suffice: replacing a subtree by a smaller equivalent one would otherwise contradict minimality. The production grammar retains one representative per exact polynomial identity. These counts are independent of observations and targets, not fitted runtime predictions.

For final partition sizes (a_j,b_j), let A=sum a_j, B=sum b_j, Q=sum 4*a_j*b_j and L be the exact charged construction cost of all preceding layers (leaf count plus each preceding layer's Q). Four operation/direction loops are used in each engine partition. Shared forward complete search therefore costs exactly L+Q for any allowed target batch. Each other bound concerns the cost IF the action completes at its cap. Separate strategies multiply their per-target bound by target count T; the actual per-target hard cap remains 200000.

- Fixed inverse and adaptive inverse: lower L+B+4A from mandatory full-vector index construction and all query launches. Upper adds Q plus sum a_j*b_j (at most one partial-support index per left factor; adaptive cannot build more).
- Separate global: lower L+B+15A, from query construction (4A), mandatory full-support histogram (B), at least 3A additive query scores, final decisions (4A), and at least 4A execution actions. Upper L+12A+H+Q, with H=sum (1+a_j)*(b_j+4097): at most 1+a_j support groups, histogram cost b_j per group, at most 4097 DP states per group under the fixed 4096 retained-entry capacity. The 12A term bounds query creation/scoring/final decisions. Execution cannot cost more than the scan baseline.
- Shared global: lower L+4A*(T+3), counting query creation, each target inspection, final decisions and execution. Profiling can be skipped entirely. Upper L+4A*(2+2T)+H+Q, including all target query scoring and maximum histogram/DP work. All partition partner lists are nonempty in the declared grammar.

These are static operation-count bounds for the pinned implementation, not time or byte-memory bounds. The table must be revalidated if the grammar, index capacity or cost accounting changes.

## Selection and certificate

Given common action cap and total calibration budget, exclude an action whose structural lower bound exceeds its cap or is no smaller than a completed incumbent. Cap-stable strategies (fixed inverse, separate global, shared scan, shared global) have a fixed complete-run attempt count independent of cap if completion is feasible. A failed trial at incumbent cost minus one proves that strategy cannot strictly improve the incumbent under its declared cap. A failure at the declared cap makes that action unavailable; a cap-stable failure at its structural upper bound also rules out completion at any higher permitted cap. Adaptive is never extrapolated across caps: it is executed only at the declared cap, unless the structural lower bound alone excludes it. The exact shared forward cost provides a virtual incumbent before any complete result exists; if affordable, reserve its full cost plus dispatch and cap other trials below it. A virtual incumbent is not promoted to a complete result.

All launches charge one dispatch plus actual attempts, including failed probes. The winner's complete result is retained; no redundant final solve is required. Any complete result is checked against observations and complete normal-form set digests must match across completed arms. The selector returns CERTIFIED_PORTFOLIO_MINIMUM only if all requested actions are decided and a complete incumbent exists. Otherwise BEST_OBSERVED, LIMIT, or NO_COMPLETE_ACTION. An explicit unresolved lower bound remains when insufficient calibration budget prevents certification. Completeness refers to the returned search result, not a proof of unique scientific explanation. An independent benchmark auditor replays each exclusion reason and reservation/cost accounting conditional on trusted run records and structural bounds.

## Local validation

Five tests passed locally. The independent enumeration verified both grammar tables, and ten complete shared scans matched exact costs. Sixteen seeded workloads at sizes 3–9 tested all five structural bounds and certified minimum against full portfolio execution; 48 restricted budgets checked no false certification and no promoted partial sets. Five explicit action caps, exact cap-sensitive treatment, and a 16-target reserve/fallback control also passed. All eight final benchmark certificates passed independent exclusion replay and matched retrospective complete-action minima. Exact local source blobs: analytical_cost.py d0e321a69721a3e408feeb0e5b58b53e9225cb52; test_analytical_cost.py fa451624bf0f2ce3e0a4cc85bb7a09498e5cdf00; bench_analytical_cost.py f7aafad6332af38e5930a0a42c78b9e19a52807c.

Eight public development workloads, including changed geometries, rational sparse observations, 16 targets and out-of-grammar negative controls. Common action cap 200000; total calibration cap 2000000 per workload. Full calibration launches all five arms and retains the best completed result, rather than rerunning it. Bounded calibration is executed first; the oracle is measured subsequently.

| Workload | Full calibration | Bounded calibration | Certified best execution cost |
|---|---:|---:|---:|
| single7 | 7584 | 1430 | 714 |
| pair9 | 57287 | 6460 | 6459 |
| single11 | 272030 | 115763 | 29663 |
| batch11 | 777867 | 43002 | 43001 |
| batch7-many | 50045 | 7553 | 3845 |
| univariate9 | 15493 | 1862 | 1861 |
| rational7 | 11901 | 5301 | 1725 |
| outside7 | 8164 | 1660 | 819 |
| total | 1200371 | 183031 | 88170 |

All counts include dispatches for calibration, not for individual best execution cost. 37 of the 40 full-calibration actions completed; three were unavailable within their action cap. Bounded mode launched 16 (13 complete and three censored), avoided 24 launches, and reduced charged calibration attempts by 84.75%. Every completed arm agreed on its workload's complete compatible set. The 16-target case retained five single compatible expressions and eleven empty sets; rational sparse control retained one and seven hypotheses; outside7 returned an empty complete set. The eleven-node singleton still needs expensive challenger trials (115763 attempts vs 29663 cheapest direct execution). Three workloads certified after one launch; no claim that the certification cost itself is globally minimal. One in-process CPU observation is recorded, not a matched physical-resource comparison. Hashing, analytical arithmetic, signature checking and database work are not included in the static attempt model.

## Remaining research gates

The structural bound transfer applies across all target values and observation grids within the existing exact grammar. It does not imply empirical cost generalization beyond that grammar, independent frozen validation or a learned model. No persistent profile-store integration or resumable search-state mechanism is added in this phase; combine exact observations with these bounds next, and avoid recalibration/censored restarts without weakening the certificate. Improve the cost of proving a minimum, including target-dependent bounds, online uncertainty and cost of obtaining information; extend to cap-sensitive action sets with different caps, dynamic memory/parallel scheduling and first-fit objectives; independently validate physical CPU/byte memory. Persistent verified mathematical operations, correlated scientific noise, representation invention, APEDP-X boundary and OMLE-X 015 remain gated. Stage and production defaults unchanged.

Reproduce: PYTHONPATH=src python scripts/bench_analytical_cost.py; python -m pytest src/test_analytical_cost.py -q. Local run used extracted exact engine modules from the existing PR, not the full installed repository. CI reproduces and checks the deterministic counts and publishes analytical-cost.json.
