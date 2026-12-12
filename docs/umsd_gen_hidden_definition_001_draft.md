# UMSD-GEN-HIDDEN-001 — hidden-definition and held-out-consequence pilot

**Status:** design draft; strict multi-symbol observations, bounded term construction, training-only identity proposers, a fixed-template prior baseline, and explicit-selection candidate assembly have development implementations, but this is not a frozen preregistration, complete benchmark, or experimental discovery result.  
**Programme:** UMSD-FUNDAMENTAL-001 / UMSD-GEN-001  
**Design target:** bounded rediscovery of a known algebraic structure from neutral finite-operation observations.  
**Date:** 11 December 2026

## 1. Research question

Can a bounded system infer a compact, typed axiom package for a familiar algebraic structure from finite operation tables, without being given the structure's name or canonical axioms, and then have that package survive held-out positive and negative controls and independent formal verification?

This is the next step beyond UMSD-GEN-AXIOM-PROP-001/002. Those controls propose individual equations for one binary operation. They do not synthesize a multi-symbol definition or recover a whole axiom package. This pilot adds a binary operation, a unary operation, and a distinguished constant, while keeping the hypothesis language deliberately narrow.

The intended result is **known-structure rediscovery**, not novel mathematics. The group structure is the reference target used to test the discovery pipeline. A successful finite-table run alone would not prove a universal theorem.

## 2A. Initial observation-format implementation (development slice)

A first representation-only slice now exists alongside this design:

- JSON Schema: `schemas/umsd_gen_multisymbol_observations_v1.schema.json`;
- strict validator and loaders: `src/umsd/multisymbol_observations.py`;
- separate development artifacts: `src/fixtures/umsd_gen_hidden_001_training_v0.json` and `src/fixtures/umsd_gen_hidden_001_evaluation_v0.json`.

The signature uses neutral identifiers `f0` (binary function), `f1` (unary function), and `c0` (constant). Function tables use a declared row-major argument order, with the final argument varying fastest. The loader requires an artifact-level partition; the training loader rejects an evaluation artifact and returns only the training artifact's examples. Signature compatibility can be checked by the separate evaluator after both files are independently loaded.

The development training controls are finite group tables of orders 2, 3 and 6. The development evaluation controls contain a group table of order 4 and a two-element monoid with a deliberately non-inverting unary interpretation. These are synthetic software controls, not frozen hidden data, not a held-out secrecy guarantee, and not a proposer result. The public repository exposes both artifacts. A bounded syntax-tree term grammar is now implemented in `src/umsd/multisymbol_terms.py`. It enumerates variables, declared constants, unary applications and binary applications deterministically through depth two, with explicit term/composition ceilings; it validates typed terms, serializes them into the first-order term grammar, and evaluates them against only the supplied artifact. Evaluation refuses to enumerate from a held-out artifact, and symbol application verifies that the example belongs to the supplied partition artifact.

The grammar itself adds term construction, not package synthesis. The grammar ceiling is a development default, not a frozen pilot grammar. The held-out artifact remains public in the repository and therefore is not secret from repository readers.

The current integration control exercises proposal-to-candidate-to-model plumbing without presenting it as discovery. CI explicitly selects the known associativity equation from both proposer outputs, packages it as a `PROPOSED_CANDIDATE`, independently rechecks it against training assignments, searches for a nontrivial model of carrier size two, and uses a separate certificate generator to emit Lean-kernel-checked proofs that the finite witness satisfies the candidate and yields a `Nonempty` structure. The second control explicitly selects three known reference equations—associativity, left identity, and left inverse for every element. Right identity and right inverse are retained as separate predicted consequences, not axioms, and both are derived in Lean for an arbitrary model of those three fields. An additional ablation control removes each of the three assumptions in turn, exhausts every interpretation on a two-element carrier, and emits a Lean countermodel certificate showing that the other two assumptions do not entail the omitted equation. The resulting finite witnesses are semantic counterexamples to entailment, not discovery results. This establishes independence of the three equations relative to the encoded first-order signature, while making no novelty or external-library-equivalence claim.

