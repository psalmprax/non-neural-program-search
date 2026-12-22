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
came out of all 200 random sets. The third came out of none of them, but it does not lift the saving clear of the random sets:

| | real laws | 200 random sets |
|---|---|---|
| saving on held-out laws, declarations not charged | 11.71% | median 11.40%, range 10.90% to 13.46% |
| saving in cost units, declarations charged | 320 | median 332; 195 of 200 save at least as much |

- **Q1 says nothing by itself.** All 200 random sets pass it too: a bracketing shortens any set of laws.
- **Q3** failed in the first cycle, when the source held 40 laws. 171 of the 200 random sets pass Q3, so the real corpora did worse here
  than most random ones; one set of real corpora cannot say whether that is more than chance.
- Cycles 1 and 2 were accepted by the specification's own rule (held-out cost falls); cycle 3 added nothing and was not. The kill rule
  did not fire. No equivalence was flagged.

**What it means.** Compression as set up here finds how laws are written, not what they say. That holds for this grammar (one binary
operation, laws of at most 4 operations) and this cost model; richer signatures or longer texts were not tried. The registration's
terms for "Q1 without Q2" apply: the definitions abbreviate the language of the laws.

## Forecasts

Q1 passes: right. Q2 fails: right. **Q3 passes: wrong.** The registration also expected only the two bracketings; a third came out.

## Limits

- The random laws are laws of the same test side with the same operations and depth, so they are real equations but not consequences of
  a common theory. The comparison is with "any laws of this shape", which is the question asked.
- One draw of real corpora. Q2's p-value is about that draw.
- The 480 real laws and the random ones come from the same pool, so a law can occur in both.
- After the development rehearsal the design was known to be likely to fail Q2; it was run unchanged because that was the approved plan.

## Deviations

None. Time: 150 s summed over two processes.
