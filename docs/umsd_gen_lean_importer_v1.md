# UMSD-GEN-001 JSON-to-Lean importer v1

**Status:** bounded importer implemented on the research branch; verifier and discovery engine remain future work.

## Purpose

This slice connects the versioned candidate representation to Lean 4 for the restricted one-sorted first-order equality fragment with logical negation. It is an importer, not a proof-producing search algorithm.

Run from the repository root:

    PYTHONPATH=src python3 src/umsd/lean_import.py \
      src/fixtures/umsd_generative_candidates_v1.json \
      --output formal/umsd-lean/UmsdLean/GeneratedCandidates.lean

The generated module is a build product. CI regenerates it from the candidate corpus before invoking Lake and Lean.

## Translation contract

- One carrier sort is represented by a Lean type parameter α : Type u.
- The schema's non-empty-carrier declaration is represented by a carrier_nonempty : Nonempty α field in the candidate structure.
- Each constant symbol becomes an α-valued structure field.
- Each n-ary function symbol becomes a curried Lean function field α → ... → α.
- The formula grammar supports equality, negation, conjunction, disjunction, implication, and universal/existential quantification. Negation is translated to Lean's logical negation (¬).
- Each JSON axiom becomes a proposition-valued structure field. It is an assumption carried by any instance of the structure, not a global Lean axiom.
- Each predicted consequence becomes a def with result type Prop, taking a candidate structure as input. The importer does not emit a theorem or proof term.
- A consequence whose input metadata says proved_theorem is still emitted only as a proposition. The external proof reference is not imported or trusted by this tool.
- The generated header records the SHA-256 digest of the exact source corpus bytes.

Identifier encoding is deterministic and includes a digest suffix to prevent collisions when punctuation is normalized. Schema values are never interpolated into Lean comments or raw identifiers.

## Explicit non-support

Importer v1 rejects non-empty definition extensions, maps, equivalences, or derived constructions. The candidate schema can record these elements, but v1 does not yet know how to translate or verify their semantics. It fails closed rather than silently dropping them.

Multi-sorted logic, non-equality relations, partial functions, higher-order/dependent types, arbitrary universes, map laws, theorem proof-artifact verification, axiom dependency extraction, finite-model checks and discovery/search are not supported.

## What this does not prove

A generated structure type may be uninhabited. A successful Lean build proves that the generated declarations are well-typed; it does not prove that the candidate admits a model, is consistent in a stronger metatheoretic sense, is nontrivial, or is new. The structure fields express the candidate axioms as requirements on an instance. A consequence declaration is just a proposition, not evidence that it follows.

The next slice is the verifier: construct explicit reference instances, prove the reference consequences in Lean, inspect axiom dependencies, and add positive/negative compilation controls. Only then should a proposer or countermodel engine be connected.


Schema v1.1 includes a fourth manually authored reference package, `NontrivialGroup`, with an existential disequality axiom. The importer translates this axiom into a Lean proposition-valued structure field but does not prove it or supply a model automatically.
