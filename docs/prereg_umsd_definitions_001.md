# UMSD-DEFINITIONS-001: Phase 2 registration (22 December 2026, after Phase 1's results, before this study's corpora are drawn)

**Specification:** `docs/umsd_definition_discovery_v0.1.md` with its amendment 1. **Code:** `scripts/umsd_definitions/study_001.py`;
hashes in `docs/prereg_umsd_definitions_001.json`.

## 1. Question

Do definitions found by compressing one body of true laws shorten true laws they were not built from, and by more than definitions
found the same way in random laws?

## 2. Corpora (seed 42001)

The laws and proved outcomes of UMSD-HOLDOUT-001, test side. Four disjoint corpora (source, two transfer targets, held-out) of 120
laws: 5 theories each (a law that does not imply x = y and has at least 60 proved consequences on the test side), 24 of each one's
consequences drawn at random. No law and no theory occurs twice. **Random corpora:** 200 sets (seeds 42100 on); each law is replaced by
a random test law with the same number of variables and the same operations and depth on each side.

## 3. What runs

Three cycles; the source grows by 40 laws a cycle. Each cycle runs under both frozen cost models, B with definitions and ledgers of
its own. New definitions go to the transfer test on both targets; one that fails is retired and not proposed again. Then the held-out
corpus is rewritten with the definitions that are left. The random sets go through the same code.

**Saving** = the share of the held-out corpus's cost (model A) that the definitions remove, declarations not charged; the charged
figure is reported.

## 4. Primary outcomes

| # | outcome | passes when |
|---|---|---|
| Q1 | transfer: definitions that pass both targets, over all definitions admitted in the three cycles | at least 20% |
| Q2 | the real corpora's saving against the 200 random sets | (1 + sets that save at least as much) / 201 ≤ 0.05 |
| Q3 | overlap of the two cost models' definitions (Jaccard), every cycle | at least 60% |

Phase 2 passes when all three do. Q1 without Q2 means that the definitions abbreviate the language of the laws, not their content.

## 5. Reported without a pass mark

Every definition and its ledger; the kill rule; section 8's acceptance per cycle (a cycle that adds nothing cannot lower the cost, so
it is not accepted); equivalence flags; the distribution over the random sets; time.

## 6. Seen before registration

One rehearsal on development laws (seed 990301, 6 random sets). Both real and random corpora gave the same two definitions,
d(x, y, z) = (x·y)·z and x·(y·z); both transferred; the real corpora saved 10.41% and the random ones 10.54% to 10.79%. The design was
fixed in the approved plan and was not changed after this.

## 7. Forecasts

Q1 and Q3 pass, **Q2 fails**: the definitions will again be the two bracketings, which any set of laws of this size contains.

## 8. Deviations

In a dated amendment before the affected run.
