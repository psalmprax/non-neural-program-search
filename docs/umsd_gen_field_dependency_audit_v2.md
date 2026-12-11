# UMSD-GEN-001 transitive Lean candidate-field dependency audit v2

**Status:** bounded local-helper dependency closure implemented and tested on the research branch.  
**Scope:** generated candidate structure-field projections used by Lean proof terms in the `UMSDGenVerification` namespace.

## Motivation

The v1 audit inspected only constants directly present in a theorem's stored proof expression. It rejected any local helper theorem reference because it could not see through that helper. This was safe against silent under-reporting, but prevented modular proof development and could not report the candidate fields used by a theorem that delegated to one or more local helper declarations.

## New command

```lean
#umsd_assert_candidate_fields_transitive theoremName => [expected_field_projection_names]
```

The command recursively expands each accessible declaration referenced below `UMSDGenVerification`, collects generated `CandidateStructure.law_*` projection constants, deduplicates them, and compares the resulting set to the explicitly expected field set.

The reference verifier now contains a deliberately nested helper chain:

`group_left_cancel_through_helper_two`
→ `group_left_cancel_through_helper_one`
→ `group_left_cancel_from_fields`

The transitive audit must recover exactly:

- `AX-ASSOC`
- `AX-LEFT-UNIT`
- `AX-LEFT-INVERSE`

The original direct-only command remains available and is still used for the two generic reference proofs whose proof bodies contain the field projections directly.

## Fail-closed boundaries

The new command expands local declarations under the approved `UMSDGenVerification` namespace only. It rejects a local declaration when Lean's environment does not expose an inspectable value. This means an opaque local helper or local axiom cannot be silently treated as having no additional candidate dependencies.

It does **not** recursively inspect imported/global Mathlib declarations. Candidate structure fields are parameters to those generic helper declarations, not references hidden inside arbitrary imported global constants. Global Lean axioms remain a separate check reported with `#print axioms`.

The audit is syntactic dependency closure over accessible proof values. It is not a minimal dependency proof: a referenced field may be logically redundant, and a different proof may use fewer fields. It does not establish logical independence, consistency, theorem novelty, or semantic necessity.

## Negative controls

`formal/umsd-lean/scripts/test_field_dependency_audit_fail_closed.py` runs two temporary Lean modules after the package build:

1. an intentionally incomplete expected field set, which must fail with a dependency mismatch;
2. a local axiom-backed helper with no inspectable proof value, which must be rejected.

These scratch inputs are created in a temporary directory, are not committed to the Lean library, and are not promoted proof artifacts. No `sorry` or `admit` is used by the verifier implementation.

Both the dedicated UMSD Lean workflow and Core CI run this negative-control script after the Lean package build.

## Assurance status

This is a bounded improvement over direct-only auditing. It supports nested helper theorem/definition chains within the explicitly approved local namespace and fails closed on uninspectable local dependencies. It remains a limited proof-term inspection tool, not a fully general Lean dependency-closure or logical-independence system.