A separate proposer module, `src/umsd/multisymbol_proposers.py`, now contains two bounded, training-only proposal paths: direct pairwise term checking and grouping by complete term-function fingerprints. Both emit normalized equality conjectures only, record search/assignment budgets, and return incomplete status on budget exhaustion. `run_training_proposers` accepts a training artifact and its digest, never an evaluation artifact. The separate `evaluate_proposals` referee accepts an evaluation artifact after proposal generation has terminated. This is a bounded identity proposer prototype, not an axiom-package synthesizer or theorem prover.

A fixed group-reference template baseline is now implemented separately. It supplies four familiar group equations as **known prior knowledge**, checks them on training tables, and labels them `KNOWN_TEMPLATE_PRIOR_NOT_DISCOVERED`; it is not counted as discovery. The separate candidate-package assembler in `src/umsd/multisymbol_candidate_package.py` requires explicit proposal IDs, validates their source/run metadata, independently rechecks every selected equation against every training assignment, and emits a `PROPOSED_CANDIDATE` only after that finite recheck passes. It does not open the evaluation artifact, automatically rank or select proposals, claim theoremhood, or prove that the selected axioms characterize a group. The candidate is passed through the existing v1.1 schema validator and can be rendered by the Lean importer, where selected equations remain structure assumption fields.

## 2. Bounded mathematical signature

Each example is a finite non-empty carrier A with three total interpretations:

- f0: A × A → A (a binary operation);
- f1: A → A (a unary operation);
- c0: an element of A (a distinguished constant).

The proposer-facing representation uses only these neutral symbol identifiers and complete operation tables. It receives no words such as group, inverse, identity, multiplication, cyclic, symmetric, or dihedral.

The initial conjecture language is first-order universal equations over one sort:

- terms are variables, c0, f1(t), or f0(t1,t2);
- at most three variables are available in a formula;
- each candidate axiom is a universally quantified equality between two terms;
- candidate packages are finite sets of such equations;
- no order, inequality, predicate, extra operation, prose label, or external algebra catalogue is available to the proposer.

The maximum term depth, term count, package size, and search budgets are deliberately **not frozen in this draft**. They must be selected in a separate development-only feasibility run, then fixed before the confirmatory corpus is evaluated. Exhaustion must produce an explicit incomplete/unresolved outcome, never an exhaustive-search claim.

## 3. Reference target and formal consequences

The evaluator's known reference presentation is intentionally reduced to three universal equations in the one-sorted signature:

1. associativity: (x·y)·z = x·(y·z);
2. left identity: e·x = x;
3. left inverse: inv(x)·x = e.

Both right identity, x·e = x, and right inverse, x·inv(x) = e, are treated as **derived consequences**, not inserted as axioms. For right identity, choose y = inv(x) and z = inv(y). Associativity and the left-inverse law give x = e·x = (z·y)·x = z·(y·x) = z·e; associativity and e·e=e then give x·e = (z·e)·e = z·(e·e) = z·e = x. The right-inverse derivation is separately encoded and checked in Lean. This makes the reference package smaller and exposes a useful axiom-minimality question.

The held-back formal consequences should include, at minimum:

- right inverse: x·inv(x) = e;
- uniqueness of the two-sided identity;
- uniqueness of inverses;
- left and right cancellation.

The proposer must not receive these consequence statements or the target's Mathlib structure name. They belong to the evaluator and formal-referee stages.

A candidate package need not match the reference equations textually. Evaluation must account for variable renaming, equation orientation, ordering, and alternative presentations. A stronger equivalence check should translate the candidate into a Lean structure and prove that it induces the corresponding Mathlib group structure, while a reverse construction shows every Mathlib group supplies a model of the candidate package. These are evaluation obligations, not proposer inputs.

## 3A. Three-law ablation controls

The development pipeline now searches for a finite countermodel after dropping each of the three retained laws in turn. It tests all binary-operation, unary-operation, and constant interpretations on a two-element carrier. Each witness must satisfy the two remaining laws and falsify the omitted one; a separate Lean certificate checks the witness. These witnesses refute first-order entailment of each omitted law by the other two. They are finite semantic counterexamples, not an algorithmic discovery or a claim that the three equations are new.

## 4. Proposed evidence split

The following split is a **candidate design**, not frozen data. Exact canonical carrier orderings and row-major tables must be generated deterministically, independently verified, hashed, and reviewed before preregistration.

