# Historical polyhedral cross-validation preservation

Source: `research/umsd-014-polyhedral-crossvalidation`, exact original
tip `93c3e9b80f756e9bd3781aa33fa427f855bbcaff` (10 December 2026).
The historical branch is not a wholesale merge target. Its 40-case
deterministic mixed equality/inequality test differs from the current
12-case two-dimensional conic redundancy cross-check. Preserve it as a
separate test, including the hand-written Farkas proof and strict mutated
interval fixture, without restoring obsolete production code.

The earlier oracle helper used a separate Fourier–Motzkin implementation.
The current helper constructs exact Z3 linear real arithmetic formulas;
the restored test now checks both satisfiability directions with Z3,
explicitly refusing an unknown oracle result. It retains seed 20261210,
dimensions one through three, integer rows, equality and inequality
atoms, the 40 original generated pairs, and exact rational witness
re-evaluation. Its positive Farkas triangle and negative interval
controls are retained. The test is explicitly included in core CI.

These are synthetic regression checks, not formal verification of
general solver correctness, independent human review, empirical
scientific transfer, or a claim that the tests have already passed.
Exact-head CI is required. The original source SHA and branch register
preserve provenance; do not restore obsolete workflows or arithmetic
limits.
