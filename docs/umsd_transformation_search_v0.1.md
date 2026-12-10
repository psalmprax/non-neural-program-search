# UMSD-STRUCT-004 — Bounded monomial transformation discovery

**Status:** merged into `stage` after both core and QPhase CI workflows passed (PR #20).  
**Date:** 10 December 2026  
**Module:** \`src/umsd/transformation_search.py\`

## Objective

Search for a coordinate transformation between two polynomial vector fields, but only inside a finite, explicitly declared class. Every proposed transformation is passed to the independent exact verifier from STRUCT-003.

This is the first transformation proposer, not a general coordinate-transformation solver.

## Declared transformation class

For dimension \(n\), a candidate matrix \(A\) is monomial: it has exactly one nonzero entry in every row and column. The column positions form a permutation, and each nonzero entry is selected from a finite caller-supplied set of nonzero rational scales \(S\).

Equivalently,

\[
A=\operatorname{diag}(s_1,\ldots,s_n)P,
\]

where \(P\) is a permutation matrix and each \(s_i\in S\). The precise row/column convention is represented by the returned matrix and checked directly; no inferred mapping convention is needed.

The total number of candidate matrices is

\[
N=n!\,|S|^n.
\]

Duplicate scales are removed and the remaining rational scales are sorted deterministically. Zero, booleans and floating-point values are rejected.

Examples:
- \(S=\{1,-1\}\): signed permutation matrices.
- \(S=\{1,2,\tfrac12\}\): permutations with bounded rational coordinate scalings.
- Larger scale sets are allowed only when the complete candidate count fits the declared budget.

## API

- \`monomial_candidate_count(dimension, scales)\`
- \`enumerate_monomial_transformations(dimension, scales, max_candidates=100000)\`
- \`search_monomial_conjugacy(source, target, scales, max_candidates=100000, max_intermediate_terms=100000)\`

The enumerator computes \(N\) before constructing candidates. If \(N\) exceeds the budget, it returns no partial list and reports \`UNRESOLVED_SEARCH_BUDGET\`.

The search orchestrator sends each candidate matrix to \`verify_linear_conjugacy\`, which independently checks the exact identity

\[
F(Ay)=A G(y)
\]

over \(\mathbb Q\). The proposer itself does not certify a map.

## Status semantics

- \`WITNESS_FOUND\`: a candidate has passed the exact STRUCT-003 referee. The returned matrix is a valid witness. The proposer stops at the first witness, so the search is not exhaustive.
- \`NO_WITNESS_IN_DECLARED_CLASS\`: every matrix in the complete finite class was independently rejected. This is not a statement about transformations outside the class.
- \`UNRESOLVED_SEARCH_BUDGET\`: the candidate class was too large to enumerate completely; no partial enumeration is used to claim a negative result.
- \`UNRESOLVED_VERIFICATION_BUDGET\`: at least one candidate could not be adjudicated because exact polynomial expansion exceeded its budget, and no verified witness was found.
- \`PROPOSALS_COMPLETE\`: the enumerator generated the entire candidate set.

If a witness is found after one or more earlier candidates were unresolved, the witness is still valid, but the result records the unresolved count and does not claim exhaustive search.

## Scope boundaries

This searches only monomial rational matrices from the supplied scale set. It does not search arbitrary invertible rational matrices, general linear combinations, affine translations, nonlinear maps, time rescaling, dimension changes or transformations of non-polynomial models.

A map passing exact vector-field conjugacy is an algebraic dynamical correspondence in the declared coordinates. It does not by itself establish physical equivalence: variable roles, units, admissible state domains, parameters, constraints, forcing and boundary/initial assumptions remain part of a future semantic envelope.

The proposer forwards `max_coefficient_bits` (default 16,384) to STRUCT-003. If a candidate exceeds the exact rational numerator/denominator bit ceiling, it is counted as unresolved, not as a rejected transformation. The finite class must be justified before a negative result can be interpreted. If the true map is outside the class, the correct conclusion is only that no witness was found inside the declared class.

## Test coverage

Synthetic tests cover:
- exact candidate-count formula and complete finite enumeration;
- permutation/scale uniqueness and nonzero row/column structure;
- recovery of a hidden rational diagonal conjugacy;
- exact rejection of systems with different oscillator frequencies inside the declared class;
- search-budget exhaustion with no partial proposal list;
- polynomial-term and rational coefficient-bit exhaustion without a false negative;
- rejection of float/zero scales and invalid budgets/dimensions;
- deterministic de-duplication of rational scale values.

These tests establish the implementation contract. They do not measure performance on real scientific models or show general transformation discovery.

## Next gate

STRUCT-004 validation should first pass the full repository CI. Afterward, benchmark recovery rates on frozen positive controls generated from known maps and false-witness rates on negative controls. Compare the proposer with random monomial maps and target-only/no-map baselines under matched candidate budgets. Only then consider a bounded dense-rational matrix proposer.
