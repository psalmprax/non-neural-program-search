# UMSD-GEN-001 candidate representation — schema v1

**Status:** implemented as a bounded representation and validator on the consolidated research branch; not a discovery engine.  
**Schema ID:** `UMSD-GEN-CANDIDATE`  
**Version:** `1.0.0`  
**Scope:** one-sorted, non-empty universal algebras in first-order equality logic.

## Purpose and boundary

This version turns the first item in the UMSD-GEN-001 engineering sequence into a machine-readable artifact. It is intentionally a *representation layer*: it records candidate structures precisely enough for later import, independent review, countermodel work and proof checking. It does not infer a definition, establish that a candidate has a model, prove any consequence, establish independence or consistency, or assess novelty.

Three familiar structures are included as **known reference controls**: semigroups, monoids and groups. Their definitions are hand-authored controls for validating the representation. They are not new discoveries and are not benchmark successes.

## Files

- `schemas/umsd_gen_candidate_v1.schema.json` — JSON Schema Draft 2020-12 structural contract.
- `src/umsd/generative_schema.py` — standard-library loader and stricter semantic well-formedness validator.
- `src/umsd/finite_models.py` — bounded exhaustive finite interpretation and consequence-countermodel search.
- `src/test_umsd_finite_models.py` — positive, negative, and budget-exhaustion tests for the finite search.
- `src/fixtures/umsd_generative_candidates_v1.json` — three canonical reference-control packages.
- `src/test_umsd_generative_schema.py` — positive and adversarial representation tests.

Run from the repository root:

```sh
PYTHONPATH=src python -m umsd.generative_schema src/fixtures/umsd_generative_candidates_v1.json
cd src && python -m pytest test_umsd_generative_schema.py -q
```

## Representation

Each candidate includes:

| Field | Meaning |
|---|---|
| `ambient` | Logic, carrier sort and explicit non-empty-carrier assumption. |
| `signature` | Uninterpreted sorts, constants and typed function symbols. |
| `definition` | Human-readable structure name, primitive symbols and any declared parent candidates. |
| `axioms` | Formulae declared as assumptions. Each must have `kind: axiom`. |
| `maps` | Declared carrier homomorphism records and operation-preservation correspondence. |
| `equivalences` | Declared isomorphism or definitional-equivalence links between forward and inverse maps. |
| `derived_constructions` | Named constructions and the axiom IDs they declare as dependencies. |
| `predicted_consequences` | Formulae under evaluation, separately typed as `conjecture` or `proved_theorem`. |
| `provenance` | Source corpus/references/licence status, extraction method, search grammar, proposer/version, seed, budget and stopping reason. |

The formula grammar is deliberately small: equality, conjunction, disjunction, implication, universal quantification and existential quantification. Terms are bound variables, declared constants, or applications of declared function symbols. The validator checks variable scope, symbol declarations and arity, axiom/consequence separation, consequence-to-axiom references, map/equivalence IDs, and required evidence fields for any item labelled `proved_theorem`. The corpus loader also resolves map endpoints and operation IDs, and checks that declared inverse maps reverse the operation correspondence.

The Python validator is deliberately stricter than JSON parsing: duplicate object keys, floating-point JSON numbers, non-standard constants such as `NaN`, unknown fields, unsupported constructors and malformed references fail closed. For v1, all symbols and quantified variables belong to the single declared carrier sort.

## Important interpretation limits

1. A syntactically valid axiom package is not necessarily consistent or satisfiable. The validator does not construct a model.
2. A declared map is metadata, not a proof that the map preserves operations. A declared isomorphism is not a proof that the maps are mutual inverses.
3. In this record format, `conjecture` means no proof artifact is attached to this package; it does not claim that mathematics has no established proof. The listed reference consequences are conventional known results, retained as held-out-style targets for future importer/referee tests. A `proved_theorem` entry must carry a proof-system and artifact reference, but this representation validator does not inspect or trust-check that artifact.
4. A list of `uses_axioms` is a declared dependency set, not a verified minimal dependency trace.
5. The reference controls use conventional algebraic definitions. The fields recording no external text and the repository's undeclared licence status are provenance disclosures, not a licence grant.
6. A validator pass is not evidence of mathematical novelty, broad generative capability, empirical transfer, or a universal mathematical foundation.

## Bounded finite-model search

The semigroup reference package also carries a deliberately false near-miss conjecture: that every semigroup has a right identity. The bounded finite-model checker searches complete operation tables over carriers of size at least two by default and finds a countermodel. It also checks the monoid and group reference consequences over every size-two interpretation satisfying the corresponding axioms. These are bounded search results, not proofs; see [UMSD-GEN-001 bounded finite-model search v1](umsd_gen_finite_models_v1.md). The present equality-only language always admits a singleton model, so this checker cannot establish inconsistency.

## Lean importer boundary

The bounded JSON-to-Lean importer is documented in [UMSD-GEN-001 JSON-to-Lean importer v1](umsd_gen_lean_importer_v1.md). It translates the schema's one-sorted signatures and axioms into Lean structure fields and translates predicted consequences into proposition definitions only. It does not import proof artifacts or prove those propositions. Maps, equivalences, extensions and derived constructions are deliberately rejected by importer v1.

## Deliberate exclusions in v1

No multi-sorted logic, dependent types, higher-order quantification, partial operations, relations beyond equality, category-theoretic primitives, unrestricted automated signature search, LLM proposer, general theorem prover, general consistency checker, literature search or blind replication is included. Finite-model search is limited to complete tables for the current one-sorted schema-v1 equality fragment and explicit budgets. These require explicit extensions and tests; they must not be smuggled in through untyped prose fields.

## Promotion state

This delivers a versioned representation, a fail-closed validator, three algebra reference controls, an initial Lean importer, hand-authored Lean proof/model controls, and a bounded finite-table countermodel search for schema v1. The finite checker can find nontrivial models and countermodels to predicted consequences; no-countermodel results remain bounded and the equality-only singleton limitation prevents inconsistency claims. The next engineering work is machine-checked structure-field dependency extraction, proof-artifact intake, stronger verifier integration, and a richer logical fragment that can express meaningful negative constraints. The validator and importer do not prove a declared homomorphism or isomorphism.
