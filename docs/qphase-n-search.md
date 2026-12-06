# QPhase-N bounded synthesis backend

The new `src/qphase_n_search.py` adds a variable-width proposer. It builds a reversible gate vocabulary over the qubits in the target support and performs breadth-first search over packed-state signatures for a finite set of examples. When a sample-matching circuit is found, the independent QPhase-N Z3 miter checks it over every packed state at the selected width.

A SAT result contributes a concrete counterexample and restarts search (CEGIS). Only UNSAT produces `status=proved`. Solver UNKNOWN, search-budget exhaustion, example-budget exhaustion, timeouts, and depth limits remain explicit unresolved outcomes.

## Scope and limitations

This is a bounded BFS research backend, not an unrestricted or polynomial-time synthesis engine. Search state growth is exponential in circuit depth and the finite-example signature space. The gate vocabulary is restricted to qubits touched by the target specification. The existing native `xe.c` / `voc_qphase.py` engine remains fixed-width; QPhase-N is a separate variable-width Python proposer with an independent formal referee.

The CI suite tests single- and two-gate synthesis, identity reduction, depth-budget and state-budget reporting, and the earlier 128-qubit semantics/referee tests. No comparative performance superiority over Qiskit or tket is claimed.
