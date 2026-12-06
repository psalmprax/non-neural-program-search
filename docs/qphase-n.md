# QPhase-N: variable-width circuit semantics and referee

## What is new

The new src/qphase_n.py module adds a variable-width packed representation. For an n-qubit register, a state is an integer of width n+3: bits 0 through n-1 are the computational basis word and the next three bits are the phase exponent modulo eight.

The reference semantics support X, controlled-X, T and T-dagger. Python arbitrary-precision integers represent states, and Z3 bit-vector miters are constructed at width n+3. UNSAT proves equivalence for every packed state at that width; SAT returns a counterexample; UNKNOWN remains unresolved.

## Boundary with the existing NNPS engine

This is not yet a variable-width NNPS synthesizer. The current xe.c engine and voc_qphase.py adapter remain a fixed three-qubit / 64-bit search vocabulary. QPhase-N separates scalable semantics and adjudication from that fixed-width proposer instead of pretending the existing C ABI supports arbitrary-width values.

## Validation

Tests cover register widths 1, 2, 3, 8, 16, 32, 64 and 128; boundary-qubit addressing; random 500-gate circuits and inverse replay; invalid gate rejection; and formal equivalence / counterexample checks at widths up to 131 bits.

These are semantic and referee tests, not performance claims about scalable synthesis. The next step is a variable-width proposer representation and search backend, followed by matched benchmarks against established circuit optimizers.
