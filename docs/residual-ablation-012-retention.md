# RESIDUAL-ABLATION-012 — exact ordered index retention and persistent plan execution

## Limitation addressed

011 uses a single retained index and replaces it whenever the next indexed query needs a different partition/support. The globally planned engines in 005/006 use a different retention and charged-cost model and cannot be substituted into 011 without a new proof. 012 adds a globally optimal schedule for the actual ordered, one-retained-index complete continuation model. It chooses scan versus index jointly over all remaining queries in a fresh search, can retain an index through intervening scans, and checkpoints the compiled schedule alongside partial vectors, keys, hit ordinals and query/candidate cursors. This is not a global optimum over arbitrary index caches, reorderings, first-fit, mid-query switching, prefetch or execution architectures.

## Exact model and proof

Each query has a group (partition, nonempty support), partner count n and exact union hit count h. Scanning costs n candidates, probing an existing group costs 1+h, and building a new group then probing costs n+1+h. Each query also pays one setup. An impossible multiplication costs only setup using indexed mode; empty support and indexes exceeding capacity must scan. Scans preserve the currently retained index. A group is uniquely bound to its partner list and projection.

Let D_i(g) be the lowest scan-relative cost after query i with retained group g, initially D_0(empty)=0. Ordinary scanning adds the same baseline cost to all states. For an eligible indexed query of group g, delta=1+h-n. Only state g can improve: it can retain its previous cost, reuse its own index at D_(i-1)(g)+delta, or build from the globally best previous state at min_j D_(i-1)(j)+n+delta. If the best previous state is already g, reuse dominates rebuilding. Other states are unchanged. Impossible queries contribute only fixed setup and no state change. Induction proves optimality over every admissible ordered scan/index schedule. A bit mask provides deterministic lexicographic tie breaking. Because only one group can improve per query, the optimized recurrence uses at most three charged transition operations per query instead of visiting every retained state. This counts abstract operations; large bit masks, dictionary accesses and exact arithmetic do not have constant physical cost guarantees.

Profiling uses exact integer/rational inverse keys. Distinct projected keys refer to disjoint buckets, so a frequency histogram gives the exact union cardinality without enumerating every compatible partner. This replaces the first prototype's per-hit profiling. Every vector materialization, query/target inspection, histogram insertion, distinct key lookup and DP transition is charged separately from execution. If the planning cap expires, return PLANNING_LIMIT with no schedule or optimum. The histogram and DP state are transient; the planning phase itself is not resumable.

The plan binds the ordered workload, capacity, catalog AST sequence, relevant engine fingerprint, continuation implementation hash and planner source hash. The trusted local continuation database persists the plan on the first planned advance; subsequent advances need not receive it again. A different plan, workload, mode or source version is rejected. Completed execution must equal the certified execution cost before commit. Search hypotheses are exposed only after completion. The API reports execution attempts for the call, cumulative execution attempts, one-time planning attempts and total_attempts = cumulative execution plus planning. A caller must not sum total_attempts over resumes. Planning and per-call execution caps are distinct; a global lifetime or physical resource cap is not implemented. Changing continuation source invalidates older continuation checkpoints by design; catalog fingerprints do not include continuation, so unchanged catalog snapshots remain reusable. The checks are for trusted local plans and snapshots, not authentication or independent validation of a maliciously supplied optimality certificate.

## Local evidence and validation boundary

The exact final planner Git blob f89f44dcb6dab24145a17b3025ab0cc11392449c was executed locally. 500 small allocation problems matched independent exhaustive enumeration, including ties. 200 larger 64-query cases matched independent full-state DP with at most three charged transitions per query. A specific control retained an index across a scan and achieved exact cost 20. Both pre-optimization and optimized implementations passed the exhaustive comparisons.

