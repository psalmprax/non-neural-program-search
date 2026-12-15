# Consolidated remediation increment 05 — support-aware exact grid

Exact predecessor: `4088421216b412f26881cc1642e23b3e808a69ed`, PR #43 targets stage. The previous lower-set verifier remains the default; this candidate adds an opt-in bounded support mode, not a change to the default RDTE synthesis route.

## Implementation and proof scope

For each instruction propagate a conservative union of downward exponent boxes: constant and variable singleton maxima, negation preserves boxes, addition unions them, multiplication forms pairwise Minkowski sums. A box contained in another may be discarded, since the containing box covers every exponent in it. The union of the final support envelope and the declared target support is downward closed and contains every possible nonzero monomial of the difference. The same falling-factorial triangular interpolation argument as increment 04 therefore proves exact identity by evaluation at every point of that union. No numerical or probabilistic acceptance. No assumption of cancellation. All reachable topologically ordered instructions imply that the output is last.

The optional grid_mode='support' mode meters node visits, generated candidate boxes, dominance comparisons and enumerated points. max_boxes defaults to 16, valid 1–64. Exceeding that cap abandons the tentative plan and falls back to the original degree lower set; all spent planning work is retained. Exhausted planning budget returns UNRESOLVED. A complete grid plus planning must fit the declared work cap before evaluation. Planning units are a proxy, not actual bit-operation counts. Sorting, validation and other bookkeeping remain outside that meter. Existing degree and rational bit caps remain. The planner materializes a bounded set of points, unlike the default streaming degree grid. Dense inputs may cost more; default choice remains unchanged pending matched workload comparisons. No general cancellation handling or independent scientific approval established.

## Actual local verification

Exact predecessor source and test blobs matched 851049bb84c1bfd5504a4b99cdd72eec97ab1018 and cd15e04738297e7ef5643e3f89ef9c2476932985. The three added tests fail on the predecessor because the support option is absent; the existing five pass. After implementation, all eight pass (0.11 s). Tests include 40 seeded rational polynomial identities and their altered-target controls, mixed products, forced box-limit fallback, invalid options and work-budget exhaustion. Compilation and tracked diff whitespace checks passed. Locally tested source and test hashes match a294512423ca9083422385624b569a57c8de1047 and c7a4f3a8468eb793dab1c4624b0ed189a696a0f1. Only the standalone verifier source subset was tested locally; no full installed-package or research-suite validation claimed. The existing CI test file already includes the new tests.

Constructed sum of four sixth powers, identical 27-instruction/23-operation DAG, nine local timing runs per mode:

| Metric | Degree mode | Support mode |
|---|---:|---:|
| Evaluation points | 210 | 25 |
| Metered work (including support planning) | 10710 | 1393 |
| Planning work | n/a | 118 |
| Median verification time | 4.889 ms | 0.844 ms |
| Proof at 5000 work cap | UNRESOLVED (by count preflight) | EXACT_GRID_PROOF |

Scope: one constructed sparse polynomial, not a representative scientific workload or universal performance improvement. The optional mode is not automatically used in RDTE V.2; portfolio selection and acquisition/verification cost across diverse inputs remain open.

## Integration and remaining limitations

Preserve active predecessor CI; the candidate is prepared but not attached if any predecessor workflow is still running. All existing consolidated closure criteria remain active. Broader mathematical grammar, mandatory authenticated authority, OS containment, aggregate resources, engineering refactors, scientific comparisons, integration and research acceptance remain unfinished. No parent acceptance checkbox closed (17 checked, 85 open); external infrastructure and independent review remain separately tracked. Stage unchanged under owner condition.
