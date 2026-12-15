# Consolidated remediation increment 09 — verified input snapshots and RDTE grid integration

Published predecessor `e3e7f653c36c854efafd23687e937747b1aa7457`, PR #43 targets stage. Its parent 4b1a7a3 passed all six workflows before exact-cancellation candidate publication. No new branch or stage merge.

## Implementation and defects

- Primary arithmetic DAG verifier: deterministic mutation after pin computation previously changed the evaluated instructions and produced EXACT_PROOF for a target not equal to the pinned program. Snapshot both program and target before validation, hashing and evaluation.
- Proof-graph audit: a mutation during node commitment validation could change the already checked claim and yield EXACT_PROOF for the wrong content-addressed identity. Snapshot all nodes before commitment checks. Freeze external trust and revocation collections before validating the retained pins. A separate injected mutation previously promoted an untrusted evidence pin to PINNED_EVIDENCE.
- Obstruction diagnosis and residual synthesis: retain a bounded private claim snapshot from entry through diagnosis, counterexample and repair. Injected caller mutations previously caused tampering errors or an avoidable unresolved repair; original falsification and exact repair now replay.
- Add a bounded JSON snapshot helper that captures only exact JSON types, retains the existing depth, width, integer, string and byte bounds, and does not invoke user copy hooks. It validates captured values, not mutable values subsequently re-read. It is not a transactional atomic snapshot of concurrent arbitrary nested edits, or a defense against hostile code that can mutate verifier internals. Extra copying and structural validation have real overhead outside the arithmetic-work proxy; representative performance and maintainability of the shared bounds still require characterization.
- RDTE synthesis exposes independent_grid_mode='degree'|'support'|'auto' when independent=True. Both executable programs must pass their independent verification and their costs must agree with primary exact replay. All grid and planning work remains charged against max_ops. Refuse nondefault grid mode when independent verification is disabled. The degree default is preserved because earlier development comparisons found overhead on dense cases. Optional auto integration is not universal default promotion and does not guarantee a proof whenever the degree strategy would fit the entire multi-phase synthesis budget.

No changes to canonical DAG/graph wire schemas, mathematical acceptance criteria or independently retained pin authority. No claim of arbitrary symbolic simplification or protection against in-process hostile code.

## Actual local evidence

Reconstructed seven exact production mathematical module blobs from the published head and verified their Git hashes: rational kernel e087318897faab8fdd97004576f119a892b92074, computational DAG 4dad595dc073a130ccb53785a7a10730ec65f53e, obstruction reasoning 84115203df1b5bebdc49e96e853d24d32e508e3a, residual algebra b7d32cc0db814c84dbf988341347e221617b2dce, reasoning graph 80794648197f82cd7afc2a9edb54fbbaf2af23d2, separable baseline ef523479edf0210c3c9533d825a29e46785583be, independent grid bebb78054c43302ea410b8a554b78e2a227ca429. Existing grid, primary DAG and obstruction test file hashes also match published sources. No stub mathematical dispatcher used.

Seven new focused tests failed against the exact predecessor subset (0.07 s), then passed after repair. Final combined subset: 36 passed in 0.35 s (7 new, 15 independent verifier, 8 primary DAG, 6 obstruction tests). Includes 200 existing seeded primary DAG and obstruction controls, frozen wire/receipt compatibility, mutation rejection, noncanonical snapshot refusal, genuine synthesis and both independent proofs. Deterministic mutation injections test specific boundaries, not measured real-world race incidence. Compilation and git diff --check passed. All six changed source/test blobs match exact locally tested hashes. Added new regression file to explicit Discovery workflow list. Full installed package, full proof-graph/RME suites and other repository workflows not run locally; exact-head CI required.

Constructed mixed sparse polynomial x^6+z^6+xy+x^2y. Same actual generated original and optimized DAGs (15 and 13 arithmetic operations), exact counterexample and exact repair in both independent verification modes:

| Metric | Degree | Auto |
|---|---:|---:|
| Original-program proof points | 49 | 16 |
| Selected-program proof points | 49 | 16 |
| Total independent verification work | 3626 | 1349 |
| Total synthesis/proof work | 5240 | 2963 |
| Proof at combined cap 2963 | UNRESOLVED | EXACT_COMPRESSED_REPAIR |

Total metered work reduction 43.45% on this constructed fixture; auto planning included (82+83 units). No timing or physical resource improvement claim. Meter excludes snapshot, hashing and structural validation work; no representative scientific comparison or independent acceptance established.

## Remaining closure

The consolidated workstream matrix and 85 open parent/acceptance items remain active. Current scoped fixes advance RDTE V.2, RME I proof-graph consistency and Stage 5. Remaining broad mathematical grammar, mandatory authority and durable recovery, aggregate and pre-import containment, governed resource accounting, generalized joint optimization, engineering and native refactors, tensor/attention integration, cross-engine experiment controller and independent comparisons remain unfinished. CI, independent deployment infrastructure and independent review are separate blockers. Preserve current exact-head CI before advancing branch; no parent checkbox closed, no stage merge.
