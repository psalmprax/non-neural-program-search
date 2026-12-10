# UMSD-STRUCT-008 — Bounded exact Farkas-certificate proposer

**Status:** implemented and merged as PR #25; Core passed all 30 steps and QPhase passed all 17 steps.  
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

## Scope and limits

The search is exact and complete over the declared support class for Farkas multipliers, but the combinatorial count can grow quickly. It does not search for a common feasible point, handle empty domains, return counterexamples, support strict/disjunctive/nonlinear constraints, or discover coordinate maps. The supplied dynamics map remains a prerequisite.

The proposer is a bounded proof-search component, not a heuristic optimizer. Its prerequisite STRUCT-003 call uses the default 16,384-bit rational ceiling; exhaustion remains explicitly unresolved and is never treated as a failed map. This ceiling does not yet bound the Farkas multiplier search arithmetic itself. Search exhaustion is unresolved, and only the independent verifier can issue a preservation result.

## Tests

Synthetic tests cover exact scaled half-spaces, two-dimensional redundant constraints derived by combining source rows, equality expansion, common-point, verified-map and unresolved-dynamical-budget gates, complete budget calculation with no partial output, non-implication abstention, and unconstrained nonempty domains.
