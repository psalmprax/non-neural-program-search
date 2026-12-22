# UMSD-HOLDOUT-001: Phase 1 registration (22 December 2026, before any test law is opened)

**Specification:** `docs/umsd_holdout_tiers_v1.md` with its amendment 1. **Code:** `scripts/umsd_holdout/study_001.py`; SHA-256 of
every file it runs in `docs/prereg_umsd_holdout_001.json`. The script stops if one of them changes after the sample is drawn.

## 1. Questions

1. Does the adversary refute false equational implications, never a true one, and what does each level add?
2. Does putting the adversary in the proposer's loop (version 0.3) give a better score than version 0.2?

## 2. Data

The Equational Theories Project (github.com/teorth/equational_theories, commit `c680a76`, Apache-2.0): 4,694 laws of one binary
operation and the outcome of every implication between them. Only outcomes proved in Lean count (190 others are left out). 646
implications that the project lists as false but true in every finite magma are marked apart: no finite search can refute them, so
they are never drawn as false pairs. `src/etp_laws.py` pins the files.

**Split:** a hash of each law together with its mirror image, so both fall on one side: 1,172 development laws, 3,522 test laws.
No outcome enters. Pairs and theories are drawn from test laws only.

## 3. Samples (seeds 41001 and 41002)

A *theory* is a test law other than x = x that does not imply x = y. For a pair (E, F), E is a theory and F a test law other than
x = x and E; both are drawn uniformly until the wanted outcome comes up. No pair is drawn twice.

- **200 random false** pairs; **60 true** pairs.
- **60 hard false** pairs: false pairs drawn on in the same way, kept when level 1 finds no countermodel with up to 3 elements (at
  most 50,000 draws; fewer than 60 is reported).
- **40 theories** with at least 4 nontrivial models of size 2 or 3 up to isomorphism, in random order; two of those models, drawn at
  random, are the training tables.

## 4. What runs

- **Adversary:** `search` at the specification's full budget (level 1 to size 3; level 2 at size 4, 20 calls of 2 s; level 3 at sizes 5
  and 6, 10,000 restarts of 2,000 steps, per seed) with two seeds derived from the study's name.
- **Version 0.2:** the unchanged enumerator (depth ≤ 2, three variables) on the two training tables.
- **Version 0.3:** `src/umsd/axiom_proposer_v3.py`, given the theory's law as its axiom, up to 5 rounds; adversary in the loop at a
  smaller budget (3 level-2 calls, 100 level-3 restarts, the third seed).
- **Confirmation (H2):** for each theory one new nontrivial model of size 4 or 5, not a training or calibration algebra, used once
  through the ledger against version 0.3's admitted laws.
- **Certification:** every witness of the adversary arm goes to the Lean 4.19.0 kernel. An uncertified witness is no refutation.

**Truth** comes from the table (basis: proof). Admitted laws with more than 4 operations are not in it: they are counted, not scored.

## 5. Primary outcomes

| # | outcome | passes when |
|---|---|---|
| P1 | soundness | no witness against any of the 60 true pairs, and no true law refuted inside version 0.3 |
| P2 | random false pairs refuted with a certified witness | at least 190 of 200 |
| P3 | version 0.3 against 0.2, summed over the 40 theories: score (−19 per false law admitted, +1 per true) | higher score, and at least 90% of the true laws that 0.2 admits |

**What P2 and P3 can and cannot show.** On development laws level 1 alone refuted 99% of random false pairs, so P2 mostly checks that
the machinery holds on new laws. Version 0.3 is version 0.2 with refuted laws removed and is told the axioms, so if P1 holds, its score
cannot be lower and it loses no true law: P3 can fail only if 0.2 admits no false law. The numbers of interest are the next ones.

## 6. Reported without a pass mark

- Hard false pairs refuted, by level and countermodel size, with a 95% Clopper–Pearson interval; the pairs that survive, with the
  budget each used. Nothing told us what to expect here.
- False laws that version 0.3 still admits, per theory; how many of them the confirmation algebras falsify.
- Admitted laws outside the table; quarantined or incomplete searches; time.

## 7. Stop rule

One witness, certified or not, against a true pair or a true law means that the generator, the evaluator, the reader or the table is
wrong. The study stops there and is reported as failed.

## 8. Seen before registration

Development laws only: 1,397 random false pairs at level 1 (1,383 refuted), 300 true pairs (none refuted), 12 hard pairs, version 0.3 on
8 theories, and one full rehearsal of the script on 28 pairs and 4 theories (23 of 23 witnesses certified). Counts over the whole table
(how many outcomes are true, false, unproved) were printed; no test law's row or text was looked at. The seven textbook theories of an
earlier pilot are not used.

## 9. Forecasts

P1 to P3 pass. Hard false: 70% to 95% refuted, most at size 4 to 6. Version 0.3 admits no, or almost no, false law that is in the table.

## 10. Deviations

Anything changed after this goes in a dated amendment before the affected stage. Level 2 stops on wall-clock time, so its outcome can
differ on another machine; this one has two cores, both in use during the run.
