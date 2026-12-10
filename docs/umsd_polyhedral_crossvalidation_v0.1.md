# UMSD-STRUCT-010 — Differential validation of polyhedral referees

**Status:** validation prototype; PR validation required.  
**Date:** 10 December 2026  
**Test module:** `src/test_umsd_polyhedral_crossvalidation.py`

## Objective

Test STRUCT-009 against two different exact reasoning paths before promoting its bounded polyhedral verdicts into downstream UMSD experiments:

1. a separate test-only Fourier–Motzkin implementation from STRUCT-006 validation;
2. the exact Farkas-certificate verifier from STRUCT-007, which uses a different mathematical proof object.

The objective is not to introduce a third solver. It is to test agreement, witness validity, and fail-closed behavior.

## Differential fixtures

The test module uses a fixed random seed, `20261210`, to generate 40 small rational polyhedral pairs in dimensions one through three. Inputs use exact integer coefficients and bounds, including both inequalities and equalities. The same fixtures are passed to:

- STRUCT-009's exact inclusion/counterexample referee;
- the independent test-only Fourier–Motzkin feasibility oracle, which decides equality by bidirectional set inclusion.

For every fixture, the two equality decisions must agree. When STRUCT-009 reports inequality, its rational counterexample is checked again against both original domains and the violated inequality.

The fixed seed and bounded dimensions make the suite deterministic and reproducible. It is a regression sample, not a statistical proof of general solver correctness.

## Cross-check with Farkas certificates

A separate nonempty two-dimensional triangle fixture contains redundant target inequalities. Explicit rational Farkas multipliers prove both inclusion directions under STRUCT-007. STRUCT-009 must independently return polyhedral equivalence for the same pair.

A mutated interval fixture must be classified as unequal by both the reference oracle and STRUCT-009, with STRUCT-009 returning a rational state beyond the target interval boundary.

## What this gate establishes

A pass establishes that, for these fixed fixtures:
- STRUCT-009 agrees with the independent exact reference implementation;
- each generated counterexample satisfies the domain it claims to inhabit and violates the reported opposite-side row;
- a positive Farkas proof and the Fourier–Motzkin inclusion referee agree on a nontrivial redundant-constraint example.

It does not prove that the implementation is bug-free for all dimensions, constraint counts, or coefficient magnitudes. It does not replace formal verification of the FME and back-substitution procedures.

## Next gate

Add mutation-based tests for elimination signs, strictness propagation, variable-order back-substitution and resource accounting. Then add frozen scientific-model fixtures with independently reviewed units, semantics and admissible domains before considering any cross-domain transfer benchmark.
