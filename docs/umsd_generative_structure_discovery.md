# UMSD-GEN-001 — definition-first generative structure discovery

**Status:** candidate representation v1.1, bounded JSON-to-Lean importer, Lean reference verifier controls, and bounded finite-model search implemented; general discovery capability not implemented  
**Date:** 11 December 2026  
**Parent objective:** UMSD-FUNDAMENTAL-001 — discovery of generative mathematical structures

## 1. Purpose

UMSD-GEN-001 investigates whether a system can discover useful mathematical *definitions and generative structures*, rather than only recover equations, invariants, or transformations inside a representation chosen in advance.

The central question is:

> Given a collection of mathematical objects, relations, and independently stated results, can a system propose a compact definition or axiom package from which important consequences follow, and can those consequences survive independent proof, countermodel search, ablation, comparison with established mathematics, and replication?

A candidate is judged by explanatory and generative value, not by its name, its resemblance to a fashionable construction, the number of theorems it can be made to mention, or the confidence of the proposing model.

This track does **not** assume that one object, axiom system, equation, or language can explain all mathematics or all physical phenomena. It does not attempt to reproduce an unpublished construction. Every candidate must be stated precisely enough to be independently inspected and falsified.

## 2. Boundary from existing UMSD work

The current UMSD structural verifiers answer questions such as whether supplied polynomial systems are related by a supplied transformation, whether declared semantic metadata match, and whether declared rational domains coincide. These are valuable referees, but they do not discover the underlying mathematical object or invent its definition.

UMSD-GEN-001 is a separate, definition-first track:

| Track | Primary input | Primary output | Core question |
|---|---|---|---|
| Equation / structure recovery (Levels A–B) | Typed models or observations | Candidate equations, invariants, maps, correspondences | Which structure explains these data or models? |
| Generative definition discovery (GEN-001) | Mathematical objects, relations, and held-out results | Candidate definitions / axiom packages | What compact structure generates these objects and results? |
| Novel conjectures (NOVEL-001) | A validated structure or theory | New conjectures and theorems | What nontrivial consequences follow that were not supplied? |
| Empirical transfer (XFER-001) | Frozen source and target systems/data | Measured source-informed improvement | Does knowledge transfer improve target discovery? |

Formal proof is a referee shared by these tracks, not a discovery method and not evidence of empirical truth by itself.

## 3. Candidate representation

A candidate generative structure must be represented as a typed, inspectable package, not an opaque prose description or free-form prompt.

The initial schema should record:

1. **Ambient setting:** types, universes, categories, domains, or other mathematical context in which the object lives.
2. **Primitive data:** carrier objects, operations, relations, maps, distinguished elements, or constructors.
3. **Axioms and side conditions:** exact propositions, quantifiers, dependencies, and scopes.
4. **Morphisms and equivalences:** structure-preserving maps and the equivalence notion under which two presentations count as the same object.
5. **Derived constructions:** subobjects, quotients, products, functors, operators, invariants, or other constructions licensed by the definition.
6. **Predicted consequences:** theorem statements or classification properties not used as axioms or encoded as definitions.
7. **Admissibility and provenance:** source corpus, licenses, extraction method, search grammar, proposer/version, random seed, compute budget, and stopping reason.

The schema must distinguish definitions from assumptions, assumptions from conjectures, and conjectures from proved theorems. A theorem used as an axiom cannot later be counted as a discovered consequence.

The first implementation should use a deliberately bounded family of algebraic structures and structure-preserving maps. The schema must be extensible, but the first benchmark must not attempt to encode all of category theory, geometry, analysis, arithmetic, and physics at once.

## 4. Discovery and adjudication pipeline

### GEN-0 — preregister a benchmark

Freeze a collection of mathematical presentations and consequences. Define train/validation/held-out partitions, allowed background theory, resource budgets, and scoring before inspecting held-out outcomes. Include positive controls, near misses, and adversarial examples.

### GEN-1 — build a typed evidence corpus

Represent objects, operations, relations, morphisms, hypotheses, and theorem statements in a machine-readable form. Preserve source references and exact assumptions. Use an explicit boundary between supplied facts and facts hidden for evaluation.

### GEN-2 — propose candidate definitions

Use several independent proposal families, for example:

- minimal axiom synthesis from observed operation/relation tables;
- anti-unification and abstraction over multiple mathematical presentations;
- search over typed signatures and compositional constructors;
- theorem-consequence-guided refinement of candidate axioms;
- optional LLM proposals as untrusted candidates only.

