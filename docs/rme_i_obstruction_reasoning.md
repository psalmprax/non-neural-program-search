# RME I — residual diagnosis and signed calibration binding

The bounded obstruction_reasoning module diagnoses a polynomial identity by
exact residual L-R. A nonzero residual admits a rational counterexample.
At each variable with current degree k, at least one of 0,...,k leaves a
nonzero polynomial in remaining variables (the root bound over Q). Repeating
specialization constructs a witness without enumerating the full Cartesian
grid. Arithmetic budgets are shared with PCRG replay. It returns an exact
counterexample only after graph replay and optionally constructs a separate
identity R+(L-R)=L when the residual is representable as a bounded leaf.
This correction is algebraic and tautological in the exact ring, not
discovery of a new scientific law, optimized representation or novel
primitive. Failed or over-budget repairs remain unresolved; the original
counterexample is retained. The algorithm still requires exact normalization,
so high-degree or large symbolic cases may abstain. Probe counts are not
bit-complexity or end-to-end speedup measurements.

reasoning_evidence.audit_with_ledger verifies the complete signed policy chain
and pinned witness checkpoint before binding graph nodes. The externally
retained genesis, policy and checkpoint pins and trusted root/witness keys
are mandatory. A statistical evidence node can bind the digest of a valid
signed CALIBRATION event; the payload commitment is reported separately.
MODEL and CONSUME records are not outcome evidence. Quarantine propagates
from revoked ledger records through graph descendants. Pinned evidence
never establishes scientific validity, independence or statistical proof.
Freshness, physical data authenticity and external deployment enforcement
remain trust-boundary requirements. The graph verifier's older caller-pin
API remains unchanged; use this adapter for signed ledger binding.

Local residual tests: six passed, including 100 seeded four-variable
nonzero-polynomial cases. The root-trap fixture required seven probes.
The signed binding adapter and new repository integration tests require
CI. No independent discovery benchmark, formal proof kernel, persistent
recurrent state or autonomous language invention is claimed. RME I remains
partial. RDTE V.2, RME II, Experiment 015B and stages 3–7 remain gated.
