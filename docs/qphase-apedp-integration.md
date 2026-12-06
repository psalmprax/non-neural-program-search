# QPhase verification and APEDP-X integration boundary

## Current scope

QPhase is a three-qubit CNOT-dihedral *classical reversible state-transformer* vocabulary with a phase-exponent field. It is not a general state-vector simulator and does not currently implement arbitrary quantum gates, measurement, noise, or a full ZX-calculus backend.

## Verification contract

A synthesis result is admissible only when its status is `proved` and it carries a Z3 UNSAT proof for the inequality between the target and candidate 64-bit bit-vector functions. Agreement on sampled training examples is not a proof. SAT supplies a counterexample; UNKNOWN, timeout, value-cap exhaustion, engine errors, and missing certificates must remain unresolved.

The proof domain is the complete 64-bit packed state: basis bits 0–2, phase bits 3–5, and pass-through bits 6–63. The extended tests also exhaust all 64 low-bit encodings and exercise upper-bit preservation, then test long random operation sequences against a separately written scalar oracle and the native C engine.

## APEDP-X hand-off contract

The current stable hand-off is the JSON representation returned by `QPhaseResult.to_dict()`. A consumer should preserve:
- `schema_version`
- `status`
- `num_qubits`
- ordered `operations`
- `proof.method`, `proof.input_bits`, and `proof.domain`
- complete `search` diagnostics
- `proposer`

APEDP-X must treat `proved` plus a recognised proof receipt as necessary, not sufficient, for promotion. It should independently replay the operations and re-check equivalence in its own adjudication boundary. All other statuses map to unresolved/abstain; no proposer output can override that decision.

## Explicit non-claims

The current certificate is a compact proof receipt, not a portable proof object. It does not contain a solver proof trace or independent checker artifact. The current QPhase implementation is not yet registered as a native APEDP-X proposer. A direct adapter must be added in the APEDP-X repository after its current stage interfaces and governance requirements are inspected.

## Benchmark interpretation

`scripts/bench_qphase.py` is a reproducible smoke benchmark. It records wall time, search diagnostics, candidate size, and proof status for several targets. It is not a comparison against Qiskit, tket, Cirq, or other synthesis systems; no superiority claim should be drawn from it.