Each proposer reports its grammar and budget. No single proposer may certify its own output.

### GEN-3 — check well-formedness and nontriviality

Translate candidates into a formal representation, initially Lean 4. Check type correctness, elaboration, and that required structures and maps are actually defined. Search for explicit models or witnesses showing that the definition is inhabited and nontrivial.

Where feasible, use bounded finite-model search or decision procedures to look for countermodels to claimed consequences and contradictions in restricted fragments. A failed search is not a consistency proof. The absence of a proof of False in a Lean development is not, by itself, a proof that the candidate axioms are consistent.

Record all axioms and theorem dependencies. Reject proof paths that rely on sorry, admit, unapproved axioms, or circularly assuming a target consequence. Use Lean's kernel as the proof checker, and independently audit axiom dependencies (for example with the Lean command #print axioms).

### GEN-4 — derive consequences

Search for consequences that were not directly supplied, not asserted as axioms, and not obtained by merely renaming an input theorem. Use independent theorem-proving strategies where possible.

A consequence counts only when its proof is checked and its dependency trace is recorded. A large number of trivial corollaries is not a strong result.

### GEN-5 — attack the candidate

Apply adversarial checks:

- remove each axiom in turn and measure which target properties cease to follow;
- search for smaller or simpler axiom packages with equal explanatory coverage;
- construct edge cases and countermodels to overstated consequences;
- test whether the definition collapses to an empty, singleton, degenerate, or otherwise unintended model;
- vary presentations, names, encodings, and ordering to expose representation leakage;
- compare candidates under explicit isomorphism / definitional-equivalence checks;
- test whether results survive a different proposer and an independently written referee.

Ablation is evidence about dependence, not a general proof of logical independence. Claim independence only when an appropriate model or formal independence argument is supplied.

### GEN-6 — compare with established mathematics

Search formal libraries and mathematical literature for equivalent or stronger known definitions, theorems, and constructions. Compare up to the correct equivalence notion rather than textual similarity.

Every candidate receives one of these statuses:

- **KNOWN_REDISCOVERY:** equivalent to an established structure/result;
- **REFINEMENT:** a useful specialization, generalization, or alternative presentation of known work;
- **POSSIBLY_NEW:** no match found in the declared search and review scope; requires independent expert review;
- **NOT_NOVEL:** the claimed novelty is contradicted by prior art;
- **UNRESOLVED:** prior-art coverage or equivalence checking is incomplete.

A search failure is never a novelty proof. POSSIBLY_NEW is not a claim of mathematical priority.

### GEN-7 — blind replication and promotion

Freeze the candidate definition, proofs, environment, and input digests. Have a separate run reconstruct the results without access to the original search trace. Promote only after the preregistered checks and independent review are complete.

## 5. Evaluation criteria

No single scalar score should collapse the evidence. Report at least:

- **Explanatory coverage:** number and diversity of held-out objects/results explained under the stated equivalence.
- **Generative yield:** nontrivial independently proved consequences not present in the input.
- **Definition cost:** number and complexity of primitives, axioms, parameters, and exceptional clauses.
- **Axiom dependence:** ablation outcomes and, where established, independence evidence.
- **Nontriviality:** explicit models/witnesses and adversarial checks against degenerate interpretations.
- **Robustness:** invariance under changes of presentation and independent implementations.
- **Proof quality:** kernel-checked proofs, axiom dependencies, proof size/complexity, and reproducibility.
- **Prior-art status:** coverage and outcome of the literature/formal-library audit.
- **Resource cost:** proposal, search, proof, and countermodel budgets with stopping reasons.

Candidate selection should favour compact definitions that explain diverse held-out consequences with few arbitrary exceptions. It must not reward a candidate merely for accumulating theorem names or restating supplied assumptions.

## 6. Baselines and falsification

At minimum, compare GEN-001 against:

1. a fixed library/template lookup baseline;
2. bounded enumeration of the same typed signature/axiom grammar;
3. a non-LLM symbolic synthesis proposer;
4. an LLM-only proposer evaluated under the same evidence rules;
5. a target-only/manual-domain baseline where applicable.

All baselines receive the same permitted background theory, source material, held-out split, and comparable compute budget. The LLM is not a verifier.

The track must be narrowed or stopped if candidate success depends on leakage of target definitions, hidden labels, theorem statements, or test-informed grammar changes; if proposed structures are systematically vacuous or degenerate; if the search cannot beat simple lookup/enumeration on preregistered tasks; or if apparent novelty disappears under prior-art review.

## 7. First bounded pilot

