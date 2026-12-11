# UMSD-STRUCT-001 — Exact polynomial structural equivalence

**Status:** implementation prototype; PR validation is pending.  
**Research track:** Universal Mathematical Structure Discovery (UMSD)  
**Design date:** 10 December 2026

## Objective

Test whether exact polynomial first integrals recovered in different models share the same algebraic form after disregarding variable names and ordering.

This is the first deliberately narrow cross-domain comparison primitive. It does not claim that two physical systems are the same, that their variables have the same units, or that one system can be transferred to another. It certifies only a specified algebraic equivalence between two polynomials.

## Declared equivalence group

For a nonzero polynomial invariant

\[
I(x_1,\ldots,x_n)=\sum_{\alpha}c_\alpha x^\alpha,
\]

the current comparator searches over:

1. arbitrary variable renaming;
2. every permutation of the variable axes;
3. multiplication of the entire polynomial by one nonzero rational scalar.

The comparator does **not** search over translations, general linear transformations, nonlinear coordinate transformations, variable-specific rescalings, parameter transformations, or changes in polynomial degree. Different dimensions do not match in this equivalence group.

## Canonicalization

For each permutation of the variable axes:

1. reorder every monomial exponent vector;
2. sort monomials in canonical lexicographic order;
3. divide every coefficient by the coefficient of the first monomial, fixing global rational scale and sign;
4. serialize the exact rational coefficient/exponent pairs;
5. select the lexicographically least canonical representation.

The fingerprint digest is a deterministic identifier of that canonical payload. Comparisons also compare the canonical terms directly; the digest is not treated as proof.

When equivalent, the API returns:
- the map from each left-hand variable name to its corresponding right-hand variable name;
- the exact nonzero rational multiplier taking the left polynomial to the right polynomial under that map.

## Resource handling

Canonicalization is exhaustive over all n! permutations. It is performed only when n! is at most the caller-supplied max_permutations budget. If the complete search cannot fit, the fingerprint and comparison return UNRESOLVED_BUDGET.

An unresolved result is not a negative result. No partial permutation search is allowed to claim non-equivalence.

## API

canonicalize_polynomial_invariant(invariant, variables, max_permutations=40320)

compare_polynomial_invariants(left, left_variables, right, right_variables, max_permutations=40320)

Inputs may be PolynomialInvariant instances or mappings from exponent tuples to exact integer/Fraction coefficients. Floating-point coefficients, malformed exponents, duplicate variable names, and the zero polynomial are rejected.

## Test cases

- A+B and a renamed two-reservoir invariant C+D match.
- 4x²+v² and a nonzero scalar multiple in renamed variables match.
- 4x²+v² and 9p²+q² do not match under permutation and one global scalar.
- A nonzero rational scaling, including sign reversal, is normalized.
- Exhausting the permutation budget returns UNRESOLVED_BUDGET.
- Invalid dimensions, coefficients and zero polynomials are rejected.
- Canonical payloads and digests are deterministic.

These are synthetic algebraic tests. They do not measure transfer learning or novel discovery. The source models must first have their invariants independently verified; structural equivalence is a separate adjudication step.

## Important limitation: invariant families

The current API compares one polynomial candidate at a time. A discovery solver may return a basis of an invariant subspace, and different bases can span the same subspace without pairwise candidate equality. UMSD-STRUCT-002 must compare invariant families/subspaces before claiming that two systems share all or the same family of invariants.

## Next steps

1. Compare invariant subspaces rather than arbitrary basis elements.
2. Add exact certificates for selected linear coordinate transformations, if justified.
3. Build a preregistered source/target cross-domain benchmark with held-out domains and matched independent-search baselines.
4. Include dimensions, units, physical roles, constraints and open/closed-system assumptions in the semantic envelope before making scientific equivalence claims.