Direct Git access from the local runner failed DNS resolution. The complete installed repository and the new persistent-execution integration tests were not run locally. A separate local independent model regenerated the two-variable canonical polynomial layers (5,20,87,443,2474), evaluated vectors, and independently enumerated all candidate products to calculate exact compatible-hit counts. It supplied an independent catalog/evaluator adapter to the exact committed planner; it did not execute the real continuation database. Predicted execution counts reconciled against the independent model in six public dense/sparse workloads. The following are modeled static costs, NOT measured integrated executions or CPU timings.

| Size | Grid | Fixed scan | Fixed index | Optimal execution | Optimized planning | Total planned |
|---:|---|---:|---:|---:|---:|---:|
|7|dense|3552|846|711|1377|2088|
|7|sparse|3552|1406|1144|1264|2408|
|9|dense|16475|3316|2692|3156|5848|
|9|sparse|16475|5863|4606|3177|7783|
|11|dense|118673|19246|15517|16662|32179|
|11|sparse|118673|38238|30099|17196|47295|
|total||277400|68915|54769|42832|97601|

The modeled optimal execution reduces fixed-index execution attempts by 20.53%. Optimized profiling/DP charges fell from 71139 to 42832 (39.79% reduction) without changing any optimal execution cost. Nevertheless, total planning plus execution (97601) exceeds fixed indexing (68915) by 41.63%; no end-to-end speedup claim. The planner is optional. No physical timing claim is made from the independent model.

## Reproduction and remaining gates

Run PYTHONPATH=src python scripts/bench_retention_plan.py and python -m pytest src/test_retention_plan.py -q. CI exercises the actual installed continuation engine on the six workloads, verifies complete compatible-set parity with shared forward search, reconciles certified and executed costs, resumes the planned checkpoint without supplying a new plan, and publishes retention-plan.json. Regressions cover zero capacity, dense/sparse results, plan mismatch, planning limit, incorrect execution-cost certificate and existing unplanned modes. These newly committed integration tests await CI. Prior 011 head e979b3a3236158acf748a29f4577061c0cd82441 passed reasoning #65 and Core #530.

Next gates: reduce/amortize profiling further by sharing materialized vectors and histograms with execution instead of recomputing; resumable planner and delta checkpoints; multiple-index eviction and arbitrary memory allocation under verified byte limits; common accounting with 009 structural bounds, 008 cost profiles, 007 portfolio scheduling; lifetime budget, first-fit/reordering, parallel scheduling and physical-resource comparisons. Independent frozen workloads, calibrated noise, persistent verified operation knowledge, autonomous representations, APEDP-X boundary and OMLE-X 015 remain gated. Stage and production defaults unchanged.


### Continuation/retention dependency separation — 14 December 2026

All five workflows at 6f377a14 succeeded. Advanced the sole feature ref to
756632e6 for the matched worker benchmark; its CI remains running. Prepared
this dependent ENG-01/04 candidate without advancing the running head.
Extract only source identities into _retention_identity.py: domain-separated
continuation identity binds its source and helper; plan identity binds both
consumers and helper. Keep retention_plan.planner_id as the same public alias.
Remove continuation's reverse import; the existing planner -> continuation
key and checkpoint functions remain. No search/DP, resource, SQLite or
fit semantics changes. Old source-bound checkpoints and plans deliberately
reject; regenerate/restart instead of relabelling or rewriting old hashes.
This includes older scan checkpoints, as on previous source revisions.
Five actual local unittest controls passed (0.016s, Python 3.13.5): stable
identities, planner-only edit, continuation edit, helper edit, missing source.
Exact helper and local-test blob hashes: 1ba61638afc490658571a590ae979437c87cf928
and ab78d7b9f4d57d1058ec9b57996ae27825f7c2b5. Added real catalog/SQLite
integration tests for legacy-style identity rejection and resumed cost parity;
full repo CI not run locally. Source hashes are drift detectors for trusted
local storage, not authenticated tamper resistance. Expect three static cycles
to become two; actual installed artifact audit must confirm. Benchmark and
GOV-09/ENG-08 remain open, no new branch or PR, no acceptance checkbox closed.
