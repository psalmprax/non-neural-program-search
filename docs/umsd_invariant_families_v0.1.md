# UMSD-STRUCT-002 — Exact invariant-family comparison

**Status:** implementation prototype; validation required.  
**Track:** Universal Mathematical Structure Discovery  
**Date:** 10 December 2026

## Why this milestone exists

A discovery algorithm often returns a basis for a space of invariants. The basis is not unique: any invertible rational recombination of basis vectors spans the same space. Pairwise comparison of basis polynomials can therefore miss a real structural match.

STRUCT-001 compares one polynomial at a time. STRUCT-002 compares the exact rational vector spaces spanned by whole families of polynomial invariants.

## Mathematical definition

Choose a finite monomial basis (m_1,ldots,m_k) covering every polynomial in a family. Represent each polynomial as a coefficient row in (mathbb Q^k). The family denotes the row space

[
mathcal V = operatorname{rowspan}_{mathbb Q}(M).
]

Two families are equivalent under a declared variable permutation when their transformed row spaces are identical. Reduced row-echelon form (RREF) gives a unique representation of a row space over (mathbb Q), independent of generator ordering, redundant generators, basis changes and nonzero rescaling of individual rows.

The implementation searches every permutation of the variable axes, computes exact rational RREF for each, and chooses the lexicographically least canonical representation.

## API

- `canonicalize_invariant_family(family, variables, max_permutations=40320)`
- `compare_invariant_families(left, left_variables, right, right_variables, max_permutations=40320)`

A successful comparison returns the exact variable mapping witness, the rank of each family, canonical monomial basis and canonical row space. Coefficients must be exact integers or `Fraction` values.

## Status semantics

- `FAMILY_EQUIVALENT_UNDER_DECLARED_TRANSFORMATIONS`: exact rational row spaces match after a complete variable-permutation search.
- `FAMILY_NOT_EQUIVALENT_WITHIN_DECLARED_TRANSFORMATIONS`: complete search found no matching row space.
- `UNRESOLVED_FAMILY_BUDGET`: complete search exceeded the caller's permutation budget.

No partial search can produce a negative verdict. A fingerprint digest is an identifier, not a proof certificate by itself; the exact canonical rows are also compared.

## Scope boundaries

This is algebraic equivalence of polynomial spans only. It does not establish that the source dynamical systems are physically equivalent, that their variables have compatible units or semantics, or that a mapping preserves equations of motion. It does not yet search general linear, affine or nonlinear coordinate transformations, parameter transformations, or dimensional reductions. The family must be supplied by an upstream discovery process; this module does not discover it.

A mathematical subspace match is not automatically a cross-domain scientific discovery. Scientific interpretation still requires variable semantics, units, constraints, boundary conditions and model assumptions.

## Tests

Synthetic tests cover:
- two different bases spanning the same space;
- variable permutations;
- redundant generators and rational row scaling;
- different subspaces;
- exact budget exhaustion;
- rejection of empty families and floating-point coefficients.

These tests validate the implementation contract, not generalization to unseen scientific domains.

## Next gate: STRUCT-XFER-001

Freeze source and target systems from distinct domains. Discover invariant families independently, compare them without using target labels to tune the mapping, and test whether a source-derived structural hypothesis predicts a target invariant better than:
1. target-only discovery with the same compute budget;
2. random or degree-matched structural mappings;
3. individual-invariant STRUCT-001 matching;
4. domain-specific baselines.

Report discovery recall, false-match rate, unresolved rate, compute cost and independent exact verification. Include negative controls with deliberately altered invariant spaces. Do not claim transfer unless the preregistered target holdout improves over matched controls.