### Training examples

| Neutral ID | Candidate underlying algebra | Purpose |
|---|---|---|
| TR-001 | Cyclic group of order 2 | Small positive control |
| TR-002 | Cyclic group of order 3 | Different order; discourages order-specific memorization |
| TR-003 | Symmetric group S3 | Non-abelian positive control; rejects commutativity as a necessary law |

### Held-out positive examples

| Neutral ID | Candidate underlying algebra | Purpose |
|---|---|---|
| HO-001 | Cyclic group of order 4 | New group order |
| HO-002 | Cyclic group of order 5 | Odd-prime order not used in training |
| HO-003 | Dihedral group of order 8 | Non-abelian holdout distinct from S3 |

### Held-out negative examples

| Neutral ID | Candidate underlying algebra | Purpose |
|---|---|---|
| HO-004 | Two-element max monoid with c0 = 0 and a total but incorrect inverse map | Preserves a monoid identity while violating the inverse obligation |
| HO-005 | Two-element left-zero operation with explicit constant and unary table | Rejects a degenerate associative operation lacking the required identity behaviour |

All examples must use the same schema and neutral symbol names. The proposer process receives only the training artifact. The held-out evaluator receives the candidate package and the separately stored held-out artifact after proposal generation has terminated.

Because this repository is public, storing held-out tables in it does **not** make them cryptographically secret. The protocol can enforce process-level non-access and prevent them from entering the proposer input, but it cannot claim secrecy from a reader who can inspect the repository. Any claim of blind evaluation must state that limitation and use a separate evaluator environment or independently controlled data custodian where stronger blinding is required.

## 5. Required pipeline

The pilot should be implemented as distinct stages with immutable inputs and append-only outputs.

1. **Represent:** validate the signature, total tables, carrier bounds, neutral IDs, provenance, and corpus digests.
2. **Propose:** generate competing candidate axiom packages from training tables only. Record grammar, algorithm version, random seed, compute limits, proposal order, and stop reason.
3. **Check training fit:** independently evaluate every proposed axiom on every training structure. A package that fails a training table is rejected as a training-supported candidate.
4. **Evaluate held-out controls:** test the same frozen package on held-out positives and negatives. Do not repair or extend a package after seeing a held-out counterexample.
5. **Establish nontrivial models:** provide explicit finite interpretations satisfying each surviving package. These witnesses demonstrate satisfiability for those interpretations, not general consistency.
6. **Formalize:** translate the selected package into a Lean structure. Lean must check the stated consequences and the relation to the reference Mathlib group structure.
7. **Attack:** search countermodels within explicit finite bounds; perform axiom-ablation and alternative-package comparisons; report budgets and inconclusive outcomes.
8. **Replicate:** a separate run reconstructs the candidate package and proof obligations from frozen inputs without access to the original proposal trace.

No proposer may certify its own output. A finite countermodel refutes a universal identity for the declared signature. Failure to find a countermodel within finite bounds does not prove the identity.

## 6. Baselines and comparisons

At least four comparisons are required:

- **Fixed-template lookup:** a prewritten group axiom package. This is a useful recovery ceiling and baseline, not a discovery result.
- **Generalized term-pair enumeration:** enumerate well-typed terms and directly check equations over all training assignments.
- **Term-function fingerprints:** group terms by their complete output vectors across all training structures, then propose equations only for matching vectors.
- **Single-example / memorization baseline:** generate hypotheses from one training structure at a time and measure how many survive the other training examples and held-out evaluator.

All adaptive proposal methods must share the same training evidence, term grammar, and comparable resource ceilings. Report candidate-package size and complexity, training coverage, held-out-positive coverage, negative-control false acceptance, proof obligations completed, countermodel-search completeness, runtime, and abstention/incomplete rates separately. Do not collapse these into a single score.

The fixed-template baseline must remain visibly marked as prior knowledge. Agreement between two algorithms that share the same grammar and observations is algorithmic agreement, not independent review.

## 7. Promotion gates

