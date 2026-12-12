# RESIDUAL-ABLATION-004 — bounded adaptive multiplication

Development extension; no production defaults, discovery verdicts or stage changes. The previous PR head 6a8546f59690781806295ab4cd4c325a2c0fef59 passed Core #485 and reasoning #20.

## Policy and correctness boundary

The optional adaptive_multiply mode requires exact inverse multiplication. Each lookup charges a probe, rejects a zero factor with nonzero target, and reuses an existing full or projected index. A new partial-support index is built only after a second visit to that support, with at least eight partners, fewer than eight stored partial indexes per partition, and remaining attempt budget at least twice the partner count. Otherwise return the unfiltered partner list for forward checking. In adaptive mode the lookup is therefore a candidate filter (possibly a superset), not an exact result oracle in isolation. The existing caller evaluates each proposed product and accepts only compatible vectors; canonical polynomial identities deduplicate mathematical equivalents. Neither a scan nor an index can omit a compatible partner. Every combination, probe and index insertion remains charged. The policy has no reference target AST, timing calibration or globally optimal cost guarantee. It switches multiplication search only; additive and subtractive inversion retain the preceding fixed policy.

Local tests passed 6/6: policy build/reuse and budget fallback, eight-index bound, 45 exhaustive sparse one-variable cases and 30 seeded two-variable cases (75 complete-set comparisons against forward enumeration), plus 120 restricted-budget searches with subset checks. Local source hashes matched committed blobs: deep_residual.py 73c6e876289f9a729b3434a2528c8d6bcc2438ba, multiplicative_index.py e2acb567d4fcc9d1dc4606ad3dcfc8e2eff92833, test_adaptive_multiply.py d2f7a674b59f305f5ac726a1eb21ad9118e88ccc.

## Development evidence

Local in-process runs completed all 108 searches (84 original/seeded, then 24 additional degree-certified cases). All four arms solved all 24 dense targets and completed the three controls. An independent recursive evaluator checks equivalence on the 7x7 separating grid (degree per variable <=6). Sparse complete sets match by exact normal form. No physical timing claim is made for these in-process runs. Nine fixed-seed syntactic trees simplified to smaller expressions, so they provide no genuine deep-search challenge; this negative observation motivated six added monomial controls. Their total degree d implies at least d variable leaves, hence >=2d-1 AST nodes for this +,-,* grammar. The final benchmark script hash is 597b2f2a377d843a676f749aeccdf3028fc6aa81.

| Target | Forward | Add inverse | Full inverse | Adaptive |
|---|---:|---:|---:|---:|
|sum7|2605|1081|651|651|
|product7|3511|1188|717|702|
|difference7|3005|1101|671|671|
|offset9|5995|4294|4294|4294|
|product9|10549|4362|4748|4363|
|signed9|5148|4292|4292|4292|
|product11|58528|23907|24630|23908|
|shift11|97432|36734|23110|23044|
|mixed11|10831|10831|10831|10831|
|nine seeded cases total|18783|18783|18783|18783|
|degree4-0|1888|685|696|686|
|degree4-1|1890|687|696|688|
|degree5-0|10826|4639|4748|4640|
|degree5-1|10828|4641|4748|4642|
|degree6-0|58486|23865|24630|23866|
|degree6-1|58488|23867|24630|23868|
|dense total|358793|164957|152875|149929|
|sparse7|3845|1643|1347|1370|
|zero7|3845|2449|2298|2298|
|outside7|3845|1522|819|839|

Adaptive reduces dense aggregate attempts by 1.93% vs full inverse, 9.11% vs additive inverse and 58.21% vs forward. It is slightly worse than full inverse on two complete-search controls and costs one extra probe vs additive inverse on several product targets. The adaptive policy does not dominate all controls. The 51/335/0 compatible hypothesis counts remain unchanged for sparse7/zero7/outside7. No independent holdout, statistical confidence, or universal superiority claim follows.

## CI and outstanding limitations

Run PYTHONPATH=src python scripts/bench_masked_residual.py --adaptive on Linux. CI runs 27 cases x 4 arms x 3 repeats = 324 workers under the existing 200000 attempt, 3s soft/4s hard process CPU, 10s parent wall and 512 MiB address-space ceilings. A separate job preserves the earlier 003 benchmark and publishes the adaptive report; it requires all worker records and non-vacuous verification per case/arm, including complete control sets. Timings are not thresholded. The local isolated invocation exceeded the local tool window; only the direct in-process comparison is claimed complete.

Next gates: improve cost model with measured index/selectivity costs and budget-aware additive vs forward selection; compare on independently frozen, larger non-monomial families with actual physical costs; correlate noise and uncertainty through calibrated likelihoods, not exact-fit promotion; persist verified mathematical knowledge with provenance; invent representations beyond supplied operators; independently verify cross-domain transfer and APEDP-X boundary. The eight-index cap is per partition, not a byte memory proof. OMLE-X 015 and scientific superiority remain gated.
