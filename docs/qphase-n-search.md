# QPhase-N bounded synthesis backend

The new `src/qphase_n_search.py` adds a variable-width proposer. It builds a reversible gate vocabulary over the qubits in the target support and performs bidirectional breadth-first search over packed-state signatures for a finite set of examples. The forward frontier grows from the input examples; the reverse frontier grows from the target outputs using inverse gates. A meeting signature joins the two paths, reducing the depth each side must explore. When a sample-matching circuit is found, the independent QPhase-N Z3 miter checks it over every packed state at the selected width.

A SAT result contributes a concrete counterexample and restarts search (CEGIS). Only UNSAT produces `status=proved`. Solver UNKNOWN, search-budget exhaustion, example-budget exhaustion, timeouts, and depth limits remain explicit unresolved outcomes.

## Scope and limitations

This is a bounded BFS research backend, not an unrestricted or polynomial-time synthesis engine. Search state growth is exponential in circuit depth and the finite-example signature space. The gate vocabulary is restricted to qubits touched by the target specification. The existing native `xe.c` / `voc_qphase.py` engine remains fixed-width; QPhase-N is a separate variable-width Python proposer with an independent formal referee.

The CI suite tests single- and two-gate synthesis, bidirectional reconstruction across self-inverse and phase-inverse gates, identity reduction, depth-budget and state-budget reporting, and the earlier 128-qubit semantics/referee tests. No comparative performance superiority over Qiskit or tket is claimed.


## Bidirectional search details

For a configured maximum circuit depth `D`, the proposer searches forward to `floor(D/2)` and backward to `ceil(D/2)`. The backward vocabulary uses exact gate inverses (`T` and `Tdg` exchange; `X` and `CX` are self-inverse). A join reconstructs a candidate in forward execution order. The total visited-state budget is split across the two frontiers and enforced explicitly. This improves the depth exponent for suitable targets, but does not remove exponential state growth or guarantee a join within the configured budget.


## Canonical search pruning

The bidirectional frontier applies two semantics-preserving local reductions: adjacent inverse pairs are skipped, and adjacent commuting gates are kept in a deterministic key order. The commutation predicate is conservative and specific to the supported `X`, `CX`, `T`, and `Tdg` gates. Because successor legality depends on the preceding gate, frontier nodes retain both the packed-example signature and last-gate context; merging by signature alone would be unsound for this pruning rule. A test exhaustively checks every pair classified as commuting over the complete three-qubit packed-state domain. The independent full-width Z3 referee remains mandatory.


## Multi-proposer ensemble and shared adjudication

`src/qphase_n_ensemble.py` adds three candidate-generation paths: (1) deterministic algebraic rewriting (adjacent inverse cancellation and canonical ordering of commuting gates), (2) seeded stochastic local mutations (inverse-pair insertion/removal and commuting-neighbor swaps), and (3) the existing bidirectional BFS + CEGIS proposer. Candidate generation is not trusted as evidence of equivalence.

All unique candidates enter one shared adjudication loop using the full-domain QPhase-N Z3 bit-vector miter. The ensemble emits `status=proved` only for an UNSAT miter. SAT candidates are rejected; solver UNKNOWN and time-budget exhaustion remain unresolved. Candidate ranking uses gate count, a greedy per-qubit depth estimate, and proof time only after correctness has been established. Ranking is a search heuristic and does not influence the referee verdict.

The mutation proposer currently explores semantics-preserving local transformations of the supplied reference circuit; it is not an unconstrained circuit generator. The bounded BFS proposer supplies the broader bounded search. The ensemble is a first multi-proposer orchestration layer, not a claim of superiority to Qiskit/tket or a scalable global optimizer.


## Width and support scaling probe

`scripts/bench_qphase_n_scaling.py` measures widths 8, 16, 32, 64, and 128 in two distinct tracks. The sparse-support track holds the gate support to two qubits while increasing packed-register width; the wide-support track increases the active support and therefore the X/CX/T/Tdg vocabulary, under an intentionally restrictive depth and state budget. Every row records status, state count, elapsed time, support size, and whether a full Z3 UNSAT proof was obtained. An unresolved row is a measured budget/depth outcome, not a failed proof or a successful synthesis.

The script also reports whether Qiskit and pytket are installed. This is only an environment capability check; no apples-to-apples comparison is claimed. A meaningful comparator needs matching gate sets, optimization objectives, hardware constraints, and time budgets, followed by independent equivalence checks.