Do not start with a universal mathematical object or an unrestricted search over arbitrary axioms.

The first pilot should cover a finite, versioned set of algebraic signatures and finite examples. A suitable initial progression is semigroups, monoids, groups, and structure-preserving homomorphisms, with held-out variants and negative controls that differ by one essential axiom or morphism condition.

The benchmark must hide selected definitions or target consequences from the proposer while leaving a declared background library available. The system should recover an equivalent definition, prove the held-out consequences, and reject near misses. Equivalence is judged mathematically, not by exact textual equality with the canonical definition.

Only after this pilot works should the project add richer structures such as modules, rings, partial orders, actions, categories, topological structures, or operator systems. Each extension needs its own typed representation, benchmark, and independent referee.

## 8. Lean integration and proof policy

Lean is the proof checker for formal statements, not an oracle for scientific meaning or novelty.

The implementation must:

- generate or elaborate candidate definitions from a versioned machine-readable representation;
- retain exact source and environment digests;
- compile with pinned Lean and library versions;
- record theorem statements, proof terms/build outputs, and axiom dependencies;
- prohibit sorry and admit in promoted artifacts;
- flag every nonstandard axiom and require explicit approval;
- include positive and negative theorem controls;
- separate a proof of a consequence from evidence that the axioms have an intended model;
- keep a human-readable mapping from formal symbols to mathematical meanings.

A cryptographic digest identifies an artifact. It does not prove that the extraction or generation program is correct. The generator and schema validator remain part of the trusted computing base unless separately verified or independently checked.

## 9. Promotion gates

| Gate | Required evidence | Permitted claim |
|---|---|---|
| G0 — specified | Frozen task, grammar, partitions, budget, controls | A benchmark is defined. |
| G1 — represented | Typed schema validates; provenance is complete | Inputs are faithfully represented under the schema. |
| G2 — proposed | Candidate definition generated within budget | A candidate was proposed. |
| G3 — nontrivial | Explicit model/witness and adversarial checks | Candidate has a demonstrated nontrivial interpretation in the checked fragment. |
| G4 — derived | Independent kernel-checked consequences, no circular assumptions | The candidate entails the stated results under the recorded axioms. |
| G5 — robust | Ablation, near-miss rejection, representation and independent-referee checks | Evidence supports the candidate beyond one encoding/search trace. |
| G6 — prior-art assessed | Formal-library and literature comparison with review scope recorded | Rediscovery/refinement/possibly-new status assigned. |
| G7 — replicated | Blind independent run reproduces definition and proofs | The result is reproducible under the declared protocol. |

No gate implies empirical transfer. No formal proof of a theorem implies novelty. No failed prior-art search implies priority. These claims require separate evidence and review.

## 10. Relationship to other UMSD milestones

- **UMSD-STRUCT-001..009:** provide exact comparators and domain/dynamics referees when a candidate's consequences reduce to their supported mathematical contracts. They do not perform definition discovery.
- **UMSD-FORMAL-001:** provides reproducible Lean verification patterns and axiom-dependency reporting.
- **UMSD-NOVEL-001:** should consume sufficiently validated GEN-001 structures to propose new conjectures; it must not be used to inflate the GEN-001 score.
- **UMSD-XFER-001:** remains a separate empirical benchmark. A pure mathematical unification does not demonstrate transfer to scientific observations.
- **APEDP:** remains a separate adjudication/equation-discovery project. Shared evidence discipline is useful, but GEN-001 should not create a hidden dependency on APEDP.

## 11. Immediate engineering sequence

