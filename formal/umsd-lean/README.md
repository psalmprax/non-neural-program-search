# UMSD Lean verification

This project supplies a kernel-checked formal layer for the synthetic controls
in UMSD fixture set `UMSD-FROZEN-XDOMAIN-001`.

## What is proved

- POS-001: the exact rational logistic coordinate identity under the fixture's
  supplied map; equivalence of the source and target intervals, including the
  redundant target inequality; and the SI-scaled coordinate map.
- POS-002: exact two-state linear conjugacy, a two-sided inverse for the supplied
  rational scale/permutation map, exact mapped-box equivalence, and its SI map.
- NEG-DYN-001: a rational counterexample for the altered quadratic coefficient.
- NEG-SEM-KIND-001 and NEG-SEM-CONTEXT-001: incompatibility of the supplied
  quantity-kind and closed/open context declarations.
- NEG-DOMAIN-001: a concrete rational witness against the tightened target box.
- Expected verdict strings and a Lean theorem binding the fixture ID, AI-only
  review status, delegated-review marker, synthetic provenance kind, absence
  of source data, and explicit false empirical/independent-derivation/transfer
  evidence flags.
- Fail-closed verdict aggregation: missing obligations abstain and disproved
  obligations reject.

## JSON-to-Lean binding

CI runs `scripts/generate_fixture_lean.py --self-test` against the canonical
fixture JSON before invoking Lean. The generator:

1. strictly parses exact rational pairs, rejects duplicate JSON object keys and
   floating-point values, validates model/semantic/domain variable alignment,
   rejects boolean or malformed exponents and duplicate monomials, checks
   positive SI scales, and rejects unsupported polynomial forms, singular
   transformations, unsupported polyhedra and unexpected control IDs;
2. extracts the coefficients, matrices, unit scales, domains, semantic
   declarations and expected statuses from the JSON;
3. verifies the POS-001 and POS-002 SI-scaled matrices against the expected
   matrices in the JSON using exact Python fractions;
4. emits `UmsdLean/FixtureGenerated.lean`, including a SHA-256 digest of the
   exact input JSON bytes; and
5. runs mutation checks so changes to a coefficient, map, domain bound or
   semantic declaration either change the Lean inputs and digest or are
   explicitly rejected; malformed variable alignment, non-positive scales,
   provenance changes, review-status changes, duplicate JSON keys and
   floating-point values are also rejected.

The Lean theorems import these generated values. A one-sided edit to the
fixture therefore cannot leave the old constants in the proof file unchanged.
The Lean build also checks a theorem over the generated provenance fields, so
the recorded AI-only review and non-empirical status are explicit in the
formal artifact. The Lean build fails when a changed value breaks a claimed
identity, semantic equality, expected verdict, provenance assertion or domain
equivalence. Cross-field inconsistencies which the generator can identify are
rejected before Lean runs.

The generated module is a build product and is not edited by hand.

## UMSD-GEN candidate importer

The GEN-001 candidate packages are translated separately from the frozen cross-domain fixture generator. From the repository root, run:

```sh
PYTHONPATH=src python3 src/umsd/lean_import.py src/fixtures/umsd_generative_candidates_v1.json --output formal/umsd-lean/UmsdLean/GeneratedCandidates.lean
PYTHONPATH=src python3 src/umsd/finite_models.py src/fixtures/umsd_generative_candidates_v1.json --candidate-id GEN-ALG-SEMIGROUP-REF-001 --min-carrier-size 2 --max-carrier-size 2 --output /tmp/umsd-gen-semigroup-search.json
PYTHONPATH=src python3 src/umsd/lean_finite_certificate.py src/fixtures/umsd_generative_candidates_v1.json /tmp/umsd-gen-semigroup-search.json --candidate-id GEN-ALG-SEMIGROUP-REF-001 --consequence-id CONJ-SEMIGROUP-RIGHT-IDENTITY-EXISTS --output formal/umsd-lean/UmsdLean/GeneratedFiniteChecks.lean
PYTHONPATH=src python3 src/umsd/finite_models.py src/fixtures/umsd_generative_candidates_v1.json --candidate-id GEN-ALG-SEMIGROUP-REF-001 --min-carrier-size 2 --max-carrier-size 2 --output /tmp/umsd-gen-semigroup-search.json
PYTHONPATH=src python3 src/umsd/lean_finite_certificate.py src/fixtures/umsd_generative_candidates_v1.json /tmp/umsd-gen-semigroup-search.json --candidate-id GEN-ALG-SEMIGROUP-REF-001 --consequence-id CONJ-SEMIGROUP-RIGHT-IDENTITY-EXISTS --output formal/umsd-lean/UmsdLean/GeneratedFiniteChecks.lean
```

