# UMSD-DEFINITIONS-001 results: Phase 2, definitions by compression (22 December 2026)

**Registration:** [prereg_umsd_definitions_001.md](prereg_umsd_definitions_001.md), commit `b5da68f`, pushed before the corpora were
drawn. **Rows:** `results/umsd_definitions_001/`. **Scoring:** `scripts/umsd_definitions/analyse_001.py` writes `summary.json`.

## Result: Phase 2 fails

| # | outcome | passes when | result | verdict |
|---|---|---|---|---|
| Q1 | definitions that transfer to both targets, over all admitted | at least 20% | 3 of 3 | **pass** |
| Q2 | the real corpora's saving against 200 random sets | (1 + sets that save at least as much) / 201 ≤ 0.05 | 52/201 = 0.259 | **fail** |
| Q3 | overlap of the two cost models' definitions, every cycle | at least 60% | 50%, 67%, 67% | **fail** |

## What was found

Three definitions: **(x·y)·z**, **x·(y·z)** and **x·(y·(z·x))**. The first two are the two ways to bracket three things. The same two
came out of all 200 random sets. The third came out of none of them, but a third definition of some kind is common: 50 of the 200 random
sets have one or two more, such as x·(x·y) (21 sets) or (x·y)·y (12).

| | real laws | 200 random sets |
|---|---|---|
| saving on held-out laws, declarations not charged | 11.71% | median 11.40%, range 10.90% to 13.46% |
| saving in cost units, declarations charged | 320 | median 332; 195 of 200 save at least as much |

- **What decides Q2 is whether a set yields a third definition at all.** All 50 random sets with three or more save at least as much
  as the real corpora; of the 150 with only the two bracketings, one does. The 51 is mostly the rate at which chance gives a third.
- **Q1 says nothing by itself.** All 200 random sets pass it too: a bracketing shortens any set of laws.
- **Q3** failed in the first cycle, when the source held 40 laws. 171 of the 200 random sets pass Q3, so the real corpora did worse
  here than most random ones; one set of real corpora cannot say whether that is more than chance. The overlap is below 100% because
  cost model B never finds x·(y·(z·x)).
- Cycles 1 and 2 were accepted by the specification's own rule (held-out cost falls, and no consequence is lost; only 1 of 120 is
  counted before and after, so the second half is nearly empty); cycle 3 added nothing and was not. The kill rule did not fire. No
  equivalence was flagged.

**What it means.** The real laws save slightly more than the median random set (more than 149 of 200), which is well within chance.
This gives no evidence that compression, as set up here, finds more than how laws are written. That holds for this grammar (one binary
operation, laws of at most 4 operations) and this cost model; richer signatures or longer texts were not tried.

## Forecasts

Q1 passes: right. Q2 fails: right. **Q3 passes: wrong.** The registration also expected only the two bracketings; a third came out.

## Limits

- The random laws are laws of the same test side with the same operations and depth, so they are real equations but not consequences
  of a common theory. The comparison is with "any laws of this shape", which is the question asked.
- One draw of real corpora. Q2's p-value is about that draw.
- The 480 real laws and the random ones come from the same pool: a random set shares a median of 134.5 of its 480 laws with them
  (range 119 to 154), which blunts the comparison.
- No theory occurs twice by number, but some are logically equivalent: E3559 and E3765, E4628 and E4662, and E2728 and E3205 sit in
  different corpora, E38 and E3531 in the same one. Six of the theories' laws are also statements of the corpora. This could only
  have favoured the real corpora.
- The rows list a cycle's live definitions by name. To reproduce a saving, apply them in the order of each cycle's `admitted` list.
- After the development rehearsal the design was known to be likely to fail Q2; it was run unchanged because that was the approved
  plan.

## Deviations

None in the run. The scoring script was written after it and is not among the registered hashes; the criteria are the registered ones,
and an independent reviewer rebuilt all corpora from the seeds and got the same numbers with separate code. Time: 150 s summed over
two processes.
