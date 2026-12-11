# Preregistration: UMSD-GEN-AXIOM-PROP-002

**Status:** frozen control protocol and neutral-ID finite corpus added; current-head execution pending.  
**Date:** 11 December 2026  
**Schema:** `UMSD-GEN-OBSERVATIONS` v1.0.0  
**Input:** `src/fixtures/umsd_gen_axiom_observations_v2.json`  
**Budgets:** inherited from the v0.1 proposer control  
**No theorem-discovery, novelty, or unrestricted axiom-synthesis claim is permitted.**

## 1. Motivation and question

The v0.1 proposer control recovered associativity and correctly rejected ordinary commutativity, but it also proposed the false identity

```text
forall x y, (x*x)*(y*y) = (y*y)*(x*x)
```

which survived its two selected group-heavy held-out examples. A post-hoc search then found a two-element left-zero semigroup countermodel under associativity. The v0.1 result and its frozen input remain unchanged.

This new protocol asks a narrower follow-up question:

> Does adding several non-group semigroups with noncommuting idempotents to the training evidence prevent the two bounded proposers from retaining the specific squares-commute false identity, while preserving their ability to propose associativity and reject it on a non-associative held-out operation?

This is a fixed, finite control designed around the known failure. It is not a blind discovery benchmark: the algebra families and expected properties are documented below. The machine-readable corpus uses neutral IDs to keep descriptive labels out of the proposer interface.

## 2. Frozen evidence split

The immutable evidence file is `src/fixtures/umsd_gen_axiom_observations_v2.json`. Every example supplies a complete row-major table for one total binary operation `mul`. The proposer receives example IDs, carrier sizes and tables; it does not receive the descriptive labels in this preregistration.

### Training controls

| Neutral ID | Reference structure | Carrier size | Expected role |
|---|---|---:|---|
| `TR-001` | Cyclic group of order 2 under addition | 2 | Familiar positive algebraic control |
| `TR-002` | Non-abelian symmetric group (S_3) under composition | 6 | Rejects ordinary commutativity |
| `TR-003` | Left-zero semigroup (x*y=x) | 3 | Noncommuting idempotents; refutes squares-commute |
| `TR-004` | Right-zero semigroup (x*y=y) | 3 | Noncommuting idempotents; refutes squares-commute |
| `TR-005` | Rectangular band (B_{2,2}), ((i,j)(k,l)=(i,l)) | 4 | Multiple noncommuting idempotents |
| `TR-006` | Null semigroup (x*y=0) | 3 | Degenerate associative control |

### Held-out controls

| Neutral ID | Reference structure | Carrier size | Expected role |
|---|---|---:|---|
| `HO-001` | Cyclic group of order 3 under addition | 3 | Associative positive holdout |
| `HO-002` | Subtraction modulo 3 | 3 | Non-associative negative holdout |
| `HO-003` | Full transformation monoid (T_2) on a two-element set, under composition | 4 | Non-group associative holdout with noncommuting idempotents |

The exact tables, not these names, are supplied to the program. The protocol is a known-control experiment, not evidence that the program independently recognized these named structures.

## 3. Frozen grammar and matched budgets

Both proposers receive the same bounded grammar and resource ceilings:

- one non-empty finite carrier per example;
- one total binary operation;
- variables (x,y,z);
- universally quantified equations between two terms;
- maximum term depth: 2;
- maximum generated terms: 500;
- maximum pair checks per proposer: 100,000;
- maximum assignment / term-function evaluations per proposer: 20,000,000;
- maximum returned proposals per proposer: 5,000.

No constants, extra operations, relation symbols, inequality primitives, LLM proposals, external mathematical corpus, or post-hoc grammar extension is allowed. A resource limit reached before completion must be reported as unresolved/incomplete; a partial search must not be called exhaustive.

## 4. Proposal methods and baseline

The implementations are unchanged from v0.1:

1. **TERM_PAIR_ENUMERATOR:** enumerates unordered term pairs and directly checks each universally quantified identity over every training assignment.
2. **TERM_FUNCTION_FINGERPRINT:** compiles terms to stack programs, evaluates each complete term function over the training assignments, and groups terms with identical multi-example output vectors.
3. **Fixed associativity-template lookup:** a non-adaptive baseline, not a discovery proposer and not included in the symbolic candidate set.

The two algorithms share the same grammar, training corpus and formula normalization. Their agreement is algorithmic agreement, not independent review or formal proof.

## 5. Frozen primary outcomes

The following control outcomes will be reported separately:

1. The input corpus passes strict validation and both symbolic proposers finish within all declared budgets.
2. Both proposers return associativity as a training-supported conjecture.
3. Neither proposer returns ordinary commutativity as a training-supported identity.
4. Neither proposer returns the v0.1 false squares-commute identity as a training-supported identity.
5. The supplied tables satisfy the preregistered structural controls: every training table is associative; `HO-001` and `HO-003` are associative; `HO-002` is not associative.
6. The associativity proposal passes `HO-001` and `HO-003`, and is refuted by `HO-002`.
7. The fixed associativity lookup baseline is refuted by `HO-002`.
8. The proposal output is unchanged when only held-out tables are altered in a test-only leakage check.

Report, per proposer, completion state, stop reason, terms generated, pair checks, assignment evaluations, proposal count, canonical proposal IDs, and held-out counterexample assignments. Do not combine these into a single score. The corpus is deterministic, so statistical confidence intervals are not appropriate.

A failed primary outcome is reported as failed or unresolved. Do not tune the grammar, budgets, or evidence split and then describe the modified run as this preregistered protocol.

## 6. Interpretation and limits

A universal identity that holds on the supplied finite training algebras is only a conjecture supported by those observations. Passing some finite held-out examples is not a theorem. A counterexample on a held-out table refutes the proposed universal identity for the declared signature.

The targeted squares-commute control is expected to be blocked by the noncommuting-idempotent training semigroups. That is a deliberate adversarial calibration choice, not independent evidence of generalization to arbitrary semigroups.

This study does not synthesize a minimal axiom package, prove associativity from a candidate definition, establish logical independence or consistency, verify arbitrary proof artifacts, or assess mathematical novelty. The proposer algorithms remain bounded equation-hypothesis generators. Human review, a separate proof referee and broader prior-art assessment remain required for any stronger claim.

## 7. Relationship to v0.1

The original UMSD-GEN-AXIOM-PROP-001 preregistration, v1 observation corpus, outputs and post-hoc follow-up are historical records and are not amended by this study. Version 0.2 is a new, separately frozen control with an expanded training family and a distinct held-out family.
