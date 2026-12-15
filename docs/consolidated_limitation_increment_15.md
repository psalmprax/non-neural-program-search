# Consolidated remediation increment 15 — primary DAG polynomial liveness

Published predecessor `1bc92f876fa9e7dfb4cd4da41f6664a1f82afaae`, PR #43 targets stage. No additional branch or stage merge.

## Implementation and compatibility

The primary symbolic verifier previously retained every expanded instruction polynomial until final comparison. Compute last-use indices from the validated pinned instruction list, and drop an operand's polynomial reference immediately after its final consuming operation. Repeated operands and shared subexpressions remain available until their actual final use. The original execution order, all intermediate arithmetic, proof-work charging, exception behavior for exhausted budgets, instruction and arithmetic counts, output pin, and receipt schema remain unchanged. The output remains available for comparison against the independently normalized target. Remove the extra local reference in negation so it cannot unnecessarily extend operand lifetime. This is a linear instruction-index pass and bounded additional metadata, not a universal bound on live polynomial memory or process RSS. All shared kernel limits remain unchanged.

## Actual local evidence

An isolated copy of the exact published production-module subset was used, excluding unrelated concurrent local edits. Predecessor primary DAG blob 22e6f947cbd1ea95634d2939b93d9c33e63f37ee; predecessor graph and RME blobs c19b81ca78693e0ced22bd527a3574cdf187df9f and cb80a71a190d477e0e1ee2cbb0dfc80993690065. New liveness regression fails against the old implementation (122 simultaneously live tracked expanded intermediate maps); the repaired implementation reduces that count to 61. The retained shared-reference and exact budget boundary control also passes. Final isolated suite: 54 passed in 0.88 s, comprising the 52 existing subset tests and two new controls. Exact old/new receipts matched across seven work limits on the same constructed 64-term polynomial fixture. Both new tested blobs match GitHub uploads: 9f1c867c4307f8c2906f708b9fccbc981b032173 and fa91f64de12849b4dd60598fa190351e09bcf861. Compilation passed and scoped source diff checked. New tests explicitly included in Discovery CI.

Matched local development benchmark, 127 instructions, 122 arithmetic operations, 2511 metered work units, 64 terms. Thirteen alternating timing runs per implementation and seven separate tracemalloc peak measurements per implementation, identical receipts:

| Metric | Old | New |
|---|---:|---:|
| Peak live tracked combination results | 122 | 61 |
| Median traced Python allocation peak (bytes) | 262448 | 83296 |
| Median verification time (ms) | 3.229738 | 3.198157 |
| Metered work | 2511 | 2511 |

Traced allocation peak reduction approximately 68.3% on this fixture, not a process RSS or whole-system memory guarantee. Timing is effectively unchanged; no general speedup claim. The liveness count instrumented combination results with weak references; it does not count every allocation. Full installed package, independent review, whole-workload characterization, and exact-head CI still required.

## Remaining closure

The broader matrix of 85 open acceptance items remains active. This addresses a scoped primary DAG memory-liveness defect, not whole-system memory accounting, full engineering decomposition, mandatory authority integration, migration, generalized proof grammar, complete OS containment, governed resource accounting, generalized optimization, tensor/attention integration, cross-engine experiment controller or independent comparative evaluation. Independent infrastructure, independent review and CI are separately tracked. No parent acceptance checkbox closed; stage unchanged. Publish only after predecessor CI and exact-head comparison; do not overwrite concurrent work.