1. **Partially implemented:** schema v1.1, strict corpus validator, and hand-authored semigroup/monoid/group/nontrivial-group reference controls. This completes the representation slice only; no discovery result is claimed.
2. **Partially implemented:** importer v1 maps the one-sorted signature and axiom grammar to Lean model structures and predicted-consequence propositions. External proof references remain unverified; maps, equivalences, extensions and derived constructions fail closed.
3. **Partially implemented:** Lean reference verifier controls construct explicit Nat-additive monoid and Int-additive group models, prove the stored identity-uniqueness and left-cancellation consequences, and provide an associative semigroup countermodel without a right identity. A direct proof-term audit now checks the candidate axiom fields used by the monoid and group generic proofs. Transitive helper-proof dependency closure, arbitrary proof-artifact intake and general proof verification remain future work.
4. **Partially implemented:** bounded one-binary-operation identity proposal v0.1. TERM_PAIR_ENUMERATOR checks equation pairs directly; TERM_FUNCTION_FINGERPRINT groups complete term-function vectors. Both use a frozen grammar and training examples; their agreement is algorithmic, not independent review. A fixed associativity lookup baseline and a preregistered held-out control are included. They produce conjectures only and do not synthesize or promote axiom packages. A separate v0.2 preregistration and neutral-ID finite control adds non-group semigroups with noncommuting idempotents to training and a transformation-monoid held-out control; it uses the same proposer algorithms and is not a new algorithm.
5. **Partially implemented:** deterministic exhaustive finite-table enumeration and consequence-countermodel search for schema v1.1, including logical negation and explicit interpretation/evaluation/table budgets. The NontrivialGroup reference control demonstrates an axiom package that excludes the singleton model. A selected semigroup countermodel is now reconstructed as a concrete `Fin 2` structure and kernel-checked by Lean against every axiom and the falsified consequence. A no-model or no-countermodel result remains bounded to the requested carrier sizes and is not a general inconsistency or theorem proof.
6. **Partially implemented — observation and term representation:** [UMSD-GEN-HIDDEN-001](umsd_gen_hidden_definition_001_draft.md) now has a strict v0.1 one-sorted multi-symbol schema, separate training/evaluation loaders, row-major operation evaluation, development group/monoid fixtures, and a deterministic typed syntax-tree grammar for variables, constants, unary functions and binary functions up to depth two with explicit budgets. Training enumeration refuses evaluation artifacts, and the evaluator can only apply symbols to examples owned by the artifact supplied to it. Two distinct bounded multi-symbol identity-proposal paths are now also implemented: direct pair checking and complete term-function fingerprint grouping. They output conjectures only, with a separate evaluation referee and fail-closed budgets. This is not axiom-package synthesis or theorem discovery.
7. **Next implementation:** build two bounded multi-symbol identity proposers over training tables only, plus a separate evaluation/referee path. Then add package selection, finite countermodel checks, Lean translation and a hidden-consequence benchmark. Freeze grammar, budgets and control partitions only after development feasibility tests and independent review. Do not expand to richer signatures until the bounded pilot is evaluated and replicated.

**Current status:** the versioned candidate representation v1.1, strict Python validator, JSON Schema and four hand-authored algebra reference controls are implemented on this branch. Their tests validate representation, fail-closed parsing, and JSON-to-Lean translation only. The importer is compiled by the pinned Lean CI workflow, but no generated consequence is thereby proved. Explicit reference instances and checked proofs of two selected consequences, plus one negative semigroup model, are now implemented as hand-authored Lean controls. Transitive structure-field dependency closure through helper theorems, proof-artifact intake, proof checking for arbitrary candidates, the bounded symbolic proposer prototype v0.1 and its preregistered finite control are implemented. They only propose equational conjectures for one binary operation at term depth at most two; the two algorithms share one grammar and evidence corpus, so their agreement is not independent verification. Minimal axiom-package synthesis, richer signatures, broader hidden-definition benchmarks, blind replication, empirical transfer and prior-art review remain unimplemented. The current direct field audit only checks the two hand-authored generic reference proofs and does not establish logical independence or axiom minimality. Lean-checkable finite countermodel certification now covers the original right-identity semigroup negative control and a post-hoc two-element semigroup countermodel refuting the squares-commute identity that survived the first proposer hold-out. The latter is a post-hoc adversarial follow-up, not part of the preregistered primary outcomes; it demonstrates why finite hold-out survival is not theorem evidence. These certificates check selected witnesses, not every finite-model search result. Finite-model search is bounded to the schema-v1.1 equality-and-negation fragment; bounded no-model and no-countermodel results remain inconclusive outside the searched carrier sizes and budgets. No discovery, consistency, theorem-validity, independence or novelty claim follows from the schema tests. A new, separate UMSD-GEN-AXIOM-PROP-002 protocol and neutral-ID corpus now preregister an expanded semigroup-diversity control, including left-zero, right-zero and rectangular-band training tables with noncommuting idempotents, plus a full transformation monoid held out. The original v0.1 corpus and results remain unchanged; v0.2 is a finite known-control calibration, not evidence of general axiom synthesis. Its completed result is recorded in `docs/results_umsd_gen_axiom_proposer_002.md`: both bounded proposers completed, agreed on five training-supported conjectures, omitted commutativity and the squares-commute false survivor, and all five proposals were refuted by the non-associative held-out table. The v0.2 current-head checks passed; the follow-on Lean-lint hardening is being validated separately. The hidden-definition pilot is currently a design draft only.
