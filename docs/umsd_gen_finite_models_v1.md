# UMSD-GEN-001 bounded finite-model search v1

**Status:** bounded finite interpretation and consequence-countermodel search implemented for candidate schema v1; not a consistency oracle or theorem prover.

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
| `UNRESOLVED_BUDGET` | An interpretation, expression-evaluation, or operation-table budget stopped the search. |
| `COUNTERMODEL_FOUND` | A returned finite model satisfies all candidate axioms and falsifies the selected consequence. |
| `NO_COUNTERMODEL_FOUND_WITHIN_BOUND` | No countermodel was found among the completely enumerated models in the requested range. This is not a proof of the consequence. |

When a budget is exhausted after a model or countermodel has already been found, the witness remains valid and is retained, but `search_complete` is false. Unresolved consequences are not silently promoted.

## A critical limitation of the current formula language

Schema v1 is one-sorted, non-empty first-order equality logic. Its terms are built only from variables, constants, and total functions; its atomic formulae are equalities; and its connectives/quantifiers are positive equality logic (`and`, `or`, `implies`, `forall`, `exists`).

Every such candidate package has a trivial one-element model: on a singleton carrier every term has the same value, every equality is true, and therefore every formula in this grammar is true. Consequently:

- the default search starts at carrier size 2 to look for **nontrivial** finite models;
- a result saying no model was found for sizes 2 through (N) does not establish inconsistency, because the singleton model remains;
- the current fragment cannot use finite model search to establish that an axiom package is inconsistent;
- future rejection of inconsistent packages requires extending the logical grammar with properly typed relations, negation/disequality, or richer semantics, with corresponding importer and verifier changes.

This singleton fact is a limitation of the present formal language, not an implementation bug. It must remain visible in every interpretation of search results.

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


Schema v1.1 supports logical negation, allowing an explicit nontriviality axiom. The reference corpus includes a `NontrivialGroup` package with `∃ x, ¬(x = one)`. Searching carrier sizes one through two must reject the singleton interpretation and find a two-element group model. The same evaluator is used for all recursive formula constructors, including negation.
