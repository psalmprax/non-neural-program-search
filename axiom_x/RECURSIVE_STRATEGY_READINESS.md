# AXIOM-X gate before recursive strategy synthesis

Status: **NOT READY** (12 December 2026). Governing PR: #39 -> `stage`, retained as draft. This file records *implemented controls*, *unverified features*, and *scientific evidence still missing*. An authored fixture or passing CI is not an independent discovery.

## Verified implementation mapping

| Requirement | Reused or implemented location | Status/limitation |
|---|---|---|
| Mathematical execution and overflow | `axiom_x/src/lib.rs`, `axiom_x/src/bin/axiom_oracle.rs` | Checked i64, fixed nine-node polynomial. CLI subprocess latency not optimised. |
| Candidate proposal | `axiom_x/src/synthesis.rs`, `axiom_x/src/library_search.rs` | Bounded quadratic and restricted unary grammar. Not state of art. |
| Concept extraction/composition | `axiom_x/src/concept.rs`, `grammar.rs` | Structural extraction and macro expansion, no native call VM or unbounded recursion. |
| Bayesian hypothesis probabilities | `src/scientia_x/core.py` via `axiom_bridge.py` | Categorical posterior conditional on supplied priors/likelihoods. Never mathematical proof. |
| Cost-aware experiment choice | `HypothesisArchive.select_next_experiment` | EIG/caller-specified positive cost, not measured physical cost. |
| Adaptive experiment policy | `HypothesisArchive.plan_adaptive_experiments` via `plan_adaptive` | Bounded exact finite outcome tree, no execution. |
| Noisy measurements | `axiom_bridge.py` categorical Gaussian bins; `axiom_continuous_bridge.py` delegates to SCIENTIA-X `continuous.py` | Two options: categorical with contamination floor or continuous log-likelihood/replay. Continuous adapter assumes fixed known sigma, uses identical parameter particles and has no independent instrument calibration. |
| Uncertain measurement model | `src/scientia_x/uncertainty.py` | Existing Dirichlet categorical model; not yet coupled to the AXIOM-X bridge. |
| External experiment execution | Bridge caller-injected `execute` and native executable predictor | Caller-trusted callback and subprocess; no authenticated physical instrument, sandbox or callback timeout. Failed callbacks are logged. |
| Evidence replay | SCIENTIA-X hash-chained SQLite ledger | Tests replay. No external signature/trust anchor. Database owner rewrite cannot be ruled out. |
| Planning-evidence binding | Bridge `observe` verifies exact selected likelihood model | Test deliberately forges likelihoods. External observations remain untrusted. |
| Misspecification | >8 supplied sigma from all predicted values -> unresolved ledger event | Chosen heuristic, not validated statistical test. |
| Independent identity verification | `axiom_verification.py` -> SCIENTIA-X exact polynomial checker | Exact rational polynomial identity of two supplied expressions, not validation of physical law or checked-i64 overflow semantics. APEDP-X not integrated. |
| Acquisition-inclusive runtime metrics | `axiom_x/src/bin/transfer_benchmark.rs` | Public development fixture; median setup/search wall time, counts, overall process CPU/RSS from CI resource log. Not a blind benchmark. |

## Blockers to remove before starting recursive strategy synthesis

1. **Revalidate CI:** dedicated native Rust and Python bridge tests (including release); full Core/Lean/scientific workflows must pass on the final head. Past green native CI is insufficient.
2. **Statistical calibration:** validate the new continuous SCIENTIA-X adapter on independent noisy and censored datasets, and integrate its parameter uncertainty/censoring into AXIOM-X; retain model uncertainty, validate noise parameters, log-sum-exp stability and outlier/negative controls. The 8-sigma rule and contamination floor are provisional.
3. **Provenance and repeatability:** seal immutable protocol/data/environment/commit and an external evidence digest; distinguish generated observations, real instrument measurements, and simulator fixtures. Add simulated executor with sandbox/timeout and external dataset adapters. Existing Python callback is trusted external code.
4. **Strong matched-budget baselines:** restricted primitive, manual and learned operator arms are development controls only. Add full primitive enumeration, symbolic regression/e-graph and contemporary tool-augmented baselines appropriate to each task; count acquisition/verification/failed search and all computation equally. No invented outcomes.
5. **Blind generalisation and OOD:** preregister sealed unseen families, held-out parameters/representations/domains, multiple seeds, confidence intervals, negative controls and measurement-shift tests. Public fixture x=4 is not blind.
6. **Performance validity:** report wall/CPU time, peak RSS, CPU threads, platform, compiler, energy if available, counts, graph/program memory, subprocess overhead, experimental cost. Restrict conclusions to measured conditions. Per-arm RSS and energy still missing.
7. **Independent scientific referee:** integrate a documented read-only APEDP-X submission boundary, immutable candidate IDs/evidence, negative controls and separate adjudicator. Never allow the generator to mark its own discovery VERIFIED.
8. **Search/representation breadth:** grammar-aware synthesis must be compared fairly against equivalent expressive primitives; support more than unary structural macros only when bounded and independently tested.
9. **Concurrency/security:** thread-safe orchestrator, approved tool/instrument registry, timeout/isolation, permission checks, ledger checkpoints and crash replay. Callback adapter currently lacks sandbox/timeout.
10. **Governance:** no claim of novelty or superiority without frozen independent evaluation. Keep PR draft; only human-authorised governance re-signing can resolve separate APEDP-X manifest mismatch.

