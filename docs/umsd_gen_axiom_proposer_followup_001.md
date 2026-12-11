# UMSD-GEN-AXIOM-PROP-001 — post-hoc adversarial follow-up

**Status:** exploratory follow-up after the frozen proposer run; not part of the preregistered primary analysis.  
**Date:** 11 December 2026  
**Frozen input:** `src/fixtures/umsd_gen_axiom_observations_v1.json` (unchanged)  
**Related protocol:** [UMSD-GEN-AXIOM-PROP-001 preregistration](prereg_umsd_gen_axiom_proposer_001.md)

## 1. Why this follow-up exists

The original preregistered proposer control completed its stated primary outcomes:

- both symbolic proposers exhausted the declared term grammar and their respective search procedures within budget;
- both returned the same six canonical equations from 147 generated terms;
- both included associativity and did not propose ordinary commutativity;
- the associativity candidate and fixed-template lookup were refuted by the non-associative subtraction held-out table.

The run also exposed a weakness that the preregistered pass criteria did not catch: one additional proposed identity survived both held-out examples. This follow-up tests whether that surviving identity is actually a consequence of the semigroup axiom, rather than treating finite hold-out survival as universal evidence.

The original observation corpus, preregistration, budgets and artifact are not changed. This is a clearly marked post-hoc adversarial extension.

## 2. The surviving identity

Both proposers returned candidate ID `EQ-382cf3be06f741b4`, corresponding to

```text
forall x y, (x*x)*(y*y) = (y*y)*(x*x)
```

In words: every pair of squares commute.

It held in both training examples and both selected held-out examples. That agreement is accidental relative to the intended class of all semigroups:

- In the cyclic groups, all elements commute.
- In the selected (S_3) example, the squares lie in the cyclic alternating subgroup, so those squares commute.
- In the subtraction-modulo-three operation, every element squares to zero, so the equation holds trivially.

The four tables were therefore not sufficiently diverse to test this identity over the intended algebraic class.

## 3. Semigroup countermodel

The identity is not a consequence of associativity. A two-element left-zero semigroup supplies a direct counterexample. Its operation is

```text
x * y = x
```

with row-major operation table

```text
[0, 0,
 1, 1]
```

This operation is associative because both ((x*y)*z) and (x*(y*z)) reduce to (x). But its squares satisfy (x*x=x), so the proposed identity reduces to (x*y=y*x), which fails when (x
e y).

A post-hoc finite-model search was run against a candidate package whose sole axiom is associativity and whose predicted consequence is the squares-commute identity. The search exhausts all (2^{2^2}=16) binary operation tables on a two-element carrier. It returns a complete bounded search with a countermodel.

The candidate package is kept separately at `src/fixtures/umsd_gen_posthoc_square_commutation_v1.json`; the original candidate controls and frozen observation split remain unchanged. The test `src/test_umsd_axiom_proposers.py` checks that the survivor passed the original held-out set and that the finite semigroup search finds an associative countermodel.

The CI workflows also run the JSON-to-Lean importer and finite-certificate generator for this post-hoc package. The resulting Lean module constructs the returned interpretation over `Fin 2`, proves the associativity axiom for that operation table, and proves the squares-commute proposition false in the same structure. A successful pinned Lean build therefore checks this particular witness independently of the Python evaluator's Boolean result.

## 4. Interpretation

This follow-up does **not** invalidate the preregistered primary outcomes. Those outcomes were achieved exactly as stated. It shows that those outcomes were too weak to justify a broader claim that the two proposers recover all universally valid identities of the intended algebraic class.

The correct report is:

1. the bounded algorithms recover associativity on the frozen training set;
2. the selected non-associative hold-out rejects associativity;
3. the same run also proposes a nontrivial false generalization that passes both selected held-out examples;
4. an associative two-element countermodel refutes that generalization.

This is why proposal, finite-example support, theorem proof and countermodel checking remain separate stages. The proposer is an equation-hypothesis generator, not a theorem prover.

## 5. Required benchmark improvement

A future preregistered benchmark should include non-group semigroups in both the held-out design and control suite, including structures whose idempotents do not commute. It should include:

- positive controls from multiple non-isomorphic semigroup families;
- negative controls that preserve the selected groups but violate candidate identities;
- semigroups without identities, including left-zero and right-zero structures;
- a separate target class definition so proposers do not receive hidden labels or held-out tables;
- a held-out presentation-renaming/permutation test;
- matched-budget comparisons against fixed-template lookup and a separately implemented signature/axiom enumeration baseline.

Do not revise the original frozen result after seeing this countermodel. Register any expanded experiment as a new study, with its own immutable evidence split and stopping rules.

## 6. Assurance boundary

The two-element search is exhaustive only for all total binary operation tables on a two-element carrier under the one-sorted signature and associativity axiom supplied here. The generated Lean certificate checks the particular witness returned by that bounded search. Neither result proves completeness of unbounded semigroup theory, identifies a minimal axiom basis, or establishes novelty. The proposer algorithms still share the same grammar and training evidence, so their agreement is not independent scientific review.


## 7. Separate preregistered v0.2 semigroup-diversity control

The false survivor motivated a new protocol, UMSD-GEN-AXIOM-PROP-002, rather than a modification of the frozen v0.1 study. Its neutral-ID corpus adds left-zero, right-zero, rectangular-band and null semigroups to training, and adds a full transformation monoid (T_2) as an associative non-group held-out control. The original cyclic and non-abelian group controls remain, while subtraction modulo three remains the held-out associativity negative control.

The v0.2 protocol fixes the same one-operation grammar and resource budgets as v0.1. It specifically checks whether the squares-commute false identity is now rejected by diverse training evidence, while associativity remains a training-supported conjecture and is tested against both positive associative holdouts and the non-associative subtraction control.

- [UMSD-GEN-AXIOM-PROP-002 preregistration](prereg_umsd_gen_axiom_proposer_002.md)
- [v0.2 bounded proposer control description](umsd_gen_axiom_proposers_v0.2.md)
- Machine input: `src/fixtures/umsd_gen_axiom_observations_v2.json`

This is a separate, deliberately curated finite control. It does not revise the v0.1 primary results or turn the post-hoc result into a preregistered outcome. The v0.2 control must be reported on its own and remains only finite-evidence calibration; it cannot establish a universal identity or a new axiom system. Its completed execution and counterexample assignments are recorded separately in [the v0.2 results report](results_umsd_gen_axiom_proposer_002.md).
