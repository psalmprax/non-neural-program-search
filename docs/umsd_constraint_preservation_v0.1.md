# UMSD-STRUCT-006 — Transformation-aware linear constraint preservation

**Status:** implemented and merged as PR #22; Core and QPhase CI passed.  
**Date:** 10 December 2026  
**Module:** `src/umsd/constraint_preservation.py`

## Objective

Close a specific gap in STRUCT-005. Matching opaque constraint or admissible-state tags does not prove that the coordinate transformation preserves the represented state domain. For example, a sign flip maps a nonnegative half-line to a nonpositive half-line even when two envelopes carry identical labels.

STRUCT-006 checks an explicit, exact fragment of state-domain semantics under the same coordinate map used by STRUCT-003.

## Mathematical contract

Let source coordinates be (x), target coordinates be (y), and let the supplied invertible rational map be

[
x=Ay.
]

The source domain is a finite conjunction of affine constraints over (x); the target domain is a finite conjunction over (y). Preservation requires the source conjunction after substitution (x=Ay) to match the target conjunction.

Supported atoms are:

- non-strict affine half-spaces (c^Tz\leq b), represented by relation `LE`;
- affine equalities (c^Tz=b), represented by relation `EQ`.

All coefficients and bounds are exact integers or rational fractions. A greater-than constraint must be multiplied by (-1) by the caller before it is represented.

For a source inequality,

[
c^Tx\leq b
quad\Longrightarrowquad
(A^Tc)^Ty\leq b.
]

The same substitution applies to equalities.

## Independent adjudication sequence

1. Run the STRUCT-003 exact polynomial-vector-field conjugacy verifier and require (F(Ay)=AG(y)).
2. Validate that the source and target constraint variable names exactly cover their respective vector-field variables.
3. Substitute the same verified (A) into each source constraint.
4. Normalize scalar-equivalent atoms:
   - inequalities may be divided only by a positive rational, preserving orientation;
   - equalities may be divided by any nonzero rational, because multiplying an equality by a negative number does not change its solution set.
5. Compare the resulting finite sets of normalized atoms exactly.

A positive result is a sound certificate that the two represented conjunctions are identical under the supplied map. It is not a heuristic score.

## Statuses

- `CONSTRAINT_DOMAIN_PRESERVED`: exact dynamics passed and both normalized atom sets match.
- `CONSTRAINT_DOMAIN_NOT_PRESERVED`: exact dynamics passed but the transformed source atom set differs from the target atom set.
- `DYNAMICAL_MAP_NOT_VERIFIED`: STRUCT-003 did not produce an exact positive result; domain preservation is not adjudicated.

The result includes the exact dynamical referee output and unmatched atoms on both sides. A complete negative result applies to this atom-matching certificate, not to every possible mathematical representation of the same domain.

## Deliberate incompleteness

STRUCT-006 is deliberately narrower than general polyhedral equivalence. It does not derive one constraint from combinations of others, remove implied/redundant constraints, or use Farkas certificates. Consequently, logically equivalent domains with different decompositions may be reported as not preserved. This is a conservative false-negative risk, not permission to promote an unchecked match.

It does not support strict inequalities, disjunctions, nonlinear or semialgebraic constraints, state-dependent boundary conditions, manifolds, hybrid guards, stochastic support, or transformations outside the supplied invertible rational linear map.

The check assumes the caller's constraints describe the intended domain. It does not validate scientific completeness or truth of the model. Equal STRUCT-005 opaque tags remain provenance/context metadata; they are not a substitute for this explicit set check.

## Tests

The synthetic suite covers positive coordinate scaling, sign-flip rejection and acceptance under the correctly transformed target domain, affine equality scaling, variable-order normalization, unconstrained domains, failed dynamics gating, exact input validation, and duplicate scaled atoms.

These tests validate the implementation contract only. They are not empirical evidence of cross-domain transfer or a claim of general constraint-solving completeness.


## Independent exact validation oracle

The test-only module `src/test_umsd_constraint_preservation_oracle.py` implements a separate exact Fourier–Motzkin feasibility checker (added in PR #23; Core CI passed). It decides polyhedron equality by checking both set inclusions; each inclusion is tested by adding the strict complement of each target half-space and checking exact rational feasibility. Equality atoms are represented as paired non-strict inequalities. The oracle does not import the production canonicalization or atom-matching helpers.

The cross-check covers scaled half-spaces, sign-flip orientation, equalities, distinct intervals, redundant constraints, and differently described empty domains. The redundant-atom and empty-domain cases are expected to show a deliberate conservative rejection by STRUCT-006 while the independent oracle confirms the sets are equal. The oracle is for small regression fixtures only and has a finite row-generation guard; it is not exposed as a production solver.

## Next gate

Add independently reviewed, frozen domain fixtures and compare against a small independent exact polyhedral checker. Only after that should the project consider broader polyhedral equivalence, nonlinear admissible sets, or a full parameter/forcing/boundary-condition transformation contract.
