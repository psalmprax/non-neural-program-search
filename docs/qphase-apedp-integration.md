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

## How an operation is read (since 7 December 2026)

One function reads an operation for all three QPhase modules: `qphase_n.read_operation`, called by
`qphase_n.normalize_operations`, `qphase_superopt.normalize_operations` and `voc_qphase.apply_sequence`.

- An operation is a dict with exactly the keys `name` and `targets`, or a `(name, targets)` pair.
- The name is a text; capitals are accepted. The targets are a list or a tuple of whole numbers.
- Nothing is converted on the way in. Anything else is refused with `ValueError`, and the message names a
  long value briefly.

Before, a name went through `str()` and a target through `int()`. Of 17 loosely typed operations tried, the
three readers read 11, 11 and 8 as a gate: `1.9` and the text `"1"` were qubit 1, `True` was qubit 1, the text
`"01"` was qubits 0 and 1, the text `"x0"` was X on qubit 0, and a key the reader did not know (a condition)
was dropped. The Z3 referee then certified the gate the reader had made: X on "qubit 1.9" was `equivalent` to
X on qubit 1, with an UNSAT proof. All 17 are refused now, by all three.

Also closed with it:

- `voc_qphase.apply_sequence` applies only operations of the vocabulary (`GATE_SPECS`). X on "qubit" 5 of the
  three used to flip a phase bit: state 0 became basis 0 with phase 4.
- The number of qubits is a whole number. `3.0` was taken as 3, and infinity ended in `OverflowError`.
- A name of ten million characters made an error message of ten million characters; a target of 5,000 digits
  could not be printed at all.

Unchanged for well-formed input: 20,000 random operation lists (pairs, lists with capitals, dicts) give the
same result through all three readers before and after, 300 referee pairs the same verdict, and the three
benchmark steps of the CI job the same output apart from timings. Whole numbers of other integer types (NumPy's)
are still targets.

APEDP-X's adapter (`apedp_dyn/vqc/nnps_proposer.py` in `psalmprax/science`) reads the hand-off by the same
rules, so both sides now agree on what a result says. Tests: `src/test_qphase_n.py` and `src/test_qphase.py`
(49 added; 42 of them fail on the readers as they were).

## Explicit non-claims

The current certificate is a compact proof receipt, not a portable proof object. It does not contain a solver proof trace or independent checker artifact. The current QPhase implementation is not yet registered as a native APEDP-X proposer. The APEDP-X `stage` branch already contains `apedp_dyn.vqc.nnps_proposer.verify_nnps_result`, which accepts this schema and independently re-adjudicates the candidate with APEDP's VQC unitary referee. Its adapter tests are in `tests/test_vqc_nnps_proposer.py`. The NNPS extended suite now tests that `QPhaseResult.to_dict()` emits the required schema fields. This is a tested serialization boundary, not yet a live cross-repository runtime dependency: APEDP-X does not import or launch the NNPS package automatically.

## Benchmark interpretation

`scripts/bench_qphase.py` is a reproducible smoke benchmark. It records wall time, search diagnostics, candidate size, and proof status for several targets. It is not a comparison against Qiskit, tket, Cirq, or other synthesis systems; no superiority claim should be drawn from it.
