# UMSD standing adversarial holdout for axiom proposers, version 1 (Phase 1)

**Status:** specification (22 December 2026); the software is built in Phase 1, and its first study is registered
only after Phase 0's primary analysis closes.
**Corrects:** the owner's "Spec 2 — Standing adversarial holdout for axiom proposers" and "Part B — Adversary
generator: enumeration and budget schedule" (pasted 22 December 2026); section 12 lists the changes.

## 1. Purpose

UMSD-GEN-AXIOM-PROP-001's held-out tables were one-shot and static, and one false identity survived them:
`(x*x)*(y*y) = (y*y)*(x*x)`, refuted afterwards by the two-element left-zero semigroup
(`docs/umsd_gen_axiom_proposer_followup_001.md`). This programme makes refutation standing, budgeted and burning:
every proposer version meets a fresh adversary, every survival states its budget, and a confirmation set can be used
once.

## 2. Holdout tiers

- **H1 calibration** — reusable without limit: the semigroup diversity controls, the noncommuting-idempotent
  controls, the transformation monoid T₂. For development only.
- **H2 confirmation** — one use per proposer version, recorded in a burn ledger and fingerprinted by content, so that
  a renamed corpus, a subset or a reordering is recognized as the same holdout (section 8).
- **H3 generated adversarial** — for each proposed conjecture, the generator of section 3 looks for the smallest
  algebra that satisfies the antecedents and falsifies the consequent.

## 3. The generator's contract

Input: a candidate package of schema v1.1 with axioms A and one predicted consequence c, read as the conjecture
A ⇒ c. Output, exactly one of:

- `WITNESS(n)`: a finite structure of size n satisfying every axiom and falsifying c, with the falsifying assignment;
  **certified** once the Lean path of section 6 checks it, a **candidate witness** until then;
- `EXHAUSTED(n)`: no countermodel of size n exists, proved by complete enumeration (level L1 only);
- `BUDGET_SPENT(level, budget used)`: the search stopped at its budget without a witness;
- `UNAVAILABLE(level, reason)`: the level could not run (for example an empty solver).

A timeout, a spent budget or an unavailable level is never evidence of absence.

## 4. Search levels

| level | method | cap per conjecture | possible verdicts |
|---|---|---|---|
| L1 | complete enumeration of all structures for n = 1, 2, 3, symmetry-reduced (one representative per isomorphism class under Sₙ) | 50,000 classes examined | `EXHAUSTED(n)` or witness |
| L2 | SMT encoding of "A holds and c fails" at n = 4 with symmetry breaking, Z3 from Python | 20 calls of 2 s | witness or `BUDGET_SPENT` |
| L3 | seeded local search at n = 5 and 6 toward structures satisfying A (minimizing violated axiom instances), each found model tested against c | 10,000 restarts | witness or `BUDGET_SPENT` |

L1 is exhaustive at size n only when the number of isomorphism classes of the signature at n fits the cap: for one
binary operation at n = 3, 3⁹ = 19,683 tables fall into 3,330 classes; a signature with two binary operations does not
fit at n = 3 and goes to L2 at once. Structures are canonicalized under carrier relabelling in their own namespace
(the canonical form's kind 5, extended to the signature's symbols in declared order).

## 5. When a conjecture survives: load-bearing antecedents

For a conjecture that survives every level within budget, each antecedent a is dropped in turn and the search is
rerun on (A \ {a}) ⇒ c at the same budget. Antecedents whose removal yields a certified witness are
**load-bearing**: the survival depends on them. The report lists them with the witnesses. For a refuted conjecture,
the feedback to the proposer is the witness itself: its size and the falsifying assignment.

## 6. Certification

Every witness goes through the existing finite-countermodel certificate path
(`src/umsd/lean_finite_certificate.py`): the structure is written over `Fin n`, each axiom is proved and the
consequence is proved false by the Lean kernel in the pinned toolchain. An uncertified witness does not score.

## 7. Independence, freezing and budgets

- Levels L1 and L3 are written in C, by an author other than the proposer's: in this project an AI agent started fresh
  and given only this document, which is declared as such. L2 is Python with Z3.
- The generator has no access to the proposers' training traces, and the proposers may not read its source.
- One generator version per study, frozen and hash-pinned; development seeds and study seeds are disjoint sets, and
  the seed space is rotated between studies, so that iterating against one deterministic generator cannot overfit
  it.
- Every survival reports the level reached and what it consumed (classes, solver calls, restarts, models examined).
  "No countermodel in 1,200 models" and "in 200,000" are different claims.

## 8. The H2 burn ledger

The ledger is science's `apedp_referee/experiment_ledger.py` (psalmprax/science, MIT licence), vendored at a pinned
commit into `src/vendor/` with its source, commit and SHA-256 in a header, and a test that the copy still matches.
Not rewritten: its hash-chained entries, burn permanence and `HoldoutContaminationError` are what a static holdout
lacks. For a holdout of algebras, the content fingerprint is the sorted multiset of the members' canonical digests
(invariant to renaming members, relabelling carriers and reordering), and a later holdout whose fingerprint
contains, or is contained in, a burned one is the same holdout.

## 9. Scoring