The generated module contains model structures, with each candidate axiom represented as a structure field. Predicted consequences are emitted as proposition definitions only. Even metadata marked proved_theorem does not become a theorem declaration; the external proof artifact is not checked by this importer. Non-empty map, equivalence, extension and derived-construction metadata cause an explicit import failure.

The finite-model search separately records the candidate's declared consequence status and proof-metadata assessment. A countermodel against a `proved_theorem` label is marked `PROVED_THEOREM_CONFLICT`; no bounded countermodel leaves the external proof metadata `UNVERIFIED_PROOF_METADATA`. The finite certificate preserves that assessment in its generated Lean module. Neither process imports or authenticates the external proof artifact.

## UMSD-GEN direct field-dependency audit

`UmsdLean/FieldDependencyAudit.lean` defines `#umsd_assert_candidate_fields`. It reads the stored Lean proof value, collects directly referenced generated `CandidateStructure.law_*` projection constants, and fails compilation if they do not match an expected field set. It currently audits monoid identity uniqueness (right-identity field only) and group left cancellation (associativity, left identity, left inverse).

The command rejects helper-theorem references in the local verifier namespace rather than pretending to compute their transitive field dependencies. It is not a general transitive proof-dependency analyser, does not verify logical independence, and does not establish that a used field is necessary. `#print axioms` remains a separate global Lean-axiom report. See [the audit specification](../../docs/umsd_gen_field_dependency_audit_v1.md).

## UMSD-GEN reference verifier controls

The module `UmsdLean/GenReferenceChecks.lean` is imported by the top-level
`UmsdLean.lean`. It provides explicit reference instances for the additive
monoid of natural numbers and the additive group of integers, generic proofs
of the stored identity-uniqueness and left-cancellation consequences, and a
negative semigroup control with no right identity. It also runs
`#print axioms` on these proof constants. This reports global Lean axioms;
it is not an automatic minimal structure-field dependency extractor.

See [the verifier control document](../../docs/umsd_gen_reference_verifier_v1.md)
for scope and assurance limits.

## Run locally

From the repository root:

```sh
python3 formal/umsd-lean/scripts/generate_fixture_lean.py --self-test
PYTHONPATH=src python3 src/umsd/lean_import.py src/fixtures/umsd_generative_candidates_v1.json --output formal/umsd-lean/UmsdLean/GeneratedCandidates.lean
cd formal/umsd-lean
lake update
lake exe cache get
lake build
```

The CI workflows run the generator, create the Lake dependency manifest and
compile the project with the pinned Lean 4.19.0 toolchain.

## Post-hoc GEN countermodel control

In addition to the right-identity semigroup control, CI imports the separate post-hoc candidate corpus `src/fixtures/umsd_gen_posthoc_square_commutation_v1.json`, searches the complete size-two semigroup signature under associativity, and generates a second certificate. The top-level Lean project imports `UmsdLean.GeneratedPosthocSquareCandidate` and `UmsdLean.GeneratedPosthocSquareChecks`. The latter checks that the returned associative operation-table structure falsifies the squares-commute identity that survived the original finite-example split.

This is a post-hoc adversarial extension. It does not modify the preregistered observation corpus or its primary outcomes.

## Assurance boundary

Lean checks the propositions formalized here using its kernel. The generator
is part of the trusted computing base for connecting JSON fields to Lean
constants; Python's parser and SHA-256 implementation are not themselves
proved in Lean. The digest identifies the exact input bytes used for each
generated module, but does not constitute a formal proof of the Python
generator's correctness.

The semantic theorems establish equality or inequality of caller-supplied
declarations. They do not prove that the declared scientific interpretation is
true. In particular, Lean cannot decide whether POS-001's fixed-capacity
occupancy interpretation is empirically or scientifically appropriate.

This is verification of a synthetic control set, not evidence of empirical
equivalence, independent cross-domain discovery, or transfer. The recorded
review remains AI-performed; formal proof does not convert it into a human
review.
