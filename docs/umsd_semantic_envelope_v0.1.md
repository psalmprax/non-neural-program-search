# UMSD-STRUCT-005 — Typed scientific-model semantic envelope

**Status:** implemented and merged as PR #21; Core and QPhase CI passed. PR #34 extends exact rational operation budgeting through the STRUCT-003 prerequisite and SI-scaled coordinate-matrix construction; Core validation pending.  
**Date:** 10 December 2026  
**Module:** \`src/umsd/semantic_envelope.py\`

## Objective

Prevent exact algebraic dynamical equivalence from being silently promoted to scientific-model equivalence.

STRUCT-003 verifies whether complete polynomial vector fields are related by a supplied invertible rational linear map. STRUCT-005 adds a conservative metadata gate: declared physical dimensions, quantity-kind labels, and model-context tags must also be compatible.

The result is called **semantic metadata compatibility**, not physical equivalence.

## Typed variables and units

Each state variable is declared with:
- its exact variable name;
- a caller-supplied quantity-kind identifier (for example, position, velocity, concentration);
- seven rational exponents in the fixed SI base-dimension order;
- a display unit label;
- a positive exact rational multiplier converting one numeric unit to SI magnitude.

The SI exponent order is:

1. length;
2. mass;
3. time;
4. electric current;
5. thermodynamic temperature;
6. amount of substance;
7. luminous intensity.

For example, length has signature \((1,0,0,0,0,0,0)\), time has \((0,0,1,0,0,0,0)\), and velocity has \((1,0,-1,0,0,0,0)\).

The metadata is supplied by the caller. UMSD does not parse unit strings or infer quantity kinds. The unit scale is restricted to positive rational values in this version.

## Model-context envelope

A model envelope contains:
- model identifier and domain label;
- exactly one semantic descriptor per state variable;
- assumption tags;
- constraint tags;
- forcing tags;
- parameter-family/signature tags;
- admissible-state-set tags;
- boundary/initial-condition tags.

Context tags are opaque stable identifiers. The implementation requires exact equality of each tag category; it does not interpret natural-language descriptions or transform constraints into a new coordinate system. Critically, equal constraint or admissible-state tags do not prove that the coordinate map preserves the underlying sets. A sign flip can reverse a half-space while the opaque labels remain equal. STRUCT-006 adds a separate explicit linear-constraint set check.

Different domain labels are allowed and retained as provenance. A domain-label difference neither proves nor disproves correspondence.

## Adjudication

API:

\`adjudicate_semantic_correspondence(source, target, A, source_semantics, target_semantics)\`

The function performs two ordered checks:

1. Call the independent STRUCT-003 verifier and require the exact vector-field identity

   \[
   F(Ay)=A G(y).
   \]

2. Only after the exact dynamical map passes, check each nonzero matrix entry \(A_{ij}\). It may connect source variable \(x_i\) to target variable \(y_j\) only when their declared SI dimension signatures and quantity-kind identifiers are identical. The assumption, constraint, forcing, parameter, admissible-state, and boundary/initial tags must also match exactly. The source and target independent time-unit-to-SI scales must also match because the verified conjugacy does not rescale time.

The result includes the exact dynamical referee result, every nonzero variable-mapping edge, and the SI-scaled coordinate matrix

\[
B_{ij}=\frac{s_i^{(x)}}{s_j^{(y)}}A_{ij},
\]

where \(s_i^{(x)}\) and \(s_j^{(y)}\) are the caller-declared numeric-unit-to-SI scales. This makes unit conversion explicit rather than comparing display labels alone.

## Status semantics

- \`SEMANTIC_METADATA_COMPATIBLE\`: the exact dynamical identity passed and all declared metadata checks passed.
- \`SEMANTIC_METADATA_INCOMPATIBLE\`: the exact dynamical identity passed, but at least one dimension, quantity-kind, or context-tag check failed.
- \`DYNAMICAL_MAP_NOT_VERIFIED\`: the STRUCT-003 checker did not produce an exact positive result; semantic compatibility is not adjudicated.

An unresolved polynomial-expansion or rational coefficient-bit budget remains unresolved. It is never converted into a semantic pass or a non-equivalence claim. The caller may configure `max_coefficient_bits` (default 16,384) and `max_arithmetic_operations` (default 1,000,000). Both ceilings are passed into STRUCT-003. The semantic layer then creates its own exact-rational budget for the SI-scaled coordinate matrix, checking every matrix product/division and returning `SEMANTIC_METADATA_UNRESOLVED_ARITHMETIC_BUDGET` if the operation ceiling is exhausted. This semantic-layer counter is separate from the STRUCT-003 counter.

## Scope boundaries

A passing result establishes only consistency of the supplied mathematical map with the supplied metadata. It does not prove that:
- the caller's quantity-kind labels are true or complete;
- unit scales were entered correctly;
- the scientific models contain the same omitted physics;
- all physical constraints or constitutive assumptions have been encoded;
- two different scientific domains are physically interchangeable.

This version does not automatically transform parameter values, constraints, admissible state domains, forcing functions, time coordinates or boundary conditions. It requires their opaque tags to match exactly. Parameter tags identify declared parameter families/signatures only; they do not carry a complete parameter schema or transformation law. It does not support affine/nonlinear coordinate maps, time rescaling, dimension-changing maps, non-polynomial systems, or non-autonomous/rough PDE solution theories.

The envelope is deliberately conservative. STRUCT-006 now adds an independent, bounded check for finite conjunctions of rational non-strict affine half-spaces and affine equalities. This does not interpret or replace opaque tags, and it is not a general polyhedral-equivalence algorithm. A controlled quantity ontology and validated unit registry remain future work.

## Tests

Synthetic tests cover:
- cross-domain metadata compatibility under a verified map;
- exact metre/centimetre unit-scale conversion in the returned SI coordinate matrix;
- dimension mismatch;
- same-dimension but different quantity-kind identifiers;
- mismatched model assumptions;
- blocking semantic checks when the dynamical map is not exactly verified;
- variable descriptor ordering independent of vector-field coordinate order;
- invalid dimension signatures, unit scales, duplicate variables/tags, and missing variable declarations;
- semantic-layer SI arithmetic-operation exhaustion and successful operation-count reporting.

These tests validate the implementation contract. They do not establish physical truth or empirical cross-domain transfer.

## Next gate

Next, validate STRUCT-006 against frozen positive/negative domain fixtures and an independent exact polyhedral checker. Equal opaque tags must never be treated as evidence that the underlying domain is preserved.


### Time-coordinate restriction

A polynomial vector field is a derivative with respect to an independent time coordinate. If source and target time units differ by a scale factor, the vector fields require an accompanying time rescaling. STRUCT-003 does not implement that transformation. Therefore STRUCT-005 stores `time_unit_label` and exact positive `time_unit_to_si_scale` in each model envelope and accepts semantic metadata only when the two SI time scales are equal. A different scale is reported explicitly as `time_unit_mismatch`; the checker does not try to repair it by changing the vector-field witness.
