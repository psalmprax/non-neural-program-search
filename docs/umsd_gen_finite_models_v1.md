# UMSD-GEN-001 bounded finite-model search v1.1

**Status:** bounded finite interpretation and consequence-countermodel search implemented for candidate schema v1.1; not a general consistency oracle or theorem prover.

## Purpose

This tool asks two finite, falsifiable questions about one validated candidate package:

1. Is there an interpretation of its declared constants and operations on a carrier of one of the searched finite sizes that satisfies every declared axiom?
2. Among those axiom-satisfying interpretations, is there a finite countermodel to any predicted consequence?

It enumerates the complete operation tables for the declared signature. It evaluates the schema's first-order equality-and-negation formula grammar directly over finite carriers. It does not sample models, fit tables, or trust a candidate's own status labels.

## Run

From the repository root:

```sh
PYTHONPATH=src python3 -m umsd.finite_models \
  src/fixtures/umsd_generative_candidates_v1.json \
  --candidate-id GEN-ALG-SEMIGROUP-REF-001 \
  --min-carrier-size 2 --max-carrier-size 2
```

The optional `--output` flag writes the full JSON record. Budgets can be set with `--max-interpretations`, `--max-formula-evaluations`, and `--max-table-entries`.

## Search semantics

For a carrier with (n) elements, every constant has (n) possible values and every (k)-ary function has (n^{n^k}) possible complete tables. The search enumerates these interpretations deterministically, in the declared symbol order. A candidate model is retained only after every axiom formula evaluates to true. Each predicted consequence is then evaluated in every retained model until a countermodel is found or the finite search ends.

Statuses are deliberately bounded:

| Result | Meaning |
|---|---|
| `FINITE_MODEL_FOUND` | At least one searched finite interpretation satisfies all axioms. The witness is returned. |
| `NO_MODEL_FOUND_WITHIN_BOUND` | The complete requested carrier-size range was exhausted without a model. |
| `NO_AXIOM_MODEL_FOUND_WITHIN_BOUND` | No axiom-satisfying model was found in the complete finite range, so no consequence could be evaluated in a candidate model. |
| `UNRESOLVED_BUDGET` | An interpretation, expression-evaluation, or operation-table budget stopped the search. |
| `COUNTERMODEL_FOUND` | A returned finite model satisfies all candidate axioms and falsifies the selected consequence. |
| `NO_COUNTERMODEL_FOUND_WITHIN_BOUND` | No countermodel was found among the completely enumerated models in the requested range. This is not a proof of the consequence. |

Each consequence record also contains its `declared_consequence_status` and a separate `proof_metadata_assessment`:

| Assessment | Meaning |
|---|---|
| `NO_PROOF_CLAIM` | The candidate labels the item as a conjecture; no external proof claim is made. |
| `UNVERIFIED_PROOF_METADATA` | The candidate labels the item `proved_theorem`, but no countermodel was found in this finite search. The external proof artifact remains unverified; this result does not validate it. |
| `PROVED_THEOREM_CONFLICT` | A finite model satisfies every encoded candidate axiom and falsifies a consequence labelled `proved_theorem`. This is a concrete conflict with that metadata claim under the encoded signature, axioms and proposition. The external proof artifact is not imported or authenticated; its scope and assumptions still require independent review. |

When a budget is exhausted after a model or countermodel has already been found, the witness remains valid and is retained, but `search_complete` is false. Unresolved consequences are not silently promoted. A complete search with zero axiom-satisfying models reports `NO_AXIOM_MODEL_FOUND_WITHIN_BOUND` for each consequence; it does not misleadingly report that no countermodel was found.

The metadata assessment is intentionally separate from the logical search status. The finite search does not authenticate a claimed proof artifact. If a countermodel is found against an item labelled `proved_theorem`, the result records `PROVED_THEOREM_CONFLICT`; if no countermodel is found, the assessment stays `UNVERIFIED_PROOF_METADATA`, not “proved”.

## Logical scope and bounded-result limits

Schema v1.1 is one-sorted, non-empty first-order logic with equality and total function symbols. It supports recursive negation in addition to conjunction, disjunction, implication, and universal/existential quantification. Unlike v1.0, it can state inequalities and exclude singleton interpretations. The reference package `NontrivialGroup` includes the axiom `∃ x, ¬(x = one)`; the search over carrier sizes one through two must reject the singleton interpretation and find a two-element model.

The finite search is still bounded. A complete search with no model in sizes 1 through N does not establish inconsistency, because a larger finite or infinite model may exist. Likewise, no countermodel in the searched range is not a proof of the predicted consequence. The language still has no additional predicate or relation symbols beyond equality; extending that signature requires a separately reviewed schema/importer/verifier change.

## Independent Lean certificate for a returned countermodel

CI also checks the size-2 semigroup countermodel using a separate certificate generator. The generator validates the complete table against the candidate signature, emits the table as a concrete function on `Fin 2`, constructs an instance of the generated candidate structure, proves every axiom field by computation, and proves the selected predicted consequence false in that instance. Lean compiles the generated module with the kernel.

This makes the **witness** independently checkable even if the Python searcher's formula evaluator is wrong. The Python process still proposes the witness and the certificate generator remains part of the trusted translation boundary; Lean checks the resulting mathematical statements. The certificate does not prove that the Python search enumerated every interpretation, that the selected witness is minimal, or that no other models exist. See [finite countermodel certificates](umsd_gen_finite_certificates_v1.md).

## Reference controls

The semigroup candidate includes the intentionally false near-miss conjecture that every semigroup has a right identity. At carrier size 2, the constant-zero binary operation is associative and has no right identity; the checker must return it as a countermodel.

The monoid identity-uniqueness and group left-cancellation targets are searched across all size-2 interpretations satisfying their candidate axioms. The expected bounded result is no countermodel found. Independent Lean proofs for these known results already exist in the reference-verifier module; bounded search is calibration and adversarial checking, not the proof.

## Budgets and reproducibility

- `max_interpretations` limits complete symbol-table assignments examined.
- `max_formula_evaluations` limits recursive formula and term evaluations.
- `max_table_entries_per_interpretation` prevents constructing enormous function tables.
- Symbol order, carrier labels, table enumeration and result serialization are deterministic.
- Input is validated by the candidate schema validator before search.

A complete result means exhaustive only over the requested finite carrier sizes and the declared search fragment. No result here establishes infinite-model existence, general consistency, logical independence, theoremhood, novelty, or empirical transfer.

