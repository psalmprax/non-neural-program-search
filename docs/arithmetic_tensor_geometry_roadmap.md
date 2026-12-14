# ATG — arithmetic tensor geometry research and acceptance gates

**Status: proposed research track, 14 December 2026.** Extends GICO-X,
RDTE, UMSD and RME; not an implemented arithmetic geometry engine.
Companion to [the mathematical relationships](tensor_geometry_number_theory.md),
[existing GICO-X integration](tensor_geometry_integration.md),
[quantum-inspired TGSC](tgsc_quantum_inspired.md) and
[consolidated TODOs](rdte_rme_todo.md).

## Scope

Investigate whether verified local-to-global arithmetic constraints,
field embeddings, height, tensor transformations and differential-rank
obstructions can become useful reusable mathematical reasoning primitives.

Initial examples must be finite and independently checkable. General
adelic comparison, transcendence, and analytic number theory need explicit
theorem assumptions and independent proof audits. Do not confuse
implementing a known lemma with discovering a new theorem. Do not assert
that the full Schanuel or RH proofs are implemented or independently
reproduced in this repository.

## Interfaces and trust model

Reuse rather than duplicate GICO-X exact tensor algebra, TG/TGSC typed
field/axis interfaces, UMSD structure declarations and PCRG replay.
Introduce field descriptors, embeddings and exact representations with
canonical serialization and dependency pins. Arithmetic places and
normalizations must be explicit, including local degrees, residue
characteristic, field identity, precision and the meaning of an interval
or truncated p-adic approximation.

Keep these certificate types separate: exact equality, verified
inequality, obstruction under stated assumptions, finite approximation,
conditional theorem invocation and external formal proof. A successful
finite calculation is not a general theorem; a failed witness search is
not proof of impossibility. Unknown and resource exhaustion must remain
explicit. Reject malformed or inconsistent fields, dimensions, place
normalizations, noninvertible denominators and invalid precision claims.

## Ordered tasks

| ID | Task | Acceptance criteria / dependency |
|---|---|---|
| ATG-01 | Audit and reproduce selected arithmetic tensor geometry results | Inventory existing arithmetic/field code with ENG-01/02 and TG-01; pin external source commits, exact theorem statements, hypotheses, dependency graph, Lean version/mathlib/axioms; replay a small independently selected lemma; track corrections and withdrawals. Source reading alone is not reproduction. |
| ATG-02 | Exact algebraic number fields and field embeddings | Start with Q and explicitly validated small algebraic extensions, canonical basis/minimal polynomial, irreducibility and embedding evidence, exact operations and inverse/refusal checks; compare with an independent CAS; bound degree and coefficient growth. |
| ATG-03 | p-adic arithmetic and valuation-aware tensors | Exact rational prime valuations first; finite-precision arithmetic with explicit precision/loss semantics and prime validation; handle zero separately, negative valuations and cancellation; cross-check independent examples; extend to number-field places only with verified local contracts. |
| ATG-04 | Arithmetic height and product-formula certificates | Verify rational factorization and product formula for nonzero rationals; distinguish exact multiplicative height from logarithmic approximations; for extensions specify normalized local degrees, embeddings and finite support, independently justify all bounds; reject incomplete place sets. |
| ATG-05 | Adelic tensor comparison | Start with a theorem-backed finite comparison model; record bases, field/place norms, lattices, filtrations, local feasibility and global witness assumptions; independently replay all inequalities and constructive witnesses. No blanket local-to-global inference. Requires ATG-01–04 and TG-02. |
| ATG-06 | Algebraic differentials and transcendence-degree certificates | Typed finitely presented algebraic fields/modules, check exact differential relations and rank in declared domains; audit period/monodromy lemmas and Schanuel proof dependencies before invocation; distinguish formal symbolic independence from independence of actual transcendental values. |
| ATG-07 | Arithmetic obstruction discovery | Design typed invariant/inequality constraints using verified lemmas, search for incompatible bounds and construct explicit replayable certificates; adversarial false and rank-compatible cases; compare against ordinary algebraic elimination/constraint search at equal information and resources. |
| ATG-08 | Integration with GICO-X, UMSD and PCRG | Add bounded independently replayed arithmetic certificate rules with field/place/axiom provenance, tamper tests, dependency quarantine and shared work budget; coordinate TG-02/04 and RME1-09, avoid expanding the trusted kernel before review. |
| ATG-09 | Automatic discovery of arithmetic invariants | Gated by RME IV–VIII: synthesize candidate identities/invariants under typed field and theorem contracts, verify them independently and compare with fixed libraries, CAS and strong proof-search baselines; only promote demonstrably useful new operators, not automatically generated claims. |
| ATG-10 | Independent formal proofs and comparative benchmarks | Preregister frozen externally authored tasks (rational heights, small extensions, tensor decompositions, exact obstruction and limited analytic certificates), negative controls, matched resource limits, independent Lean/CAS checks and human statement review where applicable; report cumulative work, memory, CPU/wall time, proof costs, failures, uncertainty and novelty status. |

