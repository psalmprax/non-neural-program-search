# UMSD-STRUCT-007 — Farkas-certified polyhedral domain equivalence

**Status:** implemented as PR #24; exact rational coefficient and operation budgets are being added in PR #34. Baseline Core and QPhase CI passed.  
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
- `verify_farkas_domain_equivalence(...)`: independent exact verifier layered after STRUCT-003. It accepts `max_coefficient_bits` (default 16,384) and `max_arithmetic_operations` (default 1,000,000).

## Statuses

- `FARKAS_DOMAIN_PRESERVED`: exact dynamics passed, a common rational feasible point passed, and both inclusion proofs passed.
- `FARKAS_CERTIFICATE_REJECTED`: at least one requested proof obligation failed. This is not a verdict that the domains differ; it means no equivalence claim was established from the supplied proof object.
- `DYNAMICAL_MAP_NOT_VERIFIED`: STRUCT-003 completed but did not establish the supplied dynamical map, so the domain certificate was not adjudicated.
- `DYNAMICAL_MAP_UNRESOLVED_BUDGET`: STRUCT-003 could not complete its exact conjugacy check within its polynomial-term or rational coefficient-bit budget; the domain certificate was not adjudicated.
- `FARKAS_UNRESOLVED_COEFFICIENT_BUDGET`: a Farkas input or intermediate exceeded the configured numerator/denominator bit ceiling; no certificate acceptance/rejection or domain verdict is produced.
- `FARKAS_UNRESOLVED_ARITHMETIC_BUDGET`: the Farkas phase exceeded its arithmetic-operation ceiling; no certificate acceptance/rejection or domain verdict is produced.

## Scope and limitations

The verifier supports finite conjunctions of rational non-strict affine half-spaces and affine equalities under a supplied invertible rational linear map. It can verify implications that combine several constraints, including redundant destination rows.

It does not search automatically for multipliers, return counterexample states, certify empty domains, handle strict inequalities, disjunctions, nonlinear/semialgebraic constraints, or transformations beyond the STRUCT-003 map. The STRUCT-003 prerequisite and Farkas verifier share the caller's configurable coefficient-bit ceiling (default 16,384 bits). The Farkas phase also has a separate arithmetic-operation ceiling (default 1,000,000). STRUCT-003 is checked first with its own configured bit and operation ceilings. The Farkas phase then starts a fresh `ExactRationalBudget` with the same limits. Every rational input and intermediate in domain transformation, common-point evaluation, and multiplier verification is checked; every multiplication, addition, subtraction, division and negation is counted. The limits are per phase, not one aggregate operation counter. Exhaustion is reported as an unresolved status and never as an invalid certificate or non-equivalent domain. An external LP or symbolic proposer may suggest multipliers, but only this exact verifier may accept them.

This is a sufficient proof interface, not a completeness claim about an automated search procedure. The multipliers are proof data and are not trusted until checked exactly.

## Tests

The synthetic suite covers positive rational scaling, sign-flip orientation, a two-dimensional triangle with redundant target inequalities proved from combinations of source constraints, equality expansion, variable-order normalization, rejected negative multipliers, invalid common points, failed-dynamics gating, unresolved-dynamics-budget gating, unconstrained nonempty domains, rejection of floating-point proof weights, oversized constraint inputs, multiplication-generated coefficient growth, arithmetic-operation exhaustion, and the requirement that budget exhaustion withholds partial rows and verdicts.

## Next gate

Keep STRUCT-008's bounded proposer under the same coefficient and operation limits, with its own separate budget instance for independent verification. Continue adversarial checks against the Fourier–Motzkin engine and frozen domain fixtures; do not treat synthetic arithmetic tests as evidence of cross-domain transfer.
