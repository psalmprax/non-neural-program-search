# UMSD-PDE-001 — Differential-polynomial foundation

**Status:** first exact symbolic PDE primitive; it is not a PDE solver or a theorem prover for analytic properties.  
**Research track:** Universal Mathematical Structure Discovery (UMSD)  
**Design date:** 10 December 2026

## Objective

Extend UMSD from finite-dimensional polynomial ODE vector fields to continuum systems without committing to a numerical discretisation or a learned forecasting model. The first step is a typed symbolic language for differential polynomials and PDE systems.

## Mathematical representation

A dependent field is represented together with all of its formal derivatives (jet variables). A differential monomial is a product of jet variables, and a differential polynomial is a finite rational linear combination of such monomials. Independent variables and dependent fields are declared in a `PDESystem`.

For example, the constant-coefficient advection–diffusion equation

\[
 u_t + c u_x - D u_{xx}=0
\]

is represented as one exact differential-polynomial residual. A logistic reaction–diffusion equation

\[
 u_t-Du_{xx}-r u(1-u)=0
\]

uses products of field jets to encode the nonlinear reaction term. A two-field Gray–Scott system can be represented in the same language.

Total differentiation follows the exact Leibniz rule. Mixed partial derivatives commute because a jet is identified by its multi-index, not by an ordered sequence of derivative operations.

## Scope and trust boundary

- Coefficients are exact integers or rational numbers. Floating-point coefficients are rejected.
- The first version supports polynomial expressions in field jets with constant rational coefficients.
- Independent variables, dependent fields, derivative dimensions and time-variable declarations are checked.
- Canonical payloads and digests provide deterministic identity/provenance; a digest is not a mathematical proof.
- Exact equality of differential polynomials verifies an algebraic identity in this grammar. It does not prove existence, uniqueness, regularity, stability, well-posedness, boundary behaviour or convergence of PDE solutions.
- Variable coefficients, coefficient fields, non-polynomial reactions, distributions, weak solutions, boundary operators and spatially varying domains are not yet represented.

## Benchmark equations

1. Constant-coefficient advection–diffusion: `u_t + c_x u_x + c_y u_y - D(u_xx + u_yy) = 0`.
2. Logistic reaction–diffusion: `u_t - D u_xx - r u(1-u) = 0`.
3. Two-field Gray–Scott: coupled diffusion and polynomial reaction terms in `u` and `v`.
4. Heat equation as the zero-advection, zero-reaction limit.

These are exact symbolic unit tests, not evidence that the system can infer a PDE from raw observations.

## Relationship to Tencent HyMath / HyPDE

The public HyProver artifacts for HYM092 and HYM080 are theorem benchmarks, not equation-fitting datasets:

- HYM092 asks about non-parabolic distributional solutions of a two-dimensional advection–diffusion equation with divergence-free rough velocity, including an autonomous velocity case.
- HYM080 concerns uniform flattening of reaction–diffusion fronts under its stated assumptions.

A future formal-verification adapter should import theorem statements and proof dependencies into a Lean build, reproduce the claimed theorem, and record a verification receipt. It must not infer the theorem from a numerical rollout.

Tencent's HyPDE is a separate learned forecasting baseline for two-dimensional PDE trajectories. It can later be evaluated on held-out trajectory data alongside numerical solvers; forecast accuracy is not proof of governing equations or analytic theorems.

## Next gates

- **PDE-002:** identify candidate differential operators from sampled fields and their derivatives; compare against sparse regression / PDE-FIND with matched derivative estimation and compute budgets.
- **PDE-003:** add variable coefficients, field-dependent fluxes, and boundary/initial-condition representations.
- **PDE-004:** conservation-law discovery using total derivatives and differential identities, with an independent symbolic referee.
- **PDE-005:** Lean verification adapter for selected theorem statements, beginning with HYM080 and HYM092; reproduce builds and check axiom dependencies.
- **PDE-006:** numerical benchmark on heat, advection, Gray–Scott and fluid-flow data, comparing numerical solvers and HyPDE when applicable.

## Acceptance criteria for PDE-001

- Exact construction of advection–diffusion and reaction–diffusion residuals.
- Exact two-field Gray–Scott representation.
- Product rule for total derivatives.
- Commutation of mixed partials.
- Exact equality under rational normalization.
- Rejection of malformed field/derivative declarations and floating-point coefficients.
- Regression tests in core CI.

The result does not claim universal mathematical structure discovery. It supplies a small algebraic foundation on which wider PDE discovery can be built and tested.
