# UMSD-GEN-001 first mathematical verifier controls

**Status:** verifier controls and a bounded direct candidate-field dependency audit implemented in Lean; these are known-reference checks, not discoveries.

## What is checked

The module \`formal/umsd-lean/UmsdLean/GenReferenceChecks.lean\` builds directly on the generated candidate types from schema/importer v1.

1. **Monoid model:** natural numbers with addition and zero form an explicit inhabited model of the recorded monoid candidate package.
2. **Monoid consequence:** for an arbitrary instance of the generated monoid structure, uniqueness of a two-sided identity is derived from the left-identity hypothesis for the proposed element and the candidate's right-identity field.
3. **Group model:** integers with addition, zero and negation form an explicit inhabited model of the recorded group candidate package.
4. **Group consequence:** left cancellation is derived for an arbitrary candidate group from associativity, left identity and left inverse. The proof does not use commutativity or the right-inverse field.
5. **Semigroup negative control:** natural numbers with \(x \star y = x+y+1\) satisfy associativity but have no right identity. This is a countermodel to any claim that associativity alone guarantees an identity element.

The theorems use the generated structure-field names directly. The \`#print axioms\` reports list global Lean axioms for the proof constants; they do not automatically extract a minimal dependency trace of candidate structure fields. The source proofs make their field dependencies explicit, but a separate machine-checked field-dependency reporter is still required.

## Interpretation

These controls establish that the three hand-authored reference packages can be represented and instantiated in Lean, and that two selected consequences follow from the corresponding fields in every instance of the encoded structures. The negative semigroup model confirms that the semigroup axiom package does not itself force an identity element.

They do **not** show that any of these structures is new, that the system discovered them, or that its definition-search mechanism works. They are conventional, manually supplied reference structures used to validate the representation and proof pipeline. They do not prove axiom independence, minimality, or a general consistency theorem for arbitrary generated packages.

The bounded enumerative checker is documented separately in [UMSD-GEN-001 finite-model search v1](umsd_gen_finite_models_v1.md). It returns countermodels or bounded no-countermodel results; it does not replace these Lean proofs.

## Local build

From the repository root:

\`\`\`sh
PYTHONPATH=src python3 src/umsd/lean_import.py src/fixtures/umsd_generative_candidates_v1.json --output formal/umsd-lean/UmsdLean/GeneratedCandidates.lean
cd formal/umsd-lean
lake build
\`\`\`

The formal library imports the generated candidate module and these verifier controls. CI regenerates the JSON-derived module before the Lean build.

## Next requirements

Before connecting an axiom proposer, extend the direct field audit into a tested transitive dependency-closure mechanism for approved helper theorems and add proof-artifact intake that verifies artifacts rather than trusting metadata. Continue to reject unapproved global axioms and admitted proofs in promoted artifacts, and integrate finite-model witnesses with proof obligations. The current direct audit covers only the two generic reference theorems; it does not prove axiom independence or minimality. Extending beyond equality-only schema v1.1 requires a separately reviewed logic/schema version.


## Direct structure-field dependency audit

The Lean command `#umsd_assert_candidate_fields` now checks the direct candidate axiom-field projection constants in the elaborated proof values for:
- `monoid_two_sided_identity_unique_from_fields`: `AX-RIGHT-UNIT`;
- `group_left_cancel_from_fields`: `AX-ASSOC`, `AX-LEFT-UNIT`, and `AX-LEFT-INVERSE`.

It compares the proof-expression references with the expected field set and fails the build if they differ. It refuses helper-theorem references in the local `UMSDGenVerification` namespace rather than silently dropping their dependencies. This is not a general transitive proof dependency closure and does not establish that the used axioms are logically necessary. See [the audit specification](umsd_gen_field_dependency_audit_v1.md).
