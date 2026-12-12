# RESIDUAL-ABLATION-005 — exact global complete-layer planning

## Scope and guarantee

Replaces the online multiplication heuristic with an optional, exact optimizer for all final-layer expression partitions and operators jointly, under a single retained-index entry capacity. Lower canonical polynomial layers are fixed and generated as before. Complete exact search only; first-fit, noisy/tolerance search, dynamic index eviction, alternative grammars, operator ordering and arbitrary execution architectures are outside the certified action space. This is not a globally optimal planner for every computation or an end-to-end CPU optimum.

For a partition and nonempty observation support, let n be the number of partner representatives and h_q the exact compatible bucket count for query q. A scan costs n charged combinations. If an index is built, it costs n insertions plus sum_q min(n,1+h_q), since each query may scan or probe and verify its candidates. Full support indexes are shared across addition, both subtraction directions and compatible multiplication queries. Impossible zero products cost one skip; empty-support compatible products scan. The optimizer profiles all groups, computes their exact costs, then solves a 0/1 capacity-constrained maximum-savings problem by dynamic programming. With entry cost n_g, saving d_g and global entry capacity C, the exact recurrence is V(i,c)=max(V(i-1,c), d_i+V(i-1,c-n_i)) when n_i<=c. Nonpositive savings need not be selected. Ties minimize retained entries then select the lexicographically smallest group-index tuple. All groups jointly compete for the same retained-entry capacity. By induction on groups, the recurrence gives the global optimum over the declared binary allocation choices; independently choosing each query's smaller valid cost is optimal given the allocation.

Planning charges query construction, temporary profile insertions, query scoring, dynamic-programming transitions and final query decisions. Planning overhead is paid before execution and separately reported. It is fixed across possible allocations for a given profile and capacity; it is not optimized across alternative profiling algorithms. The model counts static actions, not CPU cycles, byte memory, hashing or rational arithmetic complexity. Capacity bounds retained execution index entries, not total process memory or transient profiles. The certificate records group costs, selected group indices, capacity, retained entries, baseline and optimal modeled execution cost. A separate benchmark auditor recomputes minimum cost from the reported table using an independent recurrence; this verifies optimality conditional on the table, not external provenance. Executed candidate counts must equal the certified execution cost. If profiling or execution cannot fit the remaining attempt budget, return LIMIT, not COMPLETE. A certified plan is not a certificate of a completed search or a scientific verdict.

## Local validation

Three regression tests passed locally using the exact committed source blobs: planner 688d7a59a094cd406dc6347e9c555531ef8b57e6, integrated search cb48de60b67ce1cc6e9b42ef9eac29c0d541cec5 and tests 1428deef27acccd7329007760034d42975f3d282. Tested 500 independently exhaustively enumerated allocation problems; 120 complete-set integration comparisons (30 sparse two-variable tasks x four capacities) with independent exhaustive allocation checks; 90 restricted-budget searches; explicit case where a certified plan cannot be executed within the remaining budget. All passed.

Complete-search local comparison (24 runs, six public development cases, four arms, 200000 attempts, global retained capacity 4096 entries). These are direct local calls, not isolated physical-resource trials. Every arm returned the same complete compatible set by exact normal form.

| Case | Forward total | Full inverse total | Adaptive total | Global total | Global planning | Global final execution | Compatible |
|---|---:|---:|---:|---:|---:|---:|---:|
| degree4 | 3845 | 951 | 988 | 1587 | 642 | 440 | 1 |
| degree5 | 19665 | 5627 | 5798 | 7599 | 1978 | 1776 | 1 |
| degree6 | 134861 | 29663 | 30807 | 40820 | 10908 | 10247 | 1 |
| sparse | 3845 | 1347 | 1370 | 2009 | 722 | 782 | 51 |
| zero | 3845 | 2298 | 2298 | 2682 | 397 | 1780 | 335 |
| outside | 3845 | 819 | 839 | 1322 | 504 | 313 | 0 |

For degree6 the final-layer baseline after impossible-product skips costs 102787 attempts; the certified execution costs 10247, uses 4064 entries and costs 10908 attempts to plan. Lower layers cost 19665 attempts. The global plan is cheaper at execution but its total including planning is worse than fixed full inverse on all six cases. Do not select it by default. This is an important negative result: global plan optimality is not equivalent to end-to-end computational superiority.

## Reproduction and limitations

Run PYTHONPATH=src python scripts/bench_global_residual_plan.py and python -m pytest src/test_global_residual_plan.py -q. CI publishes the six-case benchmark, checks exact compatible-set equality using independent grid evaluation, and audits each cost certificate. The newly committed benchmark/auditor and full installed-repository CI have not been independently executed locally; the direct comparison and three regression tests above have.

Next: reduce or amortize profile cost, account for planning and execution jointly across alternative strategies; certify a first-fit objective separately; broaden action space to dynamic eviction/reordering and lower-layer alternatives; replace static costs with validated physical resource models; test independent frozen targets. No general computational optimum is claimed. Correlated noise, persistent knowledge, autonomous representations, OMLE-X 015 and scientific-superiority gates remain outstanding. Stage and production defaults unchanged.
