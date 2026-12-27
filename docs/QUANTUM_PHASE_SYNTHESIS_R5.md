# SCIENTIA-X R5: discover a reversible algebraic circuit from phase constraints

## Problem and domain

Input: only the complete function p:{0,1}^n→Z/8, for 1≤n≤8.
Synthesize an exact diagonal unitary U|x> = ζ8^p(x)|x>.
The source need not reveal its generating circuit, coordinate system or
parity features. Output uses P8(q,k), CX, CZ and CCZ plus an explicit
global phase exponent. The global exponent is part of the mathematical
unitary and must not be silently omitted when embedding a controlled
version. No ancilla is introduced.

This is a finite diagonal Clifford+T phase hierarchy, not arbitrary
unitary synthesis: after Boolean Möbius differences, degree≤1 terms
admit any coefficient, degree2 require even coefficients, degree3
require coefficient4, all higher terms vanish. Unsupported tables reject.

## First-principles construction

The Boolean product basis has a unit-triangular evaluation matrix on
subset masks. Successive finite differences invert it over Z/8 and
uniquely recover c_S such that p(x)=Σ c_S ∏ x_j. This provides a direct
monomial circuit baseline; controlled-S terms reduce via
2xy=x+y−(x XOR y), allowing two CX gates and three P8 rotations.
A degree3 coefficient4 is a native CCZ.

The discovery search has two complementary representations:

1. **Reversible coordinate chart.** A CX changes one row of an invertible
   GF2 coordinate basis. Substitute x_b = y_b XOR y_a =
   y_b+y_a−2y_a*y_b directly into each affected monomial, reducing
   squarefree Boolean products modulo8. A bounded beam explores at most
   candidate_budget distinct charts and favors small transformed phase
   networks while allowing temporarily unprofitable changes. Each chart
   yields a real reversible CNOT network, exact diagonal polynomial
   operations, and reversed coordinate network. There are no
   family labels or manually supplied hidden coordinates.
2. **Reusable parity features.** For a nonempty variable subset S,
   2^(|S|-1)∏ x_j = Σ_{∅≠T⊆S}(-1)^(|T|+1) XOR_{j∈T}x_j.
   Extract, combine and cancel parity coefficients modulo8. Instead of
   separately computing and uncomputing each parity, maintain the actual
   wire-coordinate matrix. Express each required parity in that matrix,
   choose a minimum-XOR-distance feature, and emit other required
   intermediate parities as the wire changes. Restore the original
   wire basis by the shorter of the reverse history and Gaussian row
   elimination. A conventional independent compute-rotate-uncompute
   parity synthesis is a second baseline.

Candidates are ranked by native gate count, CNOT-equivalent entangler
proxy, logical dependency depth, and T proxy (in that order). Logical
CCZ counts as one native gate but six CNOT-equivalent and seven T-proxy
units; these are transparent logical cost proxies, not physical hardware
resources. The direct/independent parity baseline remains an admitted
candidate. This objective does **not** guarantee non-regression for
every resource; users prioritizing connectivity or entangling cost must
use an appropriate cost model rather than blindly select native count.

Every returned candidate is independently checked on all 2^n basis
states, both reversible output label and exact phase exponent, including
the global scalar. Equality on basis vectors establishes full diagonal
unitary equality, including arbitrary superpositions. The exhaustive
certificate is feasible only because width is deliberately bounded.
R4's exact character-sum simulator separately checks the generated circuit
on a uniform superposition, comparing every Z[ζ8] amplitude coefficient.

## Generated held-out panel

45 tables, n3–7, seed384927; source generator coordinates excluded from
the synthesizer. Search beam12, max depth4, 700 candidate cap.
4,464 exact R4 raw coefficient comparisons (baseline and chosen both).
All 45 exhaustive certificates pass; five unsupported tables reject.

| Family | Strict gate wins | Native gates direct→chosen | Depth sum | Entangler proxy sum | T proxy sum |
|---|---:|---:|---:|---:|---:|
| Hidden parities | 14/15 | 670→366 | 482→231 | 766→407 | 949→380 |
| Nonlinear hidden charts | 13/15 | 481→242 | 334→172 | 588→385 | 716→371 |
| Native direct controls | 0/15 | 30→30 | 22→22 | 90→90 | 105→105 |

Total native gates 1181→638 (46.0% reduction). 27 strict wins, all other
cases tied. No individual depth regressions; four individual entangler
proxy regressions. All widths/ancilla equal, so there is no claimed qubit
count improvement. Selected methods: XOR coordinate 27, direct 17, shared
parity 1. Independent parity baseline is generally weaker on these cases
(968, 837, 263 gates respectively); its presence is not a claim of
superiority over mature circuit optimization toolkits. Median synthesis
search time 12.6–54.9 ms per family on this host. All resource counts
refer to emitted logical gates, not physical execution or noise.

## Reproduction

Source SHA256:
8814d6414a301d83b9068081257eb3078ef4a25eedf627c1c0bfbc31a3deb275

```sh
PYTHONPATH=src python -m unittest discover -s tests -p test_quantum_phase_synthesis.py
PYTHONPATH=src python scripts/quantum_phase_synthesis_benchmark.py results/quantum-phase-synthesis/r5-panel.json
PYTHONPATH=src python scripts/quantum_phase_synthesis_cli.py results/quantum-phase-synthesis/r5-cli-input.json
```

The receipt includes every source table, candidate gates, costs and
certificate hashes. The CLI writes an entire exact response only after
validation. Independent blind-fixture results live in the cross-repo
checkpoint. This is a useful exact architecture-discovery primitive for
diagonal circuits, not a proof of novelty, global minimum, physical
fault tolerance, or general quantum advantage.
