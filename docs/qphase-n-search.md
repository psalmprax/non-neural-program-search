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
