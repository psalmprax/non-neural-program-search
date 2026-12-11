# UMSD frozen cross-domain control fixtures — v1

**Fixture set:** `UMSD-FROZEN-XDOMAIN-001`  
**Data:** `src/fixtures/umsd_frozen_cross_domain_v1.json`  
**Regression test:** `src/test_umsd_frozen_cross_domain_fixtures.py`  
**Status:** synthetic control set; **independent human review pending**  
**Intended use:** deterministic calibration of exact UMSD adjudication gates, not a transfer benchmark.

## 1. Scope and provenance

This fixture set is an intentionally small, hand-readable collection of exact rational controls for the chain:

1. supplied-map polynomial-vector-field conjugacy (STRUCT-003);
2. declared unit, dimension, quantity-kind and context compatibility (STRUCT-005);
3. exact state-domain equality and rational counterexample generation (STRUCT-006/009);
4. proposal and independent verification of bidirectional Farkas certificates (STRUCT-007/008).

All coefficients, unit scales, map entries and domain bounds are exact integers or rational pairs `[numerator, denominator]`. There are no floating-point coefficients, sampled trajectories, externally observed data, fitted parameters or external scientific datasets.

The first positive control starts from one normalized logistic polynomial model and writes it in two familiar mathematical vocabularies: population growth as a percentage of carrying capacity, and autocatalytic conversion as a fraction of a closed total pool. The two representations are related by construction. They are **not independently derived empirical models**. Passing this fixture means the exact software gates handle a known coordinate/unit change correctly; it does not demonstrate that ecology and chemical kinetics are physically interchangeable, that UMSD discovered the equation, or that knowledge transferred between independent scientific tasks.

Fixture-set status remains `SYNTHETIC_CONTROL_PENDING_HUMAN_REVIEW` until a reviewer independent of the implementation inspects the assumptions, interpretation, constraints and expected outcomes. The set must not be used as evidence in a paper, as a hidden target holdout, or as the basis for a cross-domain performance claim before that review and a separate preregistration.

## 2. Positive control POS-001 — normalized logistic form

The source state (x) is a numerical population level expressed in percentage points of carrying capacity:

[
\dot x=x-\frac{x^2}{100}, \qquad 0\leq x\leq 100.
]

The target state (y) is the corresponding normalized fraction used for a closed-pool autocatalytic conversion:

[
\dot y=y-y^2, \qquad 0\leq y\leq 1.
]

The declared coordinate map is

[
x=100y, \qquad A=(100).
]

The exact dynamical identity is

[
F(100y)=100y-100y^2=100(y-y^2)=A G(y).
]

Both state quantities are declared dimensionless. The source numeric unit is a percentage of capacity with exact SI-fraction scale (1/100); the target numeric unit is a fraction with scale (1). Both use seconds as the independent time unit. The induced SI-scaled state matrix is therefore

[
\frac{1}{100}\,A\,1=1.
]

The models carry the same declared single-state, autonomous, closed-pool, zero-forcing and normalized-unit-interval context tags. Their domain labels differ for provenance only. Those tags are caller-supplied declarations, not machine-verified scientific facts.

The target polyhedron includes a redundant upper bound (y\leq2). This checks that the exact domain referee accepts equivalent but differently represented conjunctions rather than requiring identical atom lists.

Expected results:
- STRUCT-003: `EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP`;
- STRUCT-005: `SEMANTIC_METADATA_COMPATIBLE`, SI-scaled matrix ((1));
- STRUCT-009: `POLYHEDRA_EQUIVALENT`;
- STRUCT-008 followed by STRUCT-007: `FARKAS_PROPOSALS_FOUND` and `FARKAS_DOMAIN_PRESERVED`.

## 3. Second positive control POS-002 — two-state scale and permutation

The second positive control checks a non-scalar map. The source system is:

```text
dx1/dt = -x1
dx2/dt = -2*x2
```

