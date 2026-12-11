# UMSD-STRUCT-008 — Bounded exact Farkas-certificate proposer

**Status:** implemented as PR #25; coefficient and arithmetic-operation budgets are being added in PR #34. Baseline Core passed all 30 steps and QPhase passed all 17 steps.  
**Date:** 10 December 2026  
**Module:** `src/umsd/farkas_search.py`

## Objective

Reduce manual certificate construction in STRUCT-007 without weakening the exact referee. STRUCT-008 proposes bidirectional Farkas multipliers over a finite, mathematically complete support class. Every result is passed to the independent STRUCT-007 verifier.

## Conic formulation

For source inequalities (a_i^Ty\leq b_i), and a destination inequality (c^Ty\leq d), a Farkas implication witness has

\[
\lambda_i\geq0,
\qquad
\sum_i\lambda_i a_i=c,
\qquad
\sum_i\lambda_i b_i\leq d.
\]

Introduce nonnegative slack (sigma=d-\sum_i\lambda_i b_i). Then

\[
\sum_i\lambda_i(a_i,b_i)+\sigma(0,\ldots,0,1)=(c,d).
\]

This is conic membership in (mathbb{Q}^{n+1}). The generators are each source row lifted with its bound, plus one final slack generator.

## Complete finite support bound

By conic Carathéodory, any vector in a cone in dimension (n+1) has a representation using at most (n+1) linearly independent generators. Therefore the proposer enumerates every generator subset of size at most (n+1), solves each candidate support exactly over (mathbb{Q}), and keeps only nonnegative weights.

For (m) source inequalities after equality expansion, the number of generators is (m+1), including slack. The per-destination-row support count is

\[
N(m,n)=\sum_{k=0}^{\min(n+1,m+1)}\binom{m+1}{k}.
\]

The full bidirectional count is computed for every target and source row before enumeration. If the total exceeds `max_candidate_subsets`, the result is `UNRESOLVED_SEARCH_BUDGET`: no partial search and no partial certificate are returned.

## Independent adjudication

The proposer first requires STRUCT-003 exact dynamical conjugacy and a caller-supplied exact rational point satisfying both transformed domains. It then searches for all source-to-target and target-to-source row certificates. A complete candidate certificate is finally passed to `verify_farkas_domain_equivalence`; the proposer cannot certify itself.

## Statuses

- `FARKAS_PROPOSALS_FOUND`: a complete bidirectional certificate was constructed and accepted by the independent exact verifier.
- `NO_FARKAS_CERTIFICATE_FOUND`: no support certificate was found for one row after exhaustive support enumeration. This is not emitted as a domain non-equivalence verdict; no counterexample state is returned.
- `UNRESOLVED_SEARCH_BUDGET`: the precomputed complete support class exceeds the declared budget. No enumeration is started.
- `COMMON_FEASIBLE_POINT_INVALID`: the supplied exact rational point does not satisfy both domains.
- `DYNAMICAL_MAP_NOT_VERIFIED`: STRUCT-003 completed but did not establish the supplied map.
- `DYNAMICAL_MAP_UNRESOLVED_BUDGET`: STRUCT-003 could not complete within its polynomial-term or rational coefficient-bit budget; no Farkas support search is started.
- `FARKAS_PROPOSAL_VERIFICATION_FAILED`: the separate verifier rejected a constructed proposal; the candidate is not accepted.
- `UNRESOLVED_COEFFICIENT_BUDGET`: an input or intermediate rational exceeded `max_coefficient_bits`; no partial/accepted certificate is returned.
- `UNRESOLVED_ARITHMETIC_BUDGET`: multiplier construction exceeded `max_arithmetic_operations`; no partial/accepted certificate is returned.

## Scope and limits

The search is exact and complete over the declared support class for Farkas multipliers, but the combinatorial count can grow quickly. It does not search for a common feasible point, handle empty domains, return counterexamples, support strict/disjunctive/nonlinear constraints, or discover coordinate maps. The supplied dynamics map remains a prerequisite.

The proposer is a bounded proof-search component, not a heuristic optimizer. It accepts `max_coefficient_bits` (default 16,384) and `max_arithmetic_operations` (default 1,000,000), independently of the precomputed `max_candidate_subsets` limit (default 100,000). STRUCT-003 first receives its own configured bit and operation ceilings. The proposal phase then starts a fresh `ExactRationalBudget` and accounts for lifted generators, Gaussian-elimination divisions/products/subtractions, multiplier reconstruction and candidate proof-identity products/sums. The independent STRUCT-007 verifier starts another fresh budget with the same limits. These are per-phase limits, not one aggregate counter. If any phase exhausts either rational budget, the result is unresolved and no candidate certificate is exposed as accepted. The result reports proposer-side operation/coefficient metrics; the nested verification result reports its own metrics.

## Tests

Synthetic tests cover exact scaled half-spaces, two-dimensional redundant constraints derived by combining source rows, equality expansion, common-point, verified-map and unresolved-dynamical-budget gates, complete budget calculation with no partial output, non-implication abstention, unconstrained nonempty domains, Gaussian-elimination intermediate growth, oversized rational inputs, and arithmetic-operation exhaustion.


## Exact arithmetic resource accounting

STRUCT-008 uses the shared `umsd.rational_budget.ExactRationalBudget` utility. It checks every rational supplied to or created by the proposer, including lifted generators, the target vector, Gaussian-elimination matrix values, normalized pivots, elimination products/differences, solved multipliers, and the final independently reconstructed implication identities. It tracks the maximum numerator/denominator bit length and the count of exact rational arithmetic operations.

The three independent limits have different meanings:

- `max_candidate_subsets` bounds the complete finite support enumeration and is checked before any subset is searched.
- `max_coefficient_bits` bounds the size of every rational input and intermediate.
- `max_arithmetic_operations` bounds the exact rational operation count during proposal generation.

The independent STRUCT-007 verifier runs with the same configured limits but a fresh operation counter. It must complete its own checks before the proposer returns `FARKAS_PROPOSALS_FOUND`. Exhaustion at either stage returns an unresolved status and withholds the proposal.
