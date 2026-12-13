# RESIDUAL-ABLATION-001 — matched factorial search comparison

Development experiment on stage 9f46972920f91889b415508f6c768efe733e9f4e. Not a blind, preregistered or cross-domain trial. No production defaults or discovery verdicts change.

## Question and protocol

Separate intermediate output-column deduplication from inverse add/subtract lookup and enumeration order. Six arms share the same leaves (x,y,-1,0,1), operations (+,-,*), maximum five AST nodes, exact integer arithmetic, cached output vectors, early stopping at a matching output and a per-task static AST-nodes-times-rows work budget. All 112 distinct reference polynomials are enumerated by a separate full syntax grammar and deduplicated by independent exact coefficient expansion. The 25-point Cartesian grid [-2,2]^2 separates the degree-at-most-three polynomials; this justifies observational deduplication in this experiment only. Neither candidate generation nor inverse lookup receives the reference expression.

Four factorial arms vary intermediate layer deduplication and final-layer inverse lookup. Two additional forward arms change operator enumeration from addition-first to multiplication-first. Raw inverse still uses an index mapping each column to its first representative, but does not deduplicate intermediate search layers. The inverse lookup tests addition and both subtraction directions; multiplication is scanned in all arms. The exact coefficient expansion scores a returned expression, not a training fit alone. A CI regression also cross-checks the production polynomial verifier at the 12,500 budget.

Static charges include failed inverse probes (3 nodes per row) and re-evaluation of a successful inverse result (5 nodes per row). Candidate-vector generation is guarded by the remaining static budget. Hashing, indexing, object allocation and target generation are not represented in this proxy; timings and memory are separately recorded, not claimed equivalent across arms. Each arm/budget worker is a fresh Linux process capped at 512 MiB virtual address space, 90 CPU seconds and a parent-enforced 120-second subprocess timeout. These are worker-wide safety caps, not matched per-task physical costs. Peak RSS is process high-water including interpreter, targets and records; it is not incremental search memory. Local CPU clock granularity and worker RSS overhead make small differences unreliable.

## Local result

The benchmark script was run locally in all 42 configurations (4,704 tasks); every returned program matched the independent exact normal form. Work limits were respected and all six arms rejected a distinguishable fourth-degree out-of-grammar target. The executed file's Git blob SHA was e06d3d7958c98b0992434d31ddf652feb5b78574 and matched the committed script.

| Budget | Raw forward | Dedup forward | Raw inverse | Dedup inverse | Raw mul-first | Dedup mul-first |
|---:|---:|---:|---:|---:|---:|---:|
|1250|14|14|14|14|10|10|
|2500|19|19|19|19|19|19|
|3750|25|25|25|25|23|23|
|5000|30|31|77|77|29|31|
|7500|35|42|99|102|38|46|
|12500|44|57|106|112|46|60|
|25000|57|80|112|112|60|88|

At 12,500 work units the aggregate actual static work charged across all 112 tasks was 1,029,675 raw forward; 960,300 dedup forward; 537,650 raw inverse; 499,650 dedup inverse. These are totals across successful and unsuccessful searches, not matched successful-only costs. The raw inverse arm adds 62 solves over raw forward; intermediate dedup adds 13 without inverse and 6 with inverse. Different operator order changes solve counts, and the original production proposer has a different enumeration and accounting path. This is a controlled development harness, not a direct production speedup measurement.

## Reproduction and limits

Run `python scripts/bench_residual_ablation.py > residual-ablation.json` on Linux. Run `python -m pytest src/test_residual_ablation.py -q` from the installed repository root. CI checks the full deterministic count matrix, work bounds and complete case IDs; publishes per-case programs, references, outcomes, work, CPU time and worker RSS. Production verifier tests are not claimed locally: direct repository checkout was unavailable in the local execution environment. CI must validate the committed integration.

No claim of autonomous invention or superiority to an external baseline. Next gates: strengthen physical cost measurement (repeated isolated runs, CPU and peak incremental memory), extend the matched design to seven and nine nodes with lazy bounded construction and degree-appropriate separating sets; retain distinct hypotheses for sparse/noisy observations; compare inverse synthesis with strong cached symbolic baselines; then investigate obstruction-driven operator invention and independent frozen transfer.
