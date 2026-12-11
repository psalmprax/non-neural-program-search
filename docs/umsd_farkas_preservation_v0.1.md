# UMSD-STRUCT-007 — Farkas-certified polyhedral domain equivalence

**Status:** implemented and merged as PR #24; Core and QPhase CI passed.  
**Date:** 10 December 2026  
**Module:** `src/umsd/farkas_preservation.py`

## Objective

Extend STRUCT-006 beyond exact atom-by-atom matching. Logically equivalent rational polyhedra can be described with different or redundant inequalities. STRUCT-007 accepts such equivalence only when the caller supplies exact proof witnesses based on Farkas' lemma.

This is a proof verifier, not a floating-point optimizer and not a domain-equivalence guesser.

## Domain and transformation

Let source and target state coordinates be related by the supplied invertible rational map

\[
x=Ay.
\]

STRUCT-003 must first verify the complete polynomial vector-field identity

\[
F(Ay)=AG(y).
\]

A source constraint (c^Tx\leq b) becomes

\[
(A^Tc)^Ty\leq b.
\]

An equality is expanded into its two non-strict inequalities. All coefficients are exact rational numbers.

## Farkas inclusion certificate

For source-coordinate target rows (a_i^Ty\leq b_i), and a destination row (c^Ty\leq d), the supplied multipliers (lambda_i) prove implication when

\[
lambda_i\geq0,
qquad
sum_i\lambda_i a_i=c,
qquad
sum_i\lambda_i b_i\leq d.
\]

The final inequality leaves a nonnegative slack (d-sum_i\lambda_i b_i). Exact arithmetic verifies every identity and inequality.

One implication certificate is required for every destination row. Domain equivalence requires certificates in both directions:

- transformed source domain (subseteq) target domain;
- target domain (subseteq) transformed source domain.

A common rational point is also required and checked against both domains. This explicitly establishes that the accepted domain is nonempty; empty-domain equivalence is outside this version's positive-pass contract.

## API

- `FarkasImplicationCertificate`: exact multipliers for one destination inequality.
- `FarkasInclusionCertificate`: one implication proof per destination inequality.
- `FarkasDomainEquivalenceCertificate`: forward and reverse inclusion witnesses plus a common feasible point.
- `verify_farkas_domain_equivalence(...)`: independent exact verifier layered after STRUCT-003.

## Statuses

- `FARKAS_DOMAIN_PRESERVED`: exact dynamics passed, a common rational feasible point passed, and both inclusion proofs passed.
- `FARKAS_CERTIFICATE_REJECTED`: at least one requested proof obligation failed. This is not a verdict that the domains differ; it means no equivalence claim was established from the supplied proof object.
- `DYNAMICAL_MAP_NOT_VERIFIED`: STRUCT-003 completed but did not establish the supplied dynamical map, so the domain certificate was not adjudicated.
- `DYNAMICAL_MAP_UNRESOLVED_BUDGET`: STRUCT-003 could not complete its exact conjugacy check within its polynomial-term or rational coefficient-bit budget; the domain certificate was not adjudicated.

## Scope and limitations

The verifier supports finite conjunctions of rational non-strict affine half-spaces and affine equalities under a supplied invertible rational linear map. It can verify implications that combine several constraints, including redundant destination rows.

It does not yet search automatically for multipliers, return counterexample states, certify empty domains, handle strict inequalities, disjunctions, nonlinear/semialgebraic constraints, or transformations beyond the STRUCT-003 map. The STRUCT-003 prerequisite uses its default rational coefficient ceiling (16,384 bits); a budget exhaustion is reported separately from a disproved map. This limit applies to the dynamical verification, not yet to the full Farkas multiplier arithmetic. An external LP or symbolic proposer may suggest multipliers, but only this exact verifier may accept them.

This is a sufficient proof interface, not a completeness claim about an automated search procedure. The multipliers are proof data and are not trusted until checked exactly.

## Tests

The synthetic suite covers positive rational scaling, sign-flip orientation, a two-dimensional triangle with redundant target inequalities proved from combinations of source constraints, equality expansion, variable-order normalization, rejected negative multipliers, invalid common points, failed-dynamics gating, unresolved-dynamics-budget gating, unconstrained nonempty domains, and rejection of floating-point proof weights.

## Next gate

Add a bounded exact Farkas-certificate proposer using support-size bounds from conic Carathéodory, with candidate counts computed before search. Every proposed multiplier set must pass this verifier. Search-budget exhaustion must remain unresolved. Then cross-check proof acceptance against the independent Fourier–Motzkin oracle and add frozen domain fixtures.
