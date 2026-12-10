# UMSD-STRUCT-009 — Exact polyhedral equivalence with rational counterexamples

**Status:** implemented and merged as PR #26; Core passed all 30 steps and QPhase passed all 17 steps.  
**Date:** 10 December 2026  
**Module:** `src/umsd/polyhedral_equivalence.py`

## Objective

Provide an exact, independent set-equivalence referee for the linear-domain fragment. Unlike STRUCT-006's atom matcher, this method can recognize equivalent domains with redundant or differently combined constraints. Unlike STRUCT-007, it does not require the caller to supply Farkas multipliers. When domains differ, it returns an exact rational state witnessing the failed inclusion.

## Mathematical contract

The source and target coordinates are linked by the supplied invertible rational map

[
x=Ay.
]

STRUCT-003 must first verify the polynomial vector-field identity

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
- If the cumulative row-generation budget is exhausted, the inclusion is unresolved.

Inclusion is proven only after every strict complement has been proved infeasible. Polyhedral equality requires both inclusion directions.

## Strict Fourier–Motzkin handling

Rows carry a strict/non-strict flag. When an upper and lower bound are combined to eliminate a variable, the resulting row is strict if either input row is strict. Constant contradictions are detected exactly. Variable elimination order is chosen by the smallest positive/negative pair product to control intermediate growth.

Back-substitution reconstructs a rational point from the saved pre-elimination systems. Every proposed point is checked again against the original exact feasibility rows before it is returned.

## Statuses

- `POLYHEDRA_EQUIVALENT`: all strict complements were proved infeasible in both directions. This includes the case where both represented domains are empty.
- `POLYHEDRA_NOT_EQUIVALENT`: at least one exact rational counterexample was found.
- `UNRESOLVED_ELIMINATION_BUDGET`: the cumulative generated-row budget was exhausted before both inclusion directions were decided.
- `DYNAMICAL_MAP_NOT_VERIFIED`: STRUCT-003 did not establish the supplied dynamical map, so domain comparison was not attempted.

The result records each inclusion direction separately and carries counterexample point, direction, violated row, and checks that the point satisfies the source/target domains as appropriate.

## Scope and limits

This is exact for finite conjunctions of rational non-strict affine half-spaces and affine equalities under a supplied invertible rational linear map. It handles redundant constraints, linear combinations of inequalities, different row decompositions, and empty domains.

It does not support strict constraints as domain inputs, disjunctions, nonlinear or semialgebraic constraints, integer/lattice domains, nonlinear coordinate transformations, or time rescaling. Strict inequalities appear internally only as counterexample complements. Fourier–Motzkin can grow exponentially; the cumulative row budget therefore remains explicit and exhaustion is unresolved.

The method is a separate exact referee, not a floating-point LP result. STRUCT-007 Farkas certificates remain valuable as compact proof objects; STRUCT-009 supplies an independent decision route and rational counterexamples for the same bounded fragment.

## Tests

Synthetic tests cover unequal intervals with an exact counterexample, sign-flip mismatches in both directions, redundant triangle constraints, differently represented empty domains, empty versus nonempty domains, affine equalities, variable-order normalization, closed-boundary strictness, elimination-budget abstention, and failed dynamics gating.


## Independent cross-checks

The STRUCT-009 implementation is tested against two separate references:

1. The test-only Fourier–Motzkin oracle introduced with STRUCT-006. It decides equality by bidirectional implication and strict complements, without using the production witness-reconstruction or variable-order heuristic.
2. The STRUCT-007/008 exact Farkas route. For nonempty equivalent polyhedra, deterministic seeded cases add constraints that are known nonnegative combinations of source rows. The bounded proposer must find certificates and the independent Farkas verifier must accept them.

The regression set uses a fixed random seed to generate small rational two-dimensional domains, adds exact conic-combination redundancies, and compares all three verdicts. Negative mutations tighten a destination bound and require a rational point strictly beyond the mutated boundary while still satisfying the source domain. Additional fixtures recheck two-dimensional witnesses against the original domains and compare differently represented empty polyhedra.

These are deterministic synthetic algebraic tests. They do not measure scientific-domain transfer, establish physical validity of metadata, or generalize the supported linear H-representation to nonlinear or integer domains.


## Adversarial growth and independent witness checking

The stress suite added after PR #28 exercises the exact engine on 192-bit integer coefficients with balanced positive/negative row signs, which create large Fourier–Motzkin pair products. A deliberately smaller cumulative row budget must return `UNRESOLVED_ELIMINATION_BUDGET` without manufacturing an equivalence or inequality verdict. A separate exact checker then evaluates the original `LinearConstraintSet` atoms directly, rather than calling STRUCT-009 row construction, to recheck a counterexample after a nontrivial rational coordinate map and reordered variable declarations. A final large-denominator mutation checks that the reconstructed rational witness is strictly beyond the altered boundary and still satisfies the original wider source interval.

This is adversarial software verification, not a proof of practical scalability for high-dimensional polyhedra. Fourier–Motzkin remains worst-case exponential; the declared row budget is an essential safety boundary rather than a performance detail.

## Next gate

Completed the first deterministic validation layer in PR #28: compare seeded small rational polyhedra against the independent STRUCT-006 test oracle and the STRUCT-007/008 Farkas path; mutate destination bounds to test strict-complement orientation; and recheck rational witnesses against original domain constraints. Remaining before transfer: add a frozen, human-reviewed cross-domain fixture set, then run it through the exact dynamical, semantic, polyhedral and independent witness gates. The coefficient-growth and direct witness-rechecking stress cases are implemented on branch `research/umsd-015-polyhedral-stress`; their CI result is pending. Do not treat synthetic algebraic cross-checks as physical-transfer evidence.
