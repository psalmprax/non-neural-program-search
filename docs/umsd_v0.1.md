# UMSD v0.1 — Exact polynomial invariant discovery

**Research status:** first executable primitive; not a universal theory and not a validated cross-domain discovery engine.  
**Parent project:** [psalmprax/non-neural-program-search](https://github.com/psalmprax/non-neural-program-search)  
**Design date:** 10 December 2026

## 1. Research objective

Universal Mathematical Structure Discovery (UMSD) investigates whether reusable mathematical structures can be discovered across scientific domains. The initial programme is deliberately narrower than that ambition: discover exact polynomial first integrals of autonomous polynomial vector fields, then test whether the same primitive recovers independently meaningful structures in different disciplines.

This is an established mathematical problem (polynomial first-integral / invariant discovery), not a claim of a new theorem. The proposed research contribution is the evidence-first, cross-domain search and validation programme built around it.

## 2. First mathematical primitive

Given an autonomous vector field over the rationals

\[
\dot{x}=F(x),\qquad x=(x_1,\ldots,x_n),
\]

search for a non-constant polynomial \(I(x)\) such that

\[
\mathcal L_F I = \nabla I(x)\cdot F(x)
=\sum_{i=1}^{n}\frac{\partial I}{\partial x_i}F_i(x)=0
\]

as an exact polynomial identity.

For a fixed field and monomial ansatz

\[
I(x)=\sum_{\alpha\in A_d}c_\alpha x^\alpha,
\quad 1\leq |\alpha|\leq d,
\]

the coefficients of \(\mathcal L_F I\) are linear in the unknown \(c_\alpha\). The problem therefore reduces to an exact homogeneous linear system over \(\mathbb Q\). The UMSD invariant module builds this system, computes its rational nullspace, and independently re-evaluates every emitted candidate by direct symbolic differentiation.

## 3. Initial cross-domain benchmark cases

| Domain | Declared vector field | Expected structural result | What a negative result means |
|---|---|---|---|
| Chemical kinetics | \(\dot A=-3A,\;\dot B=3A\) | \(A+B\) is conserved | Not applicable |
| Classical mechanics | \(\dot x=v,\;\dot v=-4x\) | A quadratic energy proportional to \(4x^2+v^2\) is conserved | Not applicable |
| Electrical engineering | \(\dot V=-3V\) | No non-constant polynomial invariant through degree 2 | Only this finite ansatz was exhausted |
| Population dynamics | \(\dot N=2N-N^2/5\) | No non-constant polynomial invariant through degree 2 | Only this finite ansatz was exhausted |

These are exact, synthetic, planted-model checks. They establish software behaviour on known cases; they do not establish discovery from raw observations, transfer learning, or scientific generality.

## 4. Output semantics and fail-closed rules

- FOUND: a basis of non-constant polynomial invariants was found and independently checked within the declared ansatz.
- NO_INVARIANT_IN_BOUNDED_ANSATZ: exact elimination found a trivial nullspace within degrees 1 through max_degree. This is not a global non-existence result.
- UNRESOLVED_BUDGET: the declared basis/equation cap was exceeded. It must not be reported as a negative result.
- Inputs use exact integer or rational coefficients. Floating-point coefficients are rejected; approximate system identification must be a separate stage with uncertainty and subsequent exact or interval verification.
- The current scope excludes non-polynomial/logarithmic invariants, time-dependent invariants, non-autonomous fields, stochastic systems, DAEs, PDEs, hybrid dynamics, and invariants under constraints or restricted state spaces.
- A discovered invariant is not necessarily physically meaningful, dimensionally admissible, complete, independent, or sufficient to characterize trajectories. Domain-specific adjudicators remain necessary.

## 5. Relation to existing NNPS / SCIENTIA-X components

UMSD must reuse rather than duplicate the existing scientific lifecycle:

1. Existing scientific adapters and scientific_search.py supply the domain-neutral proposal/adjudication/stability/forward-test/replication lifecycle.
2. Existing scientia_x lineage, evidence, and exact polynomial verification remain distinct services. A canonical digest is identity/provenance, not mathematical proof.
3. Existing dynamics, reaction-network and population adapters remain domain-specific baselines. UMSD is a structural analysis layer over declared mathematical models, not a replacement for their empirical validators.
4. A future adapter may submit candidate invariants as hypotheses to SCIENTIA-X, but must not write directly into its trusted evidence or promote itself.
5. APEDP-X remains an independent referee in its own repository; no shared mutable state or direct dependency is introduced.

## 6. First milestone and acceptance gate

**Milestone UMSD-001:** exact polynomial invariant discovery, degree-bounded, on the four cases above.

Acceptance conditions:

- recover the chemical conservation law exactly;
- recover the oscillator quadratic invariant exactly;
- return a scoped bounded-ansatz negative for RC decay and logistic growth;
- reject floating-point coefficients;
- independently verify each emitted candidate;
- return unresolved, not negative, when resource caps are exceeded;
- deterministic outputs and regression tests in CI.

The initial implementation is not permitted to claim universal explanatory power or transfer performance.

## 7. Next research gates

**UMSD-002 — observation-to-structure:** start from noisy sampled trajectories, infer rational candidate vector fields with uncertainty, and separate inference from exact verification. Compare against sparse regression/SINDy and domain-specific baselines on identical data and budgets.

**UMSD-003 — invariant families:** test higher-degree polynomial invariants, algebraic constraints, rational invariants, and multiple independent invariants. Use Gröbner-basis / differential-algebra baselines where appropriate, with explicit complexity caps.

**UMSD-004 — structural equivalence:** discover variable/parameter transformations that map two vector fields or invariants into one another. Require exact certificates for symbolic cases and independent numerical stress tests for approximate cases.

**UMSD-005 — cross-domain transfer:** preregister source and target domains, hold out the target law and its coefficients, and test whether source-discovered structures reduce target search cost or improve prediction over matched baselines. No transfer claim from visual equation resemblance alone.

**UMSD-006 — broader mathematical grammar:** add discrete transition systems, stochastic generators, graph rewrite systems, constraint systems, and operator-valued/PDE cases only when each has a well-defined independent checker.

## 8. Falsification criteria

The programme should be narrowed or stopped if:

- exact algebraic enumeration is consistently dominated by existing computer algebra systems without a measurable advantage in interpretability, resource use, or cross-domain transfer;
- apparent shared structures disappear after units, state transformations, boundary conditions, and domain constraints are correctly accounted for;
- transfer does not beat simple baselines on frozen target tasks;
- the grammar requires enough domain-specific exceptions that it ceases to be meaningfully shared;
- benchmark performance depends on access to planted equations or labels unavailable to the discovery process.

## 9. Claims we are not making

This version does not discover the laws of nature, unify number theory with physics, prove that all STEM systems are reducible to polynomial vector fields, establish a universal mathematical grammar, or show that one equation explains everything. It is a small, falsifiable first step toward investigating reusable mathematical structure.