## Non-negotiable decision rule

Do not start recursive strategy synthesis merely because an implementation exists or native CI passed. First satisfy the measurable baseline and evidence gates above. New strategies must remain deterministic, typed, resource-bounded and **advisory only** until independently verified. An `UNRESOLVED` result is a valid outcome.

## Development experiment interpretation

The fixture trains on structurally renamed examples of `x(x+1)`, then tests `Phi(Phi(x))` using published points at x=2,3 and a published held-out x=4. Manual and learned vocabulary arms must match; primitive-only is deliberately impoverished. `transfer_benchmark.rs` records timing and counts **only for this development fixture**. Results do not imply superior equation discovery, computational inheritance in unseen domains, or reduced end-to-end cost.

## Additional Phase 2.5 structural representation gate (2026-12-12)

Experiments 003, 004 and 004B supersede any assumption that obstruction learning is already a distinctive form of mathematical intelligence. See ODE_X_AMORTIZATION_003.md, ODE_X_QUOTIENT_004.md and ODE_X_QUOTIENT_CONTROLS_004B.md. The original amortization test failed all eight thresholds. Linear quotient learning improved over separate successful-expression learning, but joint and collision-consensus controls recovered identical coordinates; the latter also recovered coordinates when ODE-X abstained. The current mechanism remains an advisory proposer, not a privileged path or an independently certified discovery.

Separate four questions:
1. **Representation construction:** Can a system synthesize an executable mathematical abstraction from partial evidence?
2. **Representation separation:** Can a frozen learned abstraction enable matched-budget discovery that strong conventional proposers cannot achieve under the same evidence, verification and resource constraints?
3. **Computational benefit:** Is total acquisition-inclusive cost lower at matched coverage? If canonical representations and target solvers are the same, this is a cost comparison, not a capability separation.
4. **Scientific novelty:** Is any new mathematical result independently established, beyond rediscovery of known structures? Finite benchmark agreement is insufficient.

The next research candidate is relation-driven compositional representation synthesis: build typed executable expression DAGs from verified local relations, combine/rewrite them under fixed semantics, and require explicit applicability domains, counterexamples and exact equivalence or proof certificates. Do not prescribe the desired nonlinear feature as the target language. Compare against conventional polynomial nullspaces, symbolic regression, multi-task program synthesis, e-graph/rewrite methods, and ordinary successful abstraction learning under matched observation and computation budgets. Measure representation construction and reuse separately; include intervention costs and out-of-family failures. Where feasible, certify that a declared bounded baseline grammar cannot identify or represent the same solution within its specified limits, and label that claim only for that grammar and budget. An independently frozen family-level evaluation is required; any shared canonical representation across arms defeats a distinctive representation claim for that case. No new promotion authority or changes to the Lean/APEDP-X boundary. The Stage 3–7 gate remains closed.

## Limitation-first development rule (2026-12-12)

Before advancing a research stage, register each material limitation of the preceding experiment, its severity, a concrete remediation or falsification test, and the evidence required to close it. Preserve all prior negative results. Fix implementation defects and rerun affected tests before claiming closure. For scientific limitations, a stronger negative experiment may invalidate the mechanism; explicitly demote or retire that hypothesis rather than declaring it solved. Do not waive missing external evidence, independent frozen evaluation, or governance by adding more internal tests. Continue bounded research within the current stage while these external gates remain open, but do not advance stages 3–7. Record resource assumptions, matched-information controls, and independent verification limits in every protocol. A green CI is not evidence of scientific superiority.

Experiment 007 established that all 349 admissible operators were identifiable with zero or one extra exact observation using either witness or grid selection. The next laboratory must first certify a nontrivial observation-depth lower bound and failure of inexpensive fixed observations, include incomplete/noisy evidence, and compare against an exact conventional adaptive policy as well as a strong fixed design. Do not run a new mechanism on a degenerate laboratory and call it progress toward separation.