| Gate | Required evidence | Permitted claim |
|---|---|---|
| H0 — specified | Frozen signature, input format, grammar, partitions, budgets, controls, baselines | A benchmark is specified |
| H1 — represented | Strict schema validation, complete tables, provenance and digests | Inputs are represented under the schema |
| H2 — proposed | Candidate packages generated within declared budgets | A proposer produced candidates |
| H3 — control-tested | Training fit, held-out positives, negative-control rejection, explicit models | Candidate survived the declared finite controls |
| H4 — formally derived | Lean-checked consequences with recorded axiom dependencies | The stated consequences follow from the formal package |
| H5 — reference-equivalent | Bidirectional Lean construction/translation against the reference group structure | The candidate package is equivalent to the reference structure under the checked signature |
| H6 — replicated | Independent reconstruction of package and proofs | The bounded rediscovery result is reproducible |

No gate establishes empirical cross-domain transfer, novelty, mathematical priority, universal foundations, or logical independence. Axiom ablation is not itself a proof of independence. A prior-art search failure is not a novelty proof.

## 8. Failure conditions and stop rules

The pilot must be reported as failed, incomplete, or unresolved if:

- the proposer reads held-out examples during generation;
- the result depends on descriptive labels or hidden target metadata;
- the candidate package fits training tables but admits the negative controls;
- an equation is accepted only because a budget stopped before a counterexample was evaluated;
- Lean proofs use the target consequence as an assumption, use unapproved axioms, or depend on an unreviewed translation shortcut;
- the package is vacuous, degenerate, or fails to admit the required explicit nontrivial models;
- the candidate does not prove its claimed equivalence with the reference structure;
- a result cannot be reconstructed from frozen inputs and recorded versions.

A negative result is useful: it may show that the grammar is too weak, finite evidence is insufficient, the package search is not identifiable, or the method has not beaten the template baseline. Such a result must not be repaired post hoc and presented as the same frozen experiment.

## 9. What this pilot would and would not establish

A successful run would demonstrate a bounded pipeline that recovers a known algebraic structure from finite neutral operation tables, rejects selected near-miss controls, and verifies selected consequences and reference equivalence in Lean.

It would **not** demonstrate:

- discovery of a new algebraic structure or new mathematics;
- universal identification of groups from arbitrary finite samples;
- uniqueness or minimality of the recovered axiom package;
- consistency of arbitrary first-order theories;
- general theorem proving from arbitrary candidate definitions;
- discovery of a universal mathematical language or principle;
- cross-domain scientific transfer.

This pilot is a disciplined test of definition-first rediscovery. Only after it passes its stated gates should the project consider broader signatures such as rings, modules, partial orders, actions, categories, or operator structures.

## 10. Three-law group-package and ablation controls (development-only)

The current integration control explicitly selects three familiar group reference equations: associativity, left identity, and left inverse for every element. Both bounded training-only proposers must return the same normalized proposal ID for each selected equation before the assembler receives those three explicit IDs. The assembler independently rechecks every selected equation over all training assignments and writes them as the candidate's three axiom fields.

Right identity and right inverse are searched as additional training-supported proposals but are **not** selected as axioms. Both are recorded as conjectural predicted consequences, and separate Lean proofs derive them for an arbitrary model of the three-field candidate structure. The right-identity derivation does not assume a right-identity field; the right-inverse derivation uses only associativity, left identity, and left inverse. A separate bounded search supplies a nontrivial size-two model, and a Lean certificate checks each of the three axiom fields on that concrete finite carrier.

The axiom-ablation control then removes associativity, left identity, or left inverse in turn. For each reduced two-law package, the search exhausts all 128 interpretations on a two-element carrier and finds a witness satisfying the retained laws while falsifying the omitted one. Each witness is encoded in a separate Lean certificate that checks the retained axioms and refutes the omitted equation. The resulting finite countermodels establish that none of the three equations follows from the other two in the declared one-sorted signature. This is independence evidence for the familiar reference axioms, not a discovery result.

This is still a known-reference integration control. The proposer is being asked to recover familiar equations from synthetic finite groups, and the expected reference laws are known to the evaluator. Agreement between the two proposers is algorithmic agreement over shared observations and grammar, not independent review. The finite model witnesses one model only; the Lean derivations verify the two consequences from the candidate fields but do not establish equivalence to Mathlib's group structure, uniqueness, minimality beyond the stated independence controls, or novelty. The public development evaluator is not secret.

