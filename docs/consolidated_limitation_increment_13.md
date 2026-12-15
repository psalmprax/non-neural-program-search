# Consolidated remediation increment 13 — recurrent replay efficiency and final-head binding

Published predecessor `5972d3d689cc8fb4b8c201bb865a072696774a17`, PR #43 targets stage. Its parent 1672a92 passed all six CI workflows before publication. No new branch or stage merge.

## Implementation and scope

The recurrent replay loop previously decoded and validated the current snapshot, decoded the preceding snapshot inside public advance, and decoded the rebuilt bytes again. Extract a shared private transition kernel over already validated inputs. Public advance retains bounded caller-input capture, validation of its preceding snapshot, graph audit, canonical serialization and output validation. Replay retains only the preceding validated state, reconstructs the transition through the same kernel and compares the rebuilt canonical bytes to the validated input snapshot. It still recomputes all mathematical proof statuses, trust and revocation policy, and transition/cumulative work. No stored proof receipt or work is trusted. The existing two-pass pinned storage reads and external checkpoint ancestry checks are retained. The final recovered head digest is explicitly checked before returning the receipt, as direct replay already does. No snapshot schema, signature, canonical encoding or proof work changes. This is not a cache of verified statuses or an incremental proof-audit algorithm; complete ancestry replay remains required.

## Actual local evidence

Recovered the interrupted local implementation from the preceding turn. Verified the exact predecessor RME blob 43cadf5590ddc3ad3848c11c2a9c53257a01b097; new source cb80a71a190d477e0e1ee2cbb0dfc80993690065 and regression file 548a2e04fb4767be0291bef39f867fd327a4c56f match GitHub uploads. Reran the actual 50-test production-module subset: all 50 passed in 0.52 s, including the 47 existing tests and three new controls. Against an isolated copy of the exact old RME module, the three new tests yielded two failures and one pass: redundant decoding and missing final return-boundary commitment check reproduced; forged-work refusal already passed and remains enforced. The new final-head control is a deterministic fault injection at the internal replay return boundary, not evidence that an unmodified trusted store spontaneously returns the wrong head. Compilation and tracked diff whitespace checks passed. Added the standalone test to the explicit Discovery CI list. Full installed package and exact-head CI still required.

Repeat matched local measurement: 32 generations, 64 cumulative graph nodes, identical canonical snapshots, histories, and expected proof receipt. Both arms were checked for identical results. Seven timed runs per arm, same process and storage fixture; counted load calls in separate untimed runs.

| Metric | Old | New |
|---|---:|---:|
| Direct replay full snapshot loads | 95 | 32 |
| Filesystem recovery full snapshot loads | 191 | 128 |
| Median direct replay time | 118.966 ms | 65.372 ms |
| Median filesystem recovery time | 207.227 ms | 153.957 ms |

Direct replay median reduction approximately 45.05%; filesystem recovery approximately 25.71%. These are local constructed-fixture measurements, not universal runtime or durability guarantees. No change to metered proof work, total-resource enforcement, or full graph re-audit complexity.

## Remaining closure

The broader closure matrix remains open, including mandatory authority integration, migration, generalized proof grammar, complete OS containment, governed resource accounting, generalized optimization, native/engineering refactors, tensor/attention integration, cross-engine experiment controller, and independent comparative evaluation. No parent acceptance checkbox closed (17 checked, 85 open). Independent deployment infrastructure, independent review and CI are separate blockers. Stage unchanged under owner condition. Preserve current predecessor CI before attaching candidate.
