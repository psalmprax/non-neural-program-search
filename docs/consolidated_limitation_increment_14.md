# Consolidated remediation increment 14 — indexed proof-graph scheduling

Published predecessor `5972d3d689cc8fb4b8c201bb865a072696774a17`; prepared replay-efficiency parent `99670d407a86d3df50bd9f3d2f8e627be6e8c69d`. PR #43 targets stage. No additional branch or stage merge.

## Implementation and compatibility

Replace repeated scanning of all pending nodes with a dependency index and unsatisfied-dependency counters. Every dependency edge is indexed once and released once. Sort each readiness wave by canonical node ID, and defer newly ready nodes until the next wave. This preserves the original evaluator order rather than substituting a heap-based topological order that could redistribute the shared proof budget. Cyclic graphs still fail closed. Existing graph validation, rule dispatch, arithmetic cost, statuses, conclusions, revocation propagation, snapshot encoding and signatures are unchanged. Scheduling complexity becomes O(V+E+V log V) including per-wave sorting, with O(V+E) auxiliary storage; the old repeated readiness scans can be quadratic for deep graphs. This does not optimize the mathematical evaluator or remove full graph re-audit. The index adds bounded memory and its costs, like the previous scheduling costs, are outside the metered arithmetic proxy.

## Actual local validation

The exact previous reasoning_graph blob 321867067bfb41cf39c575af9c89ede83c974817 and prepared replay source cb80a71a190d477e0e1ee2cbb0dfc80993690065 were verified locally. All 50 existing production-subset tests passed before changes; final combined subset 52 passed in 0.76 s. Two new tests compare the old readiness-scan algorithm against the new index across 72 seeded DAGs (up to 256 nodes and eight dependencies per node), reject a pure and partially reachable cycle, verify deep valid transitive proof graphs under six different budgets, preserve status insertion order, and verify identical recurrent snapshot bytes and replay receipts. Separately loaded the exact old full audit module and compared its results with the new implementation across 18 budget/revocation combinations; all receipts and status orders matched. Python compilation and tracked diff whitespace checks passed. Tested new source blob c19b81ca78693e0ced22bd527a3574cdf187df9f and regression blob 1e252432c589434cde9185946f950bd448e4c90a match GitHub uploads. New regression file explicitly included in Discovery CI.

Matched local development benchmark, 241 actual graph nodes, 241 dependency edges, 62 readiness waves and 1018 mathematical work units. Thirteen alternating timed runs per arm; the scheduling-only measurement averaged ten traversals per run, excluding graph validation, while the separate full audit measurement used the exact old and new audit modules:

| Metric | Old | New |
|---|---:|---:|
| Median dependency scheduling | 0.561072 ms | 0.087564 ms |
| Median complete audit | 9.322781 ms | 8.793619 ms |
| Metered proof work | 1018 | 1018 |

The isolated scheduler is approximately 6.41 times faster; complete audit improvement is approximately 5.68%. Retain the modest end-to-end benefit rather than extrapolating the scheduling speedup. This constructed deep graph is not a representative scientific workload or a universal runtime guarantee. No complete installed-package validation or peak-memory characterization claimed.

## Remaining closure

The broader matrix of 85 open acceptance items remains active. This addresses a scoped ENG-04/RME replay performance limitation, not all engineering complexity, proof resource accounting or incremental mathematical audit. Mandatory authority integration, migration, generalized proof grammar, complete OS containment, governed resource accounting, generalized optimization, native refactors, tensor/attention integration, cross-engine experiment controller and independent comparative evaluation remain unfinished. Independent infrastructure, independent review and CI are separately tracked. Preserve active predecessor CI and attach both prepared commits together only after predecessor full CI passes or an actual failure requires remediation. No parent acceptance checkbox closed; stage unchanged.
