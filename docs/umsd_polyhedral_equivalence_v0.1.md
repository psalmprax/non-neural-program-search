# UMSD-STRUCT-009 — Exact polyhedral equivalence with rational counterexamples

**Status:** implementation prototype; PR validation required.  
**Date:** 10 December 2026  
**Module:** \`src/umsd/polyhedral_equivalence.py\`

## Objective

Provide an exact, independent set-equivalence referee for the linear-domain fragment. Unlike STRUCT-006's atom matcher, this method can recognize equivalent domains with redundant or differently combined constraints. Unlike STRUCT-007, it does not require the caller to supply Farkas multipliers. When domains differ, it returns an exact rational state witnessing the failed inclusion.

## Mathematical contract

The source and target coordinates are linked by the supplied invertible rational map

\[
x=Ay.
\]

STRUCT-003 must first verify the polynomial vector-field identity

\[
F(Ay)=AG(y).
\]

Source constraints are substituted into target coordinates. Equalities are expanded into pairs of non-strict inequalities. All coefficients and witnesses are exact rationals.

To check whether \(P\subseteq Q\), consider each destination row

\[
c^Ty\leq d.
\]

A violation is the strict complement

\[
-c^Ty<-d.
\]

The referee runs exact Fourier–Motzkin elimination on the source constraints plus that strict complement:

- If feasible, exact back-substitution returns a rational point in \(P\) that violates this row of \(Q\).
- If infeasible, this row has no counterexample in \(P\).
- If the cumulative row-generation budget is exhausted, the inclusion is unresolved.

Inclusion is proven only after every strict complement has been proved infeasible. Polyhedral equality requires both inclusion directions.

## Strict Fourier–Motzkin handling

Rows carry a strict/non-strict flag. When an upper and lower bound are combined to eliminate a variable, the resulting row is strict if either input row is strict. Constant contradictions are detected exactly. Variable elimination order is chosen by the smallest positive/negative pair product to control intermediate growth.

Back-substitution reconstructs a rational point from the saved pre-elimination systems. Every proposed point is checked again against the original exact feasibility rows before it is returned.

## Statuses

- \`POLYHEDRA_EQUIVALENT\`: all strict complements were proved infeasible in both directions. This includes the case where both represented domains are empty.
- \`POLYHEDRA_NOT_EQUIVALENT\`: at least one exact rational counterexample was found.
- \`UNRESOLVED_ELIMINATION_BUDGET\`: the cumulative generated-row budget was exhausted before both inclusion directions were decided.
- \`DYNAMICAL_MAP_NOT_VERIFIED\`: STRUCT-003 did not establish the supplied dynamical map, so domain comparison was not attempted.

The result records each inclusion direction separately and carries counterexample point, direction, violated row, and checks that the point satisfies the source/target domains as appropriate. The violated-row index refers to the expanded inequality list, so an equality contributes two rows.

## Scope and limits

This is exact for finite conjunctions of rational non-strict affine half-spaces and affine equalities under a supplied invertible rational linear map. It handles redundant constraints, linear combinations of inequalities, different row decompositions, and empty domains.

It does not support strict constraints as domain inputs, disjunctions, nonlinear or semialgebraic constraints, integer/lattice domains, nonlinear coordinate transformations, or time rescaling. Strict inequalities appear internally only as counterexample complements. Fourier–Motzkin can grow exponentially; the cumulative row budget therefore remains explicit and exhaustion is unresolved.

The method is a separate exact referee, not a floating-point LP result. STRUCT-007 Farkas certificates remain valuable as compact proof objects; STRUCT-009 supplies an independent decision route and rational counterexamples for the same bounded fragment.

## Tests

Synthetic tests cover unequal intervals with an exact counterexample, sign-flip mismatches in both directions, redundant triangle constraints, differently represented empty domains, empty versus nonempty domains, affine equalities, variable-order normalization, closed-boundary strictness, elimination-budget abstention, and failed dynamics gating.

## Next gate

Cross-check STRUCT-009 on frozen model/domain fixtures against both the independent STRUCT-006 Fourier–Motzkin test oracle and STRUCT-007 Farkas certificates. Add deterministic randomized small rational polyhedra and mutation tests for strict-complement orientation and witness reconstruction before attempting richer domain types.
