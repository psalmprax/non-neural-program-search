# Preregistration: UMSD-GEN-AXIOM-PROP-001

**Status:** frozen control protocol; exploratory bounded implementation.  
**Date:** 11 December 2026  
**Target branch:** consolidated UMSD research pull request  
**Schema:** `UMSD-GEN-OBSERVATIONS` v1.0.0  
**No discovery or novelty claim is permitted from this study.**

## Question

Can two algorithmically distinct, bounded symbolic methods recover a familiar equational law from finite operation tables, avoid a false law that would be suggested by an abelian-only training sample, and expose an overgeneralized candidate on held-out data?

This is a sanity/control experiment for the proposer interface. It is not a test of unrestricted axiom synthesis or a claim that the system discovered associativity.

## Frozen evidence split

The immutable input is `src/fixtures/umsd_gen_axiom_observations_v1.json`.

| Partition | Example | Carrier | Operation |
|---|---|---:|---|
| Train | `TRAIN-C2-ADD` | 2 | Addition modulo 2 |
| Train | `TRAIN-S3-COMPOSITION` | 6 | Composition in the non-abelian symmetric group (S_3) |
| Held out | `HELDOUT-C3-ADD` | 3 | Addition modulo 3 |
| Held out | `HELDOUT-C3-SUBTRACTION` | 3 | Subtraction modulo 3 |

All examples use a single binary operation symbol `mul`. Tables are complete and row-major. The held-out tables are not passed to either proposer: proposal functions select only records marked `train`. They are read only by the separate held-out evaluator after both proposal lists have been produced.

The non-abelian (S_3) training example is included to prevent commutativity from being a shared training identity merely because the order-two cyclic group is abelian.

## Frozen grammar and budgets

- Terms: variables `x,y,z` and one binary operation `mul`.
- Maximum term depth: 2.
- Maximum variables: 3.
- Maximum generated terms: 500.
- Maximum unique term-pair checks per proposer: 100,000.
- Maximum assignment / term-function evaluations: 20,000,000.
- Maximum proposals per proposer: 5,000.
- No constants, extra operations, relation symbols, inequality primitives, LLMs, external corpus, or post-hoc grammar extensions.

A budget stop is recorded as incomplete. A partial search must not be reported as exhaustive.

## Proposal methods

1. **TERM_PAIR_ENUMERATOR:** enumerates unordered term pairs and directly checks each universally quantified identity against every training operation table and every carrier assignment.
2. **TERM_FUNCTION_FINGERPRINT:** independently compiles each term into a stack program, evaluates its complete term function over every training assignment, groups terms with identical multi-example function vectors, and proposes equalities within each class.

Both methods share the same term grammar, validated evidence corpus, and canonical equation normalization. Their evaluation/search paths differ, but agreement is not independent scientific review, independent evidence, or formal verification.

A fixed, hand-written associativity-template lookup is reported as a non-adaptive baseline. It is not counted as a discovery proposer.

## Outcomes and decision rules

Primary control outcomes:
- both symbolic methods complete within their stated budgets;
- both propose associativity from the training records;
- neither proposes commutativity as an identity common to both training records;
- the associativity proposal passes the cyclic-group held-out example;
- the same proposal is refuted by the non-associative subtraction held-out example;
- the fixed lookup baseline is refuted by that same held-out example.

Report proposal counts, common proposal IDs, term and assignment costs, stop reasons, and held-out counterexample assignments. Do not reduce these dimensions to one score. No statistical confidence interval is appropriate for this deterministic finite control.

Failure to meet a primary outcome is reported as a failed or unresolved control; do not tune the grammar or split and then report the modified run as preregistered.

## Interpretation boundary

A law supported on two finite training algebras is only a conjecture based on those observations. Passing finite held-out examples is not a proof over all algebras. A counterexample on one held-out table falsifies the universal claim for the broader intended class represented by that input, but it does not identify a unique replacement theory.

The two proposers are not independent reviewers. They do not prove that their proposed identities follow from a candidate axiom package, synthesize a minimal axiom set, assess logical independence, establish consistency, or compare the result with mathematical prior art. A successful control is a known-structure rediscovery sanity check only.