### Initial CI scaling observation (6 December 2026)

The first 10-case CI probe completed successfully. The fixed two-qubit-support circuit was formally proved at all tested register widths:

| Register width | Sparse-support wall time | Result |
|---:|---:|---|
| 8 | 0.0480 s | UNSAT proof |
| 16 | 0.0122 s | UNSAT proof |
| 32 | 0.0097 s | UNSAT proof |
| 64 | 0.0074 s | UNSAT proof |
| 128 | 0.0077 s | UNSAT proof |

These timings are a single hosted-runner observation, not a statistically controlled performance claim. The wide-support stress cases reached the depth bound at 8 and 16 qubits; at 32, 64, and 128 qubits they hit the configured 750-state half-frontier budget. This demonstrates the expected support/vocabulary pressure, not a hard scalability limit.

The CI runner did not have Qiskit or pytket installed, so the artifact records both comparators as unavailable. No comparison result or superiority claim is made. A controlled comparison remains a separate task requiring those toolchains and matching synthesis settings.


## Resource-constrained synthesis and honest optimality

The production-facing multi-proposer API now uses QuantumResourceBudget. Its default maximum is 61 allocated qubits, so a 62-qubit request returns resource-budget-exceeded before search. This is a hard width cap on this entry point; the lower-level QPhase-N semantics and referee remain variable-width for research and scaling tests.

Resource estimates include allocated qubits (not merely touched qubits), declared ancillas, active support, total gates, CX count, T-count, a greedy per-qubit depth estimate, and a T-layer estimate. Optional budget fields constrain total gates, two-qubit gates, depth, T-depth, and ancillas. Ancillas must be declared explicitly; the estimator does not infer that an idle wire is safe to reuse or discard.

The ensemble supports four lexicographic objectives:
- balanced: two-qubit gates, depth, T-depth, T-count, then total gates;
- gate_count: total gates first;
- depth: estimated depth first;
- fault_tolerant: T-count and T-depth first.

Candidates that exceed resource limits are excluded before Z3 adjudication. Candidates that do pass are still only called proved when the full-domain equivalence miter is UNSAT. The returned optimality field is deliberately best-known-not-proven-optimal: the current proposer set and bounded BFS are not exhaustive over all circuits and all possible gate decompositions. Proof of equivalence is not proof of optimality.

The current depth and T-depth are estimates for this restricted abstract gate model. They do not include device topology, routing, inserted SWAPs, calibration data, gate error rates, measurement latency, scheduling constraints, or error-correction overhead. Hardware-aware efficiency requires those costs to be supplied by a future backend adapter.


### Processor-connectivity-aware cost estimates

When QuantumResourceBudget includes an undirected coupling_map, the estimator checks whether each CX can be routed. For a non-adjacent CX it estimates a conservative route-and-restore sequence: move one endpoint along a shortest path using SWAPs, apply the CX, then restore the original logical-to-physical placement. It counts each SWAP as three CX-equivalent two-qubit gates. Balanced and fault-tolerant ranking use this routed two-qubit estimate when available. Budgets may constrain max_routing_swaps and max_routed_two_qubit_gates; disconnected interactions are rejected before adjudication.

This is a deliberately conservative per-gate estimate, not a full router. It assumes undirected connectivity, restores the mapping after each CX, and does not model gate direction, calibrated error rates, pulse durations, crosstalk, measurement/reset, or global layout optimisation. Hardware-specific output must therefore be validated by a real transpiler and device model before deployment.


### Active-wire compaction

The resource report lists active qubit indices and an original-to-compact wire map. The helper compact_active_subcircuit returns the circuit restricted to touched wires plus an explicit pass_through_qubits list. This permits an embedding or downstream compiler to compact a local subcircuit without silently discarding untouched logical wires. It does not prove that the entire algorithm can run on fewer physical qubits: if the full input state or downstream outputs require those pass-through wires to remain resident, those logical qubits are still required.

Example:

```python
from qphase_n_ensemble import synthesize_ensemble

result = synthesize_ensemble(
    [("cx", (0, 2)), ("t", (2,))],
    n_qubits=3,
    resource_budget={
        "max_qubits": 61,
        "coupling_map": [(0, 1), (1, 2)],
        "max_routing_swaps": 2,
        "max_routed_two_qubit_gates": 7,
    },
    objective="balanced",
)
```


Install the quantum extra to obtain the independent SMT proof dependency:

```bash
python -m pip install -e ".[quantum]"
```
