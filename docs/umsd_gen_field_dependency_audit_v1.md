# UMSD-GEN-001 direct Lean candidate-field dependency audit v1

**Status:** direct proof-term field audit implemented for two hand-authored reference theorems; not a general transitive proof-dependency analyser.

## Purpose

The earlier `#print axioms` reports global Lean axioms used by a theorem. It does not answer which candidate axiom fields a particular proof uses.

This audit adds a separate Lean command:

`#umsd_assert_candidate_fields theoremName => [expected_field_projection_names]`

The command:
1. Reads the stored elaborated proof value from Lean's environment.
2. Collects the constants directly occurring in that proof expression.
3. Identifies generated `CandidateStructure.law_*` projection constants.
4. Compares their field names to an explicit expected set.
5. Fails Lean compilation if the sets differ.
6. Refuses a proof that delegates to another declaration in the `UMSDGenVerification` namespace, because v1 does not recursively expand helper theorem bodies.

The audit is generated from the proof expression, not from comments or candidate `uses_axioms` metadata.

## Current assertions

| Generic Lean proof | Candidate axiom fields directly referenced |
|---|---|
| Monoid two-sided identity uniqueness | `AX-RIGHT-UNIT` |
| Group left cancellation | `AX-ASSOC`, `AX-LEFT-UNIT`, `AX-LEFT-INVERSE` |

These lists match the intended proof derivations:
- Identity uniqueness combines the candidate's right-identity law with the proposed element's left/right identity hypotheses.
- Left cancellation uses associativity, left identity, and left inverse; it does not use commutativity, right identity, or right inverse.

## Exact interpretation

The audit establishes which generated candidate axiom projection constants occur directly in the stored proof term for these two checked theorems. It does **not** establish that each field is logically necessary, that no alternative proof can use fewer fields, or that the axiom set is independent. A proof may use a redundant field. Logical independence requires separate model constructions or formal independence arguments.

The command does not compute a complete transitive dependency closure through arbitrary helper theorems and opaque declarations. It rejects helper-theorem references under the local `UMSDGenVerification` namespace and is currently applied only to the two generic proofs whose bodies contain the field projections directly. Extend it only with explicit tests for helper traversal and opaque-proof handling.

## Global axiom boundary

The existing `#print axioms` statements remain in place. They report the global Lean axioms on which each proof depends (for example, axioms introduced by imported libraries or classical reasoning). The candidate-field audit and global-axiom audit answer different questions; neither proves consistency or independence of the candidate axioms.

## CI

The assertions live in `formal/umsd-lean/UmsdLean/GenReferenceChecks.lean`, which is compiled by the pinned Lean workflow and the Core workflow. A changed proof that starts using an additional candidate axiom field causes the Lean build to fail until the expected dependency record is reviewed and updated.


## v2 extension

The direct-only command remains available. A separately implemented bounded extension now expands nested local declarations under `UMSDGenVerification` and checks their candidate-field closure. See [UMSD-GEN-001 transitive Lean candidate-field dependency audit v2](umsd_gen_field_dependency_audit_v2.md). The extension fails closed when a local declaration has no inspectable value and does not recurse into arbitrary imported/global declarations.
