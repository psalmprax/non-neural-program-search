# UMSD revised research direction: from shape matching to relation-preserving equivalence

**Decision date:** 10 December 2026  
**Status:** architecture decision and staged research plan

## Decision

The next major objective is not immediate cross-domain transfer. It is to establish a mathematically defensible hierarchy of equivalence claims and implement exact verification for complete mathematical systems under explicitly declared transformations.

The earlier proposed experiment—discovering an invariant in one domain and searching for a similar invariant in another—was too weak as a first transfer milestone. Shared polynomial form, or even equality of invariant subspaces, does not by itself establish that two scientific systems have corresponding dynamics, compatible physical units, equivalent constraints, or transferable explanatory content.

UMSD must not promote algebraic resemblance into scientific equivalence.

## Three distinct levels of comparison

### Level A — expression/form equivalence

Examples include equality of two polynomial expressions after variable renaming, axis permutation, or nonzero rational global scaling. This is the narrow claim implemented by STRUCT-001.

It says something about the expressions under the declared transformation group. It says nothing about the complete generating systems.

### Level B — invariant-family equivalence

Two sets of polynomial invariants can span the same rational vector space even when their supplied bases differ. STRUCT-002 compares their exact rational row spaces, modulo the declared variable permutations.

This is stronger than pairing individual invariants, but it still compares invariant families rather than complete equations of motion.

### Level C — relation-preserving dynamical equivalence

For autonomous systems

\[
\dot{x}=F(x), \qquad \dot{y}=G(y),
\]

and an invertible coordinate map \(x=\phi(y)\), the vector fields correspond when

\[
F(\phi(y))=D\phi(y)G(y).
\]

For the first implementation, restrict \(\phi(y)=Ay\), where \(A\) is an explicitly supplied invertible matrix over \(\mathbb{Q}\). The condition becomes

\[
F(Ay)=A G(y).
\]

This is an exact polynomial identity. It compares the complete vector fields under the declared coordinate map, not just selected invariants.

## What STRUCT-003 implements

The first verifier accepts:
- a source polynomial vector field \(F\) in variables \(x\);
- a target polynomial vector field \(G\) in variables \(y\);
- a supplied invertible rational matrix \(A\), declaring \(x=Ay\).

It exactly expands and checks each coordinate of \(F(Ay)-AG(y)\) over \(\mathbb{Q}\).

Statuses:
- `EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP`: all exact polynomial residuals are zero.
- `NOT_EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP`: at least one exact residual is nonzero.
- `UNRESOLVED_BUDGET`: exact expansion exceeded the declared intermediate-term budget.

The matrix is a witness supplied by the caller. STRUCT-003 does not discover the matrix. It rejects singular matrices and floating-point entries. Its exact residuals make a negative result inspectable.

## Explicit non-goals and limits

The initial verifier does not support:
- affine translations;
- nonlinear coordinate changes;
- time rescaling;
- dimension-changing reductions or embeddings;
- variable-specific unit semantics;
- constrained state spaces, boundary conditions, or hybrid events;
- non-polynomial or non-autonomous vector fields;
- rough coefficients, weak/distributional PDE solutions, or analytic solution-space equivalence.

An algebraic coordinate conjugacy is not automatically a physical equivalence. Scientific interpretation additionally requires a semantic envelope specifying variable meanings, dimensions/units, admissible states, parameters, constraints, forcing, and boundary/initial conditions.

The exact checker verifies the supplied mathematical claim; it is not a transformation-discovery engine.

## Revised development sequence

1. **STRUCT-002:** finish exact invariant-family comparison, with clean CI and careful mapping-witness semantics.
2. **STRUCT-003:** implement exact verification under a supplied invertible rational linear map.
3. **STRUCT-003 validation:** known-equivalent positive cases, changed-parameter negative cases, singular-map rejection, and explicit resource-exhaustion tests.
4. **STRUCT-004:** add bounded transformation discovery only for finite, justified classes (for example signed permutations or bounded rational diagonal maps). Never search an unbounded transformation class while claiming completeness.
5. **STRUCT-005:** introduce a semantic envelope for units, physical roles, constraints, and model assumptions.
6. **XFER-001:** only then run a preregistered cross-domain transfer study against target-only discovery, matched-compute baselines, random/degree-matched mappings, and negative controls.
7. **NOVEL-001:** investigate genuinely new structural relationships only after exact verification and independent scientific validation are in place.

## Required experimental discipline

- Generate positive controls from explicit invertible transformations and keep the transformation witnesses hidden from the discovery arm.
- Use negative controls that alter dynamics while preserving superficial algebraic features.
- Freeze source/target systems, allowed transformations, resource budgets, and acceptance criteria before target evaluation.
- Separate a verification result from a discovery result: a checker can verify a witness without discovering it.
- Report false-match rates, unresolved rates, resource costs, and independent verification outcomes.
- Do not claim cross-domain transfer unless it improves over matched target-only baselines on frozen targets.

## Architecture principle

UMSD should compare increasingly rich mathematical objects in a controlled hierarchy:

**expressions → invariant families → complete dynamical relations → semantic scientific models → cross-domain transfer.**

Each level must preserve the evidence from the previous level without silently promoting its claims. The system should return unresolved whenever the declared transformation class, resource budget, or available semantics do not justify a definitive verdict.
