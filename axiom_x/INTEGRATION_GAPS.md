# AXIOM-X scientific integration and validation gate (12 December 2026)

## Confirmed reuse from SCIENTIA-X

- `src/scientia_x/core.py`: hypothesis priors/posteriors, categorical EIG/cost, bounded multi-step adaptive planner, hash-chained SQLite evidence ledger and replay.
- `src/scientia_x/uncertainty.py`: Dirichlet categorical likelihood uncertainty.
- `src/scientia_x/continuous.py`: continuous noisy and censored Gaussian likelihoods, correlated parameter particles and log-likelihood updates.
- `src/scientia_x/verification.py`: independent exact-rational polynomial equivalence checks for supported expressions; unsupported checks unresolved.
- `src/scientia_x/axiom_bridge.py`: native i64 polynomial predictions, explicitly supplied Gaussian measurement sigma discretised into prediction-separated bins, EIG/cost, prior-weighted Bayesian posterior updates, external simulation/instrument adapter with provenance and persistent evidence replay. This is a coarse likelihood approximation, **not** replacement of the continuous models. The caller must supply a trusted executable and acquisition protocol.

## Hard gates before recursive strategy synthesis

1. **Scientific correctness:** reject overflow/invalid model inputs, noisy observations not binary counterexamples, explicitly abstain on conflicting/replayed evidence; check model misspecification and out-of-support measurements. Current probabilistic contamination floor is a chosen modelling assumption, not calibrated evidence.
2. **Independence:** the proposer must not supply its own proof. Existing exact checker is separate but not yet formally linked to AXIOM-X results or APEDP-X. No mathematical claim promotion.
3. **Comparative baselines:** current unary primitive-only depth-two comparator is intentionally weak. Add a strong conventional enumerator, e-graphs or symbolic regression when appropriate; include identical grammar/knowledge/budget controls, learned-vs-manual operator controls, randomized equal-work trials and negative controls. Benchmark claims fail without this.
4. **Total cost:** include concept acquisition, compilation, native subprocess overhead, experimental cost, execution and verification. Record wall time, CPU time, peak RSS and machine/toolchain specification. No measured advantage yet.
5. **Generalisation:** preregister unseen families, held-out parameters/representations, adversarial counterexamples and OOD tasks; freeze test data; report multiple seeds and uncertainty intervals. Development fixtures never count as blind results.
6. **Evidence provenance:** ledger is hash-linked but not externally signed; database-owner rewrites cannot be ruled out without external trust anchor. Freeze protocol, inputs, software/build digest and evidence before claiming replication. Executor callbacks are trusted caller code, not sandboxed.
7. **Native runtime:** concept calls expand macros; not native VM calls, not a measured runtime optimisation. Grammar is unary and structural. Exponentially expanding definitions are bounded/abstain; no general domain guarantees.
8. **Operational boundary:** Rust CLI uses per-prediction process invocation. It is intentionally inefficient, supports i64 quadratic polynomials only, and is not an authenticated or general scientific execution RPC. Python subprocess timeout controls only the predictor; injected experiment callbacks are not sandboxed or timed out.
9. **Statistical calibration:** quantisation of noisy measurements into categorical bins loses information; instrument sigma and costs are caller-supplied, not inferred or validated. Calibrate on external measurements before field use.
10. **Governance:** PR #39 remains draft against stage until all workflows pass, review is performed, baselines and protocol gates are met. Earlier green native CI does not establish a general discovery result.

## Current deliverable and honest boundary

The integration is implemented and includes native Rust and Python tests, but its latest workflow must pass. It supports a caller-supplied external simulator via a controlled callback; no physical instrument connector or automatic unsupervised experimentation is included. Bayesian updates are conditional on user-chosen likelihoods, not proof. Remaining gates require new tests, experiments and independently checked evidence, not merely additional architecture diagrams.
