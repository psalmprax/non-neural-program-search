# UMSD-STRUCT-003 — Exact linear conjugacy verification for polynomial vector fields

**Status:** exact conjugacy verifier and coefficient-growth guard merged; PR #34 adds shared arithmetic-operation accounting and Farkas propagation. Core validation pending.  
**Date:** 10 December 2026  
**Module:** `src/umsd/system_equivalence.py`

## Objective

Verify whether two complete autonomous polynomial dynamical systems are related by a supplied invertible rational linear coordinate transformation.

Let

\[
\dot{x}=F(x), \qquad \dot{y}=G(y),
\]

and declare the coordinate relationship

\[
x=Ay.
\]

Since \(\dot{x}=A\dot{y}\), the systems correspond under this map exactly when

\[
F(Ay)=A G(y).
\]

This is an identity of polynomial vectors over \(\mathbb{Q}\). It is stronger than matching one or more first integrals: it checks all components of the vector fields under the supplied coordinate map.

## API

`verify_linear_conjugacy(source, target, transformation_matrix, max_intermediate_terms=100000, max_coefficient_bits=16384, max_arithmetic_operations=1000000)`

- `source` is a `PolynomialVectorField` in the source coordinates \(x\).
- `target` is a `PolynomialVectorField` in target coordinates \(y\).
- `transformation_matrix` is the exact rational matrix \(A\), with rows indexed by source coordinates and columns by target coordinates.
- `max_intermediate_terms` bounds the number of distinct monomials in intermediate polynomial expansions.
- `max_coefficient_bits` bounds the exact numerator and denominator bit lengths of rational coefficients. It is checked on the supplied matrix and vector-field coefficients, Gaussian-elimination intermediates in the invertibility check, every polynomial substitution product/sum, transformed target components, and final residual coefficients.
- `max_arithmetic_operations` independently bounds the number of exact rational additions, subtractions, multiplications, divisions and negations. This includes matrix-rank elimination and polynomial substitution/residual construction; it is not a substitute for the distinct-monomial or coefficient-bit limits.

The matrix must be square and invertible over \(\mathbb{Q}\). Floating-point entries are rejected. The verifier performs exact substitution of each source polynomial under \(x=Ay\), computes \(AG(y)\), and returns the coordinate residuals

\[
R(y)=F(Ay)-AG(y).
\]

## Result semantics

- `EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP`: every coordinate residual is the zero polynomial.
- `NOT_EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP`: at least one exact residual polynomial is nonzero.
- `UNRESOLVED_BUDGET`: expansion exceeded the configured distinct-monomial term budget; no positive or negative verdict is made.
- `SYSTEM_UNRESOLVED_COEFFICIENT_BUDGET`: an input or intermediate exact rational exceeded `max_coefficient_bits`; no positive or negative verdict is made. The result records the configured ceiling and largest observed bit length.
- `SYSTEM_UNRESOLVED_ARITHMETIC_BUDGET`: the exact rational operation count exceeded `max_arithmetic_operations`; no positive or negative verdict is made. The result records the configured operation ceiling and count.

A successful result verifies the supplied matrix. It does not discover that matrix. A non-equivalence result is scoped to the supplied matrix, not to all possible transformations.

## Test coverage

The synthetic tests include:
- identity-map verification;
- rational shear conjugacy of a harmonic oscillator;
- rational diagonal scaling;
- rejection of a different oscillator parameter under the identity map, with exact residual returned;
- exact substitution for a nonlinear polynomial vector field;
- fail-closed expansion-budget exhaustion;
- oversized matrix and vector-field coefficients;
- rational numerator/denominator growth created during matrix-rank elimination and polynomial substitution, even when every input rational fits the ceiling;
- coefficient-bit validation and result diagnostics;
- arithmetic-operation validation and high-degree/single-monomial operation-budget exhaustion;
- singular matrix, floating-point matrix, dimension and budget validation.

## Scope and cautions

This version handles autonomous polynomial vector fields with rational coefficients and an explicitly supplied invertible rational linear map. Polynomial-term count, rational coefficient bit length, and exact rational operation count are independently bounded; exhaustion of any is unresolved, not a proof of non-equivalence. It does not handle affine or nonlinear maps, time rescaling, dimension changes, non-polynomial terms, constraints, or physical unit semantics.

The relation is an exact mathematical conjugacy in the declared coordinates. It does not establish that variable meanings or units are physically compatible. A future semantic layer must record variable roles, dimensions/units, admissible state domains, parameters, constraints and forcing assumptions.

The verifier is not a discovery engine, does not search for \(A\), and must not be presented as cross-domain transfer. Transformation discovery requires its own bounded proposer and matched baselines.

## Next validation gate

Run positive controls constructed from known rational invertible transformations, hide the maps from a future proposer, and check recovery. Pair them with negative controls that alter dynamics while preserving superficial polynomial features. Extend the independent exact cross-check to higher-dimensional rational rank and substitution fixtures, with frozen bit/term budgets before evaluation.
