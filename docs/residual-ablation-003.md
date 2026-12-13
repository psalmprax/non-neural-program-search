# RESIDUAL-ABLATION-003 — exact masked inverse multiplication

Development continuation of RESIDUAL-ABLATION-002. Stage remains unchanged; no production defaults or scientific verdicts change.

## Mathematical contract

For each observation a_i b_i = t_i, nonzero a_i requires b_i=t_i/a_i using exact integer/rational arithmetic. Zero a_i with nonzero t_i makes the factor impossible. Zero a_i with zero t_i imposes no partner constraint. Index partners by the projection to the nonzero coordinates, retaining all entries in each bucket and original ordering. The empty support returns every partner if compatible. The full support reuses the already charged additive index. Partial support indexes are built lazily; each probe and insertion is charged before work, and incomplete indexes are never published. Final AST combination and compatibility checks remain in the search. No division by zero, no floating-point rounding, and no fit-only promotion.

Local exhaustive direct-product oracle: 729 integer and 2430 rational factor/target comparisons, repeated with and without shared full index (6318 checks total), all passed. Index entries fell from 196 to 168 in each alphabet with full-index reuse. Local complete-search differential test: 45 sparse integer/rational target configurations at seven nodes matched forward compatible sets exactly. The final tested source blob identifiers were d414641183c28db51b38e463d82dd574fde615f5 and fd7418f3972799c750baf24e97985025e857c6eb.

## Matched physical ceilings

Three arms: forward, additive/subtractive inverse only, and full inverse. Same public twelve cases, grammar, observation rows, stopping policy, 200000 attempts, 3-second soft process CPU cap (4-second hard cap), 10-second parent wall timeout and 512 MiB address-space cap per isolated worker. The script rotates arm order over three repetitions, records per-case CPU, parent wall time, process high-water RSS and explicit censored outcomes. Complete compatible sets are compared by exact evaluations on a separating grid. For polynomials of degree at most six, seven distinct values per axis distinguish all polynomials in the grammar. First-fit outputs are checked against the reference by an independent evaluator; this is mathematical equivalence in the declared bounded grammar, not unseen scientific validation. No target AST enters the search.

The full local three-repeat invocation exceeded the local tool execution window; it is not claimed complete. A single repetition of the final code completed all 36 isolated workers under the stated ceilings (27 dense verified fits, nine complete controls, no censored outcomes). The local package contained the two exact committed source modules, not a full installed repository. The benchmark script blob 110727b665a527fe079ff48768c99ffa33060f88 matched the committed script. CI runs all 108 workers with the actual installed package and checks non-vacuous per-arm coverage.

| Case | Forward attempts | Add inverse | Full inverse |
|---|---:|---:|---:|
|sum7|2605|1081|651|
|product7|3511|1188|717|
|difference7|3005|1101|671|
|offset9|5995|4294|4294|
|product9|10549|4362|4748|
|signed9|5148|4292|4292|
|product11|58528|23907|24630|
|shift11|97432|36734|23110|
|mixed11|10831|10831|10831|
|sparse7|3845|1643|1347|
|zero7|3845|2449|2298|
|outside7|3845|1522|819|

Dense total attempts: 197604 forward, 87790 additive inverse, 73944 full inverse. Full inverse uses 15.8% fewer aggregate attempts than additive inverse on these nine targets; it is worse on product9 and product11 and ties three cases. On shift11 the final full-vector reuse reduces full-inverse attempts from 25584 to 23110. All arms retain 51 distinct polynomials for sparse7 and 335 for zero7, and all reject outside7 in a complete search. Attempt units are not physical costs. Local individual CPU measurements include very low-resolution readings; do not make a new CPU speedup claim. Worker ceilings are matched but observed time/memory are not equal. Shared-runner timing is not thresholded.

## Remaining gates and design decisions

Full inverse remains opt-in. Extra index construction on distinct partial-support masks can outweigh benefits, and no universal dominance follows from the sample. Next investigate cost-aware, bounded index versus scan selection and compare against both controls on frozen independent target families. Extend noisy measurement support to calibrated uncertainty and correlated errors; exact inverse rejects tolerance rather than discarding possible explanations. Persistent operation provenance and transfer costs, external strong symbolic baselines, independent APEDP-X adjudication, cross-domain operator invention and OMLE-X 015 remain unvalidated. Neither the 12 development targets nor a single local repetition establish revolutionary general capability.

Reproduce on Linux: PYTHONPATH=src python scripts/bench_masked_residual.py; python -m pytest src/test_multiplicative_index.py -q. CI publishes masked-residual.json and requires all 108 worker records, at least one verified dense fit per arm/case and at least one complete compatible-set control per arm/case.