The target system is:

```text
dy1/dt = -2*y1
dy2/dt = -y2
```

The declared map is:

```text
[x1]   [0  2] [y1]
[x2] = [3  0] [y2]
```

It permutes the state roles and scales them by different rational factors. Both states in both models are deliberately assigned the same dimensionless quantity-kind and context declarations. The source numeric unit scales are 1/2 and 1/3, while the target scales are both 1, so the SI-scaled map is the exact permutation matrix:

```text
[0  1]
[1  0]
```

The source state box is `0 <= x1 <= 2, 0 <= x2 <= 3`; the target state box is `0 <= y1 <= 1, 0 <= y2 <= 1`. These boxes are exactly mapped into each other. The fixture checks the same four proof gates as POS-001, including bounded Farkas proposal and separate verification.

POS-002 remains a constructed mathematical control. It does not assert that the domain labels describe independently measured systems or that a transfer algorithm discovered the map.


## 4. Negative controls

| Fixture | Perturbation | Expected gate |
|---|---|---|
| NEG-DYN-001 | Change the target quadratic coefficient from (-1) to (-3/2), keeping the supplied map and metadata fixed. | STRUCT-003 returns `NOT_EQUIVALENT_UNDER_SUPPLIED_LINEAR_MAP`; STRUCT-005 refuses a semantic verdict because dynamics did not pass. |
| NEG-SEM-KIND-001 | Keep the exact vector fields, map, dimensions, units and context fixed, but change the target quantity-kind identifier. | STRUCT-003 passes; STRUCT-005 returns `SEMANTIC_METADATA_INCOMPATIBLE`. |
| NEG-SEM-CONTEXT-001 | Keep the exact vector fields and dimensions fixed, but change the declared assumption from closed pool to open pool. | STRUCT-003 passes; STRUCT-005 returns `SEMANTIC_METADATA_INCOMPATIBLE`. |
| NEG-DOMAIN-001 | Keep dynamics and all opaque metadata tags fixed, but tighten the target state interval to (0\leq y\leq9/10). | STRUCT-005 still reports compatibility of the supplied metadata declarations; STRUCT-009 returns `POLYHEDRA_NOT_EQUIVALENT` with an exact rational witness. |

NEG-DOMAIN-001 is particularly important. Equality of opaque constraint/admissible-state tags cannot prove equality of the underlying sets. The exact polyhedral check must independently detect that a source state maps into the wider source interval but violates the tightened target bound. The test re-evaluates the returned witness against the original source and target constraints.

## 5. Review and freeze protocol

Before treating v1 as a research fixture set rather than a software regression set, an independent reviewer should confirm:

- the two verbal interpretations in POS-001 are fair descriptions of the single constructed normalized logistic form;
- POS-002's two-state variable permutation and scale/unit declarations are consistent;
- the percentage-to-fraction unit conversion and time units are correct;
- the closed-pool/zero-forcing/normalized-interval assumptions are stated consistently;
- the redundant target inequality and tightened-domain mutation have the intended set-theoretic meanings;
- each expected result follows from the equations and proof obligations, not from assumptions copied from implementation internals.

Record reviewer name, date, findings and any approved revision in a new versioned review record. Do not silently edit v1 after it has been used in any experiment. A substantive revision creates v2, with a new fixture identifier, commit and review.

## 6. What this set does not establish

This control set does not establish:
- that two independently measured scientific systems obey the same law;
- physical or causal equivalence between population ecology and chemical kinetics;
- discovery from raw observations;
- robustness under noise, missing data or derivative estimation;
- novel mathematics;
- out-of-domain generalization or transfer improvement;
- superiority to SINDy, PDE-FIND, LLMs, symbolic regression or domain-specific discovery methods.

Those questions require independently sourced and reviewed models, frozen data digests, hidden target laws, preregistered baselines and an evaluation protocol separate from this regression fixture set.