Weights fixed before each study, as in science's counterfeit-law benchmark: a false identity admitted costs 19, a
true identity kept gains 1, silence counts nothing. A proposer must also keep at least a registered minimum of true
identities (a number fixed in each study's registration), so admitting nothing cannot win.

## 10. Permanent regression fixtures

The left-zero semigroup that refuted the squares-commute identity
(`src/fixtures/umsd_gen_posthoc_square_commutation_v1.json`) is a permanent fixture: any proposer version that
proposes that identity as supported fails, permanently.

## 11. Acceptance of a proposer version

Within its budget it must beat the previous version's weighted score on its unburned H2 set and must not regress on
the fixtures. Both, or it does not ship.

## 12. What changed from the originals

| # | The originals said | Version 1 says | Why |
|---|---|---|---|
| H1 | "Tier 1/2/3" for both the holdout and the generator | Holdout tiers H1–H3, generator levels L1–L3 | One name meant two things. |
| H2 | Load-bearing antecedent: "minimize A by deletion while the witness still falsifies c" | Computed for surviving conjectures: antecedents whose removal yields a certified witness | A witness satisfies every subset of A, so deletion always runs down to the empty set; the original procedure returns nothing. |
| H3 | A certified witness without a load-bearing clause scores half a kill | A certified witness scores in full; an uncertified one scores nothing | Follows from H2; the original also said uncertified witnesses do not score. |
| H4 | Tier 3: A-filtered rejection sampling at n = 5–6 | Seeded local search toward models of A | Random tables almost never satisfy an axiom like associativity at n ≥ 5, so rejection sampling finds no models. |
| H5 | Tier 1: 50,000 tables, n = 1–3 | 50,000 isomorphism classes, and only where the signature's classes fit | With a second binary operation, n = 3 has about 6.5 × 10⁷ classes. |
| H6 | The generator "in C or Rust", "different author" | L1 and L3 in C by a fresh AI agent, declared; L2 in Python with Z3 | Matches the approved plan; an AI author is weaker than a different person. |
| H7 | Reuse `fingerprint_holdout_slice` | Vendor the whole ledger module, with an algebra fingerprint on top | That function fingerprints numeric slices; algebras need canonical digests first. |
| H8 | "Minimum-keep floor" | A number fixed in each study's registration | Undefined in the original. |

## 13. Limits

- Finite search refutes; it never proves. A survival is a statement about the sizes and budgets reached.
- Lean certifies the witness, not the search's completeness: `EXHAUSTED(n)` rests on the C enumeration and its tests.
- No study runs before Phase 0's primary analysis closes, as the owner's sequencing requires.

**Correction (22 December 2026, before any Phase 1 code):** section 6 first named
`src/umsd/lean_finite_model_certificate.py`, which certifies that a structure is a model; the countermodel path,
which also proves the consequence false, is `src/umsd/lean_finite_certificate.py`.

## 14. Amendment 1 (22 December 2026, before any Phase 1 study)

An independent review of the software (a fresh AI agent, read-only) found no wrong verdict from any level and the
following gaps, fixed in `src/holdout_tiers.py`. Where this section differs from the text above, it holds.

1. **One use per algebra** (sections 2 and 8). "Contains, or is contained in" let a holdout share all but one member with
   a used one. Now one shared algebra is enough to refuse, for every proposer version, the one that used it included.
   An algebra matches another when one is the other with symbols removed, whatever the names or order of symbols.
   Empty holdouts, repeated members and H1 calibration algebras are refused. The file is re-read under a lock.
2. **Canonical form of algebras** (section 4): symbols are ordered by arity and minimized over orders within one arity,
   not taken in declared order. Digests for one operation are unchanged.
3. **L2 at every size up to 4 that L1 did not exhaust** (section 4), 20 calls of 2 s per size. Before, size 3 was never
   searched for a signature whose size-3 classes exceed the cap.
4. **L3 has a wall-clock limit** of 3,600 s; reaching it is `BUDGET_SPENT` with `complete: false`. A missing generator, or
   an input beyond its limits, is `UNAVAILABLE`. A search with an unavailable or cut-short level is `INCOMPLETE`, not a survival.
5. **Several L3 seeds**, derived from the study's name (section 7's rotation), never from the development range. One seed
   is weak: at the full budget, group axioms ⇒ commutativity was refuted with seed 1 and survived with seed 2.
6. **Scoring needs a basis** (sections 6 and 9): false only by a certified witness, a decision procedure for the axioms'
   theory, or a proof; true only by the last two. Admitted conjectures of unknown truth are counted and reported.
7. **Load-bearing**: "not shown" where the search found no witness, instead of "false". Certification uses the
   candidate without the dropped axiom.
8. **Permanent regression** (section 10): each admitted formula is evaluated in the left-zero semigroup, so rewording
   the identity, or proposing something that implies it, also fails.

L2 depends on wall-clock timeouts, so its outcome can differ between machines; a study records the machine.

**Second review (22 December 2026).** A second fresh agent attacked these fixes and found, among others, that `certify()`
could never return true, that a calibration algebra with a constant added passed as a holdout, and that levels given no
budget counted as run. Fixed. Two limits stay: an algebra that shares one operation with a used one, or is its mirror
image, is a different algebra here; and witnesses for formulas with "exists" need Mathlib to certify.
