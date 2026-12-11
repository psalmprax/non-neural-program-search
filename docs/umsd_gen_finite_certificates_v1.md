# UMSD-GEN-001 Lean-checkable finite countermodel certificates

**Status:** bounded witness-to-Lean certificate generation implemented on the research branch; the Python search remains a proposer, and Lean checks each selected witness.

## Purpose

The finite-model searcher enumerates operation tables and evaluates candidate formulae in Python. That is a useful bounded proposer, but the Python evaluator is not itself the final referee. A bug in the evaluator could produce a false countermodel verdict.

This certificate layer takes one serialized countermodel and asks Lean to reconstruct the finite structure and verify it independently:

1. Validate the candidate package and the countermodel's exact carrier and symbol inventory.
2. Check that every constant value and every function-table value lies in the finite carrier.
3. Require a complete function table, with every input tuple present exactly once in the canonical lexicographic order.
4. Translate the table into total functions over Fin n.
5. Prove each candidate axiom for those functions using Lean.
6. Instantiate the imported generated candidate structure using those functions and proofs.
7. Prove that the selected generated consequence proposition is false for that exact instance.
8. Record whether the candidate labelled the consequence as a conjecture or a proved theorem. A countermodel against `proved_theorem` metadata is marked `PROVED_THEOREM_CONFLICT`; it is not silently described as an ordinary conjecture refutation.
9. Compile the generated module in the pinned Lean project.

The Python finite-model search is not trusted to establish whether the supplied witness is a model. Lean proves the axioms and the refutation. The search process still proposes which witness and consequence to check.

## CI control

The current positive/negative control uses the Semigroup reference package on a two-element carrier:

- Candidate axiom: associativity.
- Finite interpretation: the binary operation is constantly zero.
- Candidate consequence: existence of a right identity.
- Lean checks associativity for the generated operation table and proves that no element of the two-element carrier is a right identity.

This is a concrete countermodel to the statement that associativity alone forces a right identity. It is an expected mathematical negative control, not a discovery result.

## Generated artefacts and command sequence

CI generates these files in the Lean project workspace:

- /tmp/umsd-gen-semigroup-search.json: bounded Python search result containing the witness.
- formal/umsd-lean/UmsdLean/GeneratedFiniteChecks.lean: generated Lean certificate imported by the top-level UmsdLean.lean.

Run from the repository root:

~~~sh
PYTHONPATH=src python3 src/umsd/finite_models.py src/fixtures/umsd_generative_candidates_v1.json --candidate-id GEN-ALG-SEMIGROUP-REF-001 --min-carrier-size 2 --max-carrier-size 2 --output /tmp/umsd-gen-semigroup-search.json

PYTHONPATH=src python3 src/umsd/lean_finite_certificate.py src/fixtures/umsd_generative_candidates_v1.json /tmp/umsd-gen-semigroup-search.json --candidate-id GEN-ALG-SEMIGROUP-REF-001 --consequence-id CONJ-SEMIGROUP-RIGHT-IDENTITY-EXISTS --output formal/umsd-lean/UmsdLean/GeneratedFiniteChecks.lean
~~~

Generate the candidate declarations first, then run the certificate commands, then run lake build inside formal/umsd-lean.

## Additional post-hoc semigroup countermodel control

The CI also imports `src/fixtures/umsd_gen_posthoc_square_commutation_v1.json` into the separate module `GeneratedPosthocSquareCandidate.lean`. It searches the complete set of two-element binary operation tables under associativity and emits `GeneratedPosthocSquareChecks.lean`. This refutes the proposed identity `(x*x)*(y*y) = (y*y)*(x*x)`, which survived the original finite training and held-out examples.

The candidate corpus and generated module are separate from the frozen proposer-observation split. The control is explicitly post-hoc and does not change the original preregistered result. The certificate generator accepts a validated `--candidate-module` argument so the generated proof imports the exact Lean module created from this separate candidate corpus.

## Fail-closed validation

The generator rejects:
- a candidate/result ID mismatch or an unknown consequence;
- a result without FINITE_MODEL_FOUND and the selected COUNTERMODEL_FOUND verdict;
- a declared consequence status or proof-metadata assessment that disagrees with the candidate corpus and returned witness;
- a carrier outside the recorded search bounds;
- an incorrect carrier list or nontriviality flag;
- missing, duplicated, reordered, or unknown symbols;
- incorrect function arity, missing table rows, non-canonical input tuples, or outputs outside the carrier;
- unsupported candidate extensions, maps, equivalences, or derived constructions;
- duplicate JSON keys, floating-point values, and non-standard JSON constants.

Each generated certificate's declarations are placed under a deterministic namespace derived from the candidate ID, consequence ID, candidate-corpus digest, and search-result digest. Separate candidate corpora may reuse symbol and axiom IDs, so namespace isolation prevents both direct declaration collisions and collisions in Lean's tactic-generated auxiliary declarations when multiple certificates are imported together.

The generated Lean file records SHA-256 digests of the exact candidate corpus and search-result bytes. It also emits a small string-valued metadata assessment into the generated module. For a `proved_theorem` label, the certificate records `PROVED_THEOREM_CONFLICT` when the selected witness falsifies that proposition. The source proof artifact is still not imported, authenticated, or independently checked by this step. These digests identify the source artifacts; they do not prove that the Python generator is correct.

## Assurance boundary

A successful Lean build establishes, for the explicit finite interpretation encoded in the certificate, that:
- every axiom field of the generated candidate structure is inhabited by a kernel-checked proof; and
- the selected predicted consequence is false in that same structure.

This is stronger than accepting the Python evaluator's Boolean verdict. If the candidate labels the consequence `proved_theorem`, the generated certificate also records that its finite witness conflicts with the proof-status metadata under the encoded formalization. That is a falsification signal, not authentication or a scope review of the external proof reference. It is still bounded:

- It does not prove that the Python search enumerated every interpretation or stopped correctly.
- It does not prove minimality of the countermodel or absence of other models.
- It does not prove general inconsistency, theoremhood, independence, novelty, or empirical transfer.
- The candidate importer and certificate generator remain part of the trusted translation boundary. Lean checks the propositions and witness encoded by their outputs; it does not prove the Python programs correct.

A countermodel proves that the specified consequence does not follow from the specified axioms under the stated formalization, because one structure satisfies all those axioms and falsifies that consequence. Any broader interpretation must be reviewed separately.
