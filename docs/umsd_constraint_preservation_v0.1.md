# UMSD-STRUCT-006 — Transformation-aware linear constraint preservation

**Status:** STRUCT-006 baseline merged as PR #22; compatibility API alignment with STRUCT-009 proposed in PR #30.  
**Date:** 10 December 2026  
**Module:** `src/umsd/constraint_preservation.py`

## Objective

Close a specific gap in STRUCT-005. Matching opaque constraint or admissible-state tags does not prove that the coordinate transformation preserves the represented state domain. For example, a sign flip maps a nonnegative half-line to a nonpositive half-line even when two envelopes carry identical labels.

STRUCT-006 checks an explicit, exact fragment of state-domain semantics under the same coordinate map used by STRUCT-003. The initial PR #22 implementation used normalized atom-set matching. STRUCT-009 (PR #26) subsequently added the authoritative exact bidirectional polyhedral referee with rational counterexamples. PR #30 makes this earlier STRUCT-006 API delegate to STRUCT-009 so the two public entry points cannot issue contradictory verdicts.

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
5. Convert every inequality to a rational half-space; convert each equality to its two opposing non-strict half-spaces.
6. Prove each target half-space from the transformed source conjunction, and each transformed source half-space from the target conjunction. An implication is checked by testing whether the premise plus the strict complement of the consequence is feasible.
7. Use exact rational Fourier–Motzkin elimination for feasibility. Eliminate a variable by combining every positive-coefficient row with every negative-coefficient row using positive multipliers. Strictness propagates if either combined row is strict. Constant contradictions reject feasibility.

A positive result proves both inclusions and therefore equality of the represented rational polyhedra. Redundant constraints and different descriptions of the empty set can now pass. The original normalized atom arrays remain diagnostics only; their differences do not determine the verdict.

## Statuses

- `CONSTRAINT_DOMAIN_PRESERVED`: exact dynamics passed and both normalized atom sets match.
- `CONSTRAINT_DOMAIN_NOT_PRESERVED`: exact dynamics passed, and an exact strict-complement feasibility check proved that at least one set inclusion fails.
- `CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET`: the exact dynamics passed, but the polyhedral decision exceeded its generated-row or elimination-pair budget. No domain verdict is produced.
- `DYNAMICAL_MAP_NOT_VERIFIED`: STRUCT-003 did not produce an exact positive result; domain preservation is not adjudicated.

The STRUCT-006 compatibility result includes the canonical STRUCT-009 result, exact dynamical referee output, syntactic atom diagnostics, rational counterexample-derived failed inclusions, and generated-row count. The `unmatched_*` arrays are syntactic diagnostics only and never determine the verdict.

## Deliberate incompleteness

STRUCT-006 is exact for its declared representation when the algorithm completes: finite conjunctions of rational non-strict affine half-spaces and affine equalities under a supplied invertible rational linear map. It can derive implications among constraints through elimination, so redundant inequalities and different descriptions of the same domain are not automatic false negatives.

Fourier–Motzkin elimination can grow exponentially. The implementation therefore has explicit `max_generated_rows` and `max_elimination_pairs` budgets. Exceeding either returns `CONSTRAINT_DOMAIN_UNRESOLVED_BUDGET`, not a negative result. This is an exact decision procedure within the declared linear fragment when it completes, not a practical guarantee for high-dimensional or densely constrained models.

It does not support strict inequalities as input constraints, disjunctions as input-domain syntax, nonlinear or semialgebraic constraints, state-dependent boundary conditions, manifolds, hybrid guards, stochastic support, or transformations outside the supplied invertible rational linear map.

The check assumes the caller's constraints describe the intended domain. It does not validate scientific completeness or truth of the model. Equal STRUCT-005 opaque tags remain provenance/context metadata; they are not a substitute for this explicit set check.

## Tests

The synthetic suite covers positive coordinate scaling, sign-flip rejection and acceptance under the correctly transformed target domain, affine equality scaling, variable-order normalization, unconstrained domains, failed dynamics gating, exact input validation, and duplicate scaled atoms.

These tests validate the implementation contract only. They are not empirical evidence of cross-domain transfer or a claim of general constraint-solving completeness.


## Independent exact validation oracle

The test-only module `src/test_umsd_constraint_preservation_oracle.py` uses Z3 exact linear real arithmetic as an independent decision oracle. It checks both set inclusions by testing satisfiability of each domain conjoined with the negation of the other. Rational constants are encoded as exact rational `RealVal` terms. It does not call production Fourier–Motzkin helpers, witness reconstruction, canonicalization, or atom matching. Compatibility helpers `_domain_rows` and `_polyhedra_equal` are also retained for the STRUCT-009 randomized cross-check suite.

The cross-check covers scaled half-spaces, sign-flip orientation, equalities, distinct intervals, redundant constraints, differently described empty domains, and a two-dimensional triangle whose redundant facets follow from combinations of other inequalities. STRUCT-009 is the canonical production decision engine; the STRUCT-006 API is a compatibility façade. Z3 remains test-only and is not a runtime dependency of the production UMSD API.

## Next gate

Next, validate transformation laws for parameters, forcing functions and boundary/initial conditions. Those are distinct objects and cannot be inferred from state-domain preservation. Only after those checks should UMSD consider nonlinear admissible sets or preregistered cross-domain transfer.