All tasks remain unchecked. Initial source review is partial progress toward
ATG-01 but does not close it.

## Concrete pilot sequence and promotion controls

1. **Matrix multiplication control (ATG-01/TG-04):** exact small matrix
   multiplication tensor, compare eight-product 2x2 expansion and Strassen
   seven-product witness. Verify coefficient-by-coefficient, count additions
   and multiplications separately, and test tampered decomposition. Do not
   claim an asymptotic exponent from these finite cases.
2. **Rational arithmetic control (ATG-02–04):** nonzero signed rationals
   with complete verified factorization; exact product formula, height
   calculations and cancellation checks. Negative controls: zero, composite
   purported prime, missing factor, false valuation, truncated factorization
   and budget exhaustion.
3. **Finite arithmetic tensor control (ATG-05/07/08):** choose a precise
   externally justified invariant under a declared transformation grammar.
   Compare against exact cold search and independently check constructive
   feasibility. Reject arbitrary local-to-global claims and forged proofs.
4. **Formal theory control (ATG-06/10):** pin and independently replay one
   selected formal lemma with reviewed hypotheses before adding it to a
   versioned trusted library. Treat unsupported theorem assumptions,
   incomplete proof replay and numerical heuristics as unresolved.
5. **Advanced research:** only after earlier gates, consider new algebraic
   and differential invariants, adelic comparison and scoped analytic
   number-theory machinery. The reported Schanuel and ERH results are
   external research motivations, not milestone completion criteria.

Keep exact scalar arithmetic distinct from general tensor norms,
asymptotic rank, physical quantum constraints and measured compute cost.
Use classical algebraic and numerical libraries as strong comparisons.
Apply the existing OS isolation, external evidence governance and
frozen evaluation requirements. No proof tool can grant itself new axioms,
weaken evidence separation, or use final holdout feedback for selection.

## Integration ordering

Current-head CI and ENG-01/02 remain first. Add ATG-01 to the compatible
interface inventory with TG-01 and TGSC-01; do not begin an unrestricted
number-theory engine. RME1-06 remains open. ATG-02–08 can be considered as
bounded research increments only after their prerequisites and reviews.
ATG-09 remains gated by the corresponding RME milestones; ATG-10 protocol
design may precede execution, but confirmatory evaluation requires
independent frozen tasks and governance readiness.

RDTE V.2, Experiment 015B, RME II–VIII, the owner's stages 3–7 and
SEMANTIA-X retain all existing gates. Update the TODO and progress
register after each increment with the exact source, commit, tests,
certificate assumptions, actual outcomes and limitations. No general
mathematical superiority, quantum advantage or RSI claim is established.

### Cross-track integration

ATG-01–10 remain unchanged. The [unified mathematical intelligence architecture](unified_mathematical_intelligence.md) adds shared UNI acceptance gates for compatible interfaces, verified translations and resource-aware cross-domain evaluation. Do not duplicate the arithmetic engine or widen its proof rules without review.
