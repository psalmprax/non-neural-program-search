# QEC-X: bounded quantum error-correction discovery

## Purpose and boundary

QEC-X is a separate quantum error-correction (QEC) adapter for NNPS. It does not extend the QPhase-N reversible-circuit gate vocabulary and does not treat reversible-circuit equivalence as evidence that a code corrects errors. Its first implementation searches a small, explicit family of CSS constructions, then applies a mathematical referee written independently of the construction routines.

The current implementation is a research foundation for generating and rejecting code hypotheses. It is not yet a general quantum-code discovery engine, a quantum compiler, or evidence that NNPS has discovered a new or hardware-superior code.

## Implemented

The module is **src/qec_x.py** and has no new runtime dependency beyond the Python standard library.

### Candidate constructions

The bounded proposer currently enumerates:

- The standard Steane/Hamming CSS construction.
- Hypergraph products of small one-row repetition parity-check matrices.
- Hypergraph products of small cycle-incidence matrices, including the 3-by-3 cycle construction.

The hypergraph-product implementation uses the CSS block matrices

\[
H_X = [H_1 \otimes I_{n_2} \mid I_{m_1} \otimes H_2^T],
\qquad
H_Z = [I_{n_1} \otimes H_2 \mid H_1^T \otimes I_{m_2}].
\]

The product structure enforces the CSS commutation relation algebraically, but every generated candidate is still sent to the referee. The proposer is a finite construction library, not an exhaustive search over all binary matrices or all quantum codes.

### Independent mathematical referee

The referee recomputes the following directly from the candidate check matrices over GF(2):

\[
H_X H_Z^T = 0 \pmod 2,
\qquad
k = n-\operatorname{rank}(H_X)-\operatorname{rank}(H_Z).
\]

For nonzero logical dimension, it computes both CSS distances by increasing-weight exhaustive search:

\[
d_X = \min_{v \in \ker(H_Z)\setminus\operatorname{row}(H_X)} \operatorname{wt}(v),
\qquad
d_Z = \min_{v \in \ker(H_X)\setminus\operatorname{row}(H_Z)} \operatorname{wt}(v),
\qquad
d = \min(d_X,d_Z).
\]

A distance is called exact only after every lower-weight vector has been excluded. Search-state or wall-clock exhaustion returns UNRESOLVED; it does not return a lower bound as though it were the distance. A failed commutation relation returns INVALID. Zero-logical-qubit codes have no reported logical distance.

Each candidate has a deterministic SHA-256 digest of its matrices and width. Referee records include matrix ranks, dependent check-row counts, the distance witnesses, validator version, and configured budgets.

### Exact decoder under a limited noise model

The function evaluate_css_iid_noise enumerates all \(2^n\) data-error masks and uses exact maximum-likelihood decoding over syndrome and stabilizer-equivalence classes. X and Z errors are evaluated separately, and the reported combined failure probability assumes independent X/Z data-error channels.

The assumptions are deliberately narrow:

- Independent Bernoulli X and Z data errors on physical qubits.
- Perfect syndrome measurement.
- No circuit-level gate faults, measurement faults, leakage, coherent errors, correlated noise, or hardware-specific crosstalk.
- Exact decoding is limited by an explicit \(2^n\) state budget and wall-clock budget.

The reported quantity is a finite-size logical failure probability under this stated model. It is not a threshold estimate, a circuit-level logical error rate, or proof that a practical decoder can achieve the same performance.

## Use

\`\`\`python
from qec_x import (
    steane_7_1_3,
    verify_css_code,
    evaluate_css_iid_noise,
    run_qec_discovery,
)

candidate = steane_7_1_3()
proof = verify_css_code(
    candidate["hx"],
    candidate["hz"],
    n_qubits=candidate["n_qubits"],
)
print(proof["code"])  # [[7,1,3]] when exact distance completes

noise = evaluate_css_iid_noise(
    candidate["hx"],
    candidate["hz"],
    n_qubits=7,
    p_x=0.01,
    p_z=0.01,
    max_states=128,
)

discovery = run_qec_discovery(max_qubits=18)
print(discovery["verdict"])  # INSUFFICIENT_EVIDENCE
\`\`\`

Install the package in editable mode as described in the main README. QEC-X is exposed as the top-level qec_x module.

## Promotion policy

No candidate is promoted by the current QEC-X run. run_qec_discovery deliberately returns INSUFFICIENT_EVIDENCE and unique_support=False, even when candidates pass the algebra and exact small-code distance tests. The finite construction library cannot justify uniqueness or novelty.

A credible claim that a candidate is a new, useful QEC code still requires all of the following:

1. Literature and independent code-equivalence review to establish novelty rather than a relabelled or locally equivalent known code.
2. Independent implementations of the mathematical referee and decoder, with certificates and adversarial tests.
3. Comparisons against established codes under identical physical-noise assumptions, code-size budgets, connectivity, and decoder compute budgets.
4. Circuit-level noise including faulty gates, resets, measurements, idles, leakage where relevant, and repeated syndrome rounds.
5. Practical decoder evaluation (for example MWPM where applicable, belief propagation with ordered-statistics post-processing, or other domain-appropriate baselines), not only the exact small-code decoder.
6. Threshold studies with prespecified finite-size scaling, multiple seeds, statistical uncertainty, and an untouched forward set.
7. Hardware-layout and routing/resource accounting, including ancilla and measurement overhead.
8. Frozen forward tests and independent replication without post-hoc changes to the candidate or decoder.

The next engineering stage should extend the candidate families and support a wider stabilizer representation while keeping the referee independent; then add circuit-level noise and practical decoders. Those additions must not weaken abstention or turn a synthetic test pass into a scientific discovery claim.
