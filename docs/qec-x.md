# QEC-X: bounded quantum error-correction discovery

## Purpose and boundary

QEC-X is a separate quantum error-correction (QEC) adapter for NNPS. It does not extend the QPhase-N reversible-circuit gate vocabulary and does not treat reversible-circuit equivalence as evidence that a code corrects errors. It searches a small, explicit family of CSS constructions and a bounded general-stabilizer family, then applies mathematical referees that recompute the binary algebra independently of the construction routines.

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

### General stabilizer codes (including non-CSS)

QEC-X also accepts a general Pauli stabilizer generator list over the alphabet \(I,X,Y,Z\). Each generator is mapped to a binary symplectic vector \((x\mid z)\) over GF(2). The referee checks pairwise commutation:

\[
\langle (x_i\mid z_i),(x_j\mid z_j)\rangle
= x_i\cdot z_j + z_i\cdot x_j = 0 \pmod 2.
\]

It performs phase-aware row reduction as well as binary symplectic rank calculation. This catches dependent +1 generators whose product would imply the forbidden \(-I\), a consistency check that binary commutation/rank alone cannot provide. Input Pauli strings are interpreted as +1 stabilizer generators. It calculates the stabilizer rank over the \(2n\)-bit representation and the encoded dimension \(k=n-r\). For \(k>0\), it enumerates all non-identity Pauli errors in increasing support weight, retaining only errors that commute with every stabilizer and are not themselves in the stabilizer row space. Exact distance is reported only after all lower-weight Paulis have been excluded. State/time exhaustion is UNRESOLVED.

The proposal library includes the standard non-CSS five-qubit perfect code, independently checked as \([[5,1,3]]\), as well as general-Pauli representations of small CSS candidates. This is a reference suite, not a broad search over non-CSS stabilizer constructions. Subsystem codes and general non-CSS quantum-LDPC families are not implemented.

### Exact decoder under a limited noise model

The function evaluate_css_iid_noise enumerates all \(2^n\) data-error masks and uses exact maximum-likelihood decoding over syndrome and stabilizer-equivalence classes. X and Z errors are evaluated separately, and the reported combined failure probability assumes independent X/Z data-error channels.

The assumptions are deliberately narrow:

- Independent Bernoulli X and Z data errors on physical qubits.
- Perfect syndrome measurement.
- No circuit-level gate faults, measurement faults, leakage, coherent errors, correlated noise, or hardware-specific crosstalk.
- Exact decoding is limited by an explicit \(2^n\) state budget and wall-clock budget.

The reported quantity is a finite-size logical failure probability under this stated model. It is not a threshold estimate, a circuit-level logical error rate, or proof that a practical decoder can achieve the same performance.

For general stabilizer codes, \`evaluate_stabilizer_depolarizing_noise\` separately evaluates an iid depolarizing data channel with total non-identity probability \(p\), assigning \(p/3\) to each of X, Y, and Z on a qubit. It enumerates \(4^n\) Pauli errors and performs exact maximum-likelihood decoding by syndrome and stabilizer coset. This still assumes perfect syndrome measurements and is capped at small \(n\); it does not simulate repeated rounds or faults in the syndrome-extraction circuit.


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

The next engineering stage should expand the candidate families (including subsystem and broader quantum-LDPC constructions) while keeping the referee independent; then add circuit-level noise and practical decoders. Those additions must not weaken abstention or turn a synthetic test pass into a scientific discovery claim.


## General stabilizer-code use

\`\`\`python
from qec_x import five_qubit_perfect_code, verify_stabilizer_code
from qec_x import evaluate_stabilizer_depolarizing_noise

candidate = five_qubit_perfect_code()
proof = verify_stabilizer_code(candidate["generators"], n_qubits=5)
print(proof["code"])  # [[5,1,3]] when exact enumeration completes

noise = evaluate_stabilizer_depolarizing_noise(
    candidate["generators"], n_qubits=5, p=0.01, max_states=4**5
)
print(noise["logical_failure_probability"])
\`\`\`



## Shared NNPS scientific-search integration

QEC-X is available as nnps.QECXScientificAdapter and can be run through the same shared lifecycle used by the other scientific domains:

\`\`\`python
from nnps import System, QECXScientificAdapter, ScientificBudget

adapter = QECXScientificAdapter(max_qubits=18)
result = System().scientific_search(
    adapter,
    {"max_qubits": 18},
    budget=ScientificBudget(time_limit_seconds=60, max_candidates=100),
)
print(result["decision"])  # INSUFFICIENT_EVIDENCE without the external gates
\`\`\`

The adapter's stability stage checks invariance under equivalent check-row/generator presentations. That is an algebraic consistency test, not physical-noise stability. The forward stage requires pre-registered frozen_noise_cases, with a code_type of CSS or STABILIZER, a matching noise model, same-n,k baseline parameters, a baseline logical-failure probability, and a named baseline reference. CSS cases use noise_model="css_iid_xz" with p_x and p_z; general stabilizer cases use noise_model="depolarizing" with p. Cases are compared only within the matching code type.

The replication stage is deliberately UNRESOLVED: QEC-X does not yet have a separate, independently implemented verifier/decoder to certify its own result. Consequently the shared runner cannot promote a code, even when mathematical adjudication and a supplied model-based forward comparison pass. A caller-supplied baseline or synthetic CI test is not a substitute for independent replication or physical experiments.


## Automated regression coverage

The QEC-X regression suite is included in the repository's scientific validation workflow. It covers CSS and general-stabilizer algebra, exact reference-code parameters, phase-consistency rejection, decoder budget abstention, idealized noise evaluation, and the shared NNPS discovery-runner integration. Passing these software tests does not establish a novel code or real-device performance.


## Advanced research extension

The optional advanced layer adds subsystem/gauge-code verification, sampled circuit-level Pauli-frame fault models, BP+OSD and graphlike MWPM reference decoders, finite-size statistical utilities, and hardware-resource screening. It also documents their strict limitations and non-promotion policy. See [QEC-X advanced research primitives](qec-x-advanced.md).


## Temporal subsystem circuit extension

The temporal layer includes repeated-round extraction circuits that are verified to measure their checks, circuit-derived detector models with logical observables, BP+OSD and exact-table decoding, scoring after an ideal final readout, a bare-qubit reference in every result, and a frozen same-n,k reference comparison. See [QEC-X temporal subsystem circuit loop](qec-x-temporal.md). Its first version did not measure its checks and was replaced on 7 December 2026 ([check_6bbdc0d.md](check_6bbdc0d.md)). Its leakage decoder and independent replication gates remain unresolved.
