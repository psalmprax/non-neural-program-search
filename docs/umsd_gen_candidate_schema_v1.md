# UMSD-GEN-001 candidate representation — schema v1.1

**Status:** bounded representation and strict validator implemented; not a discovery engine.  
**Schema ID:** `UMSD-GEN-CANDIDATE`  
**Version:** `1.1.0`  
**Scope:** one-sorted, non-empty universal algebras in first-order equality logic with negation.

## Why v1.1 adds negation

The original positive equality language could not state that two elements differ. That prevented the candidate language itself from expressing nontriviality, even though a finite search could find models on carrier sizes greater than one. Version 1.1 adds recursive logical negation (`not`) so conditions such as `∃ x, ¬(x = one)` can be stated explicitly.

Four hand-authored known reference controls are now included: semigroup, monoid, group, and nontrivial group. The nontrivial group adds an existential disequality axiom. The semigroup package records existence of a right identity as a predicted consequence, specifically so finite countermodel search can falsify it. These are canonical test controls, not discoveries or benchmark successes.

## Formula grammar

The formula grammar contains equality, negation, conjunction, disjunction, implication, universal quantification, and existential quantification. Terms remain bound variables, declared constants, or applications of declared function symbols.

The validator checks symbol declarations and arity; variable scope through nested negation and quantifiers; axiom/consequence separation; consequence-to-axiom references; map/equivalence IDs; proof metadata; and full provenance. Duplicate JSON object keys, floats and non-standard constants fail closed. Every symbol and bound variable belongs to the single declared carrier sort.

## Limits

A schema-valid candidate need not have a model. Maps, equivalences, parent-structure extensions and derived constructions remain declarations/metadata: validation does not prove their semantics. Proof references and `uses_axioms` lists are metadata, not trusted proof artifacts or minimal dependency traces. Schema validity does not establish consistency, axiom independence, theoremhood, novelty, transfer or a universal mathematical foundation.

The bounded finite-model checker evaluates the negated equality formulas and can search for a finite nontrivial model, such as a two-element model of the nontrivial-group reference package. See [the finite-model search specification](umsd_gen_finite_models_v1.md). A bounded no-model result remains limited to the requested finite sizes and budgets, not a general inconsistency proof.
