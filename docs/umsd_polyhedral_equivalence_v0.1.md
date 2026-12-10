# UMSD-STRUCT-009 — Exact polyhedral equivalence with rational counterexamples

**Status:** exact polyhedral core merged as PR #26; deterministic validation merged as PR #28; polyhedral coefficient guard merged as PR #31. The current STRUCT-003 hardening also bounds the prerequisite dynamical conjugacy calculation and propagates its unresolved status.  
**Date:** 10 December 2026  
**Module:** `src/umsd/polyhedral_equivalence.py`

## Objective

Provide the canonical exact set-equivalence referee for the linear-domain fragment. The STRUCT-006 API is now a compatibility façade over this engine, so both public entry points share one verdict and one rational-counterexample implementation. Unlike STRUCT-007, this decision route does not require the caller to supply Farkas multipliers. When domains differ, it returns an exact rational state witnessing the failed inclusion.

## Mathematical contract

The source and target coordinates are linked by the supplied invertible rational map

[
x=Ay.
]

STRUCT-003 must first verify the polynomial vector-field identity. That prerequisite now also applies the same configurable rational bit ceiling to its matrix-rank and polynomial-expansion arithmetic; a coefficient-budget exhaustion there is propagated as unresolved rather than reported as a failed map.


[
F(Ay)=AG(y).
]

Source constraints are substituted into target coordinates. Equalities are expanded into pairs of non-strict inequalities. All coefficients and witnesses are exact rationals.

To check whether (Psubseteq Q), consider each destination row

[
c^Ty\leq d.
]

A violation is the strict complement

[
-c^Ty<-d.
]

The referee runs exact Fourier–Motzkin elimination on the source constraints plus that strict complement:

- If feasible, exact back-substitution returns a rational point in (P) that violates this row of (Q).
- If infeasible, this row has no counterexample in (P).
- If the cumulative row-generation budget or exact coefficient-bit budget is exhausted, the inclusion is unresolved.

Inclusion is proven only after every strict complement has been proved infeasible. Polyhedral equality requires both inclusion directions.

## Strict Fourier–Motzkin handling

Rows carry a strict/non-strict flag. When an upper and lower bound are combined to eliminate a variable, the resulting row is strict if either input row is strict. Constant contradictions are detected exactly. Variable elimination order is chosen by the smallest positive/negative pair product to control intermediate growth.

Back-substitution reconstructs a rational point from the saved pre-elimination systems. Every proposed point is checked again against the original exact feasibility rows before it is returned.

## Statuses

- `POLYHEDRA_EQUIVALENT`: all strict complements were proved infeasible in both directions. This includes the case where both represented domains are empty.
- `POLYHEDRA_NOT_EQUIVALENT`: at least one exact rational counterexample was found.
- `UNRESOLVED_ELIMINATION_BUDGET`: the cumulative generated-row budget was exhausted before both inclusion directions were decided.
- `UNRESOLVED_COEFFICIENT_BUDGET`: an exact input, STRUCT-003 rank/substitution intermediate, transformed domain coefficient, elimination intermediate, normalized row, or reconstructed witness exceeded the declared rational bit ceiling. No domain verdict is produced.
- `UNRESOLVED_DYNAMICAL_BUDGET`: STRUCT-003 exceeded its distinct polynomial-term budget before domain adjudication; no polyhedral verdict is produced.
- `DYNAMICAL_MAP_NOT_VERIFIED`: STRUCT-003 did not establish the supplied dynamical map, so domain comparison was not attempted.

The result records each inclusion direction separately and carries counterexample point, direction, violated row, and checks that the point satisfies the source/target domains as appropriate.

## Scope and limits

This is exact for finite conjunctions of rational non-strict affine half-spaces and affine equalities under a supplied invertible rational linear map. It handles redundant constraints, linear combinations of inequalities, different row decompositions, and empty domains.

It does not support strict constraints as domain inputs, disjunctions, nonlinear or semialgebraic constraints, integer/lattice domains, nonlinear coordinate transformations, or time rescaling. Strict inequalities appear internally only as counterexample complements. Fourier–Motzkin can grow exponentially in row count and can also create large exact numerators/denominators. The cumulative row budget and coefficient-bit budget therefore remain explicit. The coefficient budget defaults to `max_coefficient_bits=16384`; bit length is the maximum of the absolute numerator bit length and denominator bit length of each rational. The same value is passed into STRUCT-003, where it is checked on vector-field coefficients, the supplied transformation, matrix-rank arithmetic, polynomial substitution and residuals. STRUCT-009 then continues the same ceiling across domain inputs, transformed rows, every elimination product/sum, normalized rows, back-substitution arithmetic and final witness re-evaluation. Exceeding the ceiling returns `UNRESOLVED_COEFFICIENT_BUDGET`; it never becomes a negative or positive equivalence verdict. The result reports the configured ceiling and largest observed rational bit length.

The method is an exact decision procedure, not a floating-point LP result. STRUCT-007 Farkas certificates remain valuable as compact independently checkable proof objects; STRUCT-009 supplies a decision route and rational counterexamples for the same bounded fragment. STRUCT-006 delegates to STRUCT-009 rather than maintaining a second implementation.

## Tests

Synthetic tests cover unequal intervals with an exact counterexample, sign-flip mismatches in both directions, redundant triangle constraints, differently represented empty domains, empty versus nonempty domains, affine equalities, variable-order normalization, closed-boundary strictness, row-budget abstention, oversized input rational abstention, numerator and denominator growth created inside elimination, exact bit-budget validation, and failed dynamics gating.


## Independent cross-checks

The STRUCT-009 implementation is tested against two separate references:

1. The test-only Z3 exact linear-real-arithmetic oracle introduced with STRUCT-006. It decides equality by satisfiability of each domain conjoined with the negation of the other, without using the production Fourier–Motzkin elimination or witness-reconstruction implementation.
2. The STRUCT-007/008 exact Farkas route. For nonempty equivalent polyhedra, deterministic seeded cases add constraints that are known nonnegative combinations of source rows. The bounded proposer must find certificates and the independent Farkas verifier must accept them.

The regression set uses a fixed random seed to generate small rational two-dimensional domains, adds exact conic-combination redundancies, and compares all three verdicts. Negative mutations tighten a destination bound and require a rational point strictly beyond the mutated boundary while still satisfying the source domain. Additional fixtures recheck two-dimensional witnesses against the original domains and compare differently represented empty polyhedra.

These are deterministic synthetic algebraic tests. They do not measure scientific-domain transfer, establish physical validity of metadata, or generalize the supported linear H-representation to nonlinear or integer domains.

## Next gate

Completed the first deterministic validation layer in PR #28: compare seeded small rational polyhedra against the independent STRUCT-006 test oracle and the STRUCT-007/008 Farkas path; mutate destination bounds to test strict-complement orientation; and recheck rational witnesses against original domain constraints. Remaining before transfer: add a frozen, human-reviewed cross-domain fixture set and continue adversarial witness-reconstruction testing across higher-dimensional and ill-conditioned rational systems. Do not treat synthetic algebraic cross-checks as physical-transfer evidence.
