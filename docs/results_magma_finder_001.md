# MAGMA-FINDER-001 results: five known hard models, no size given (23 December 2026)

**Registration:** [prereg_magma_finder_001.md](prereg_magma_finder_001.md), commit `e18b8ec`, pushed before any sealed law was opened. **Rows:**
`results/magma_finder_001/rows.jsonl`. One run; the registered files were unchanged at its end.

## Result: fails, four of five

| | law | model found | automorphism | Lean | search |
|---|---|---|---|---|---|
| A | E5296 | 17 elements | one 17-cycle | accepted | 18 s |
| B | E5363 | 17 | one 17-cycle | accepted | 19 s |
| C | E22823 | 17 | a fixed element and a 16-cycle | accepted | 53 s |
| D | E1286 | 7 | none assumed (complete search) | accepted | 1.4 s |
| E | E12820 | **none** | | | 5,958 s, the whole budget |

The criterion was all five. The sizes found for A to D are the ones on record. A second evaluator that shares no code with the finder agrees
on the four tables. No false model was reported.

## The miss

A model of E12820 with 26 elements is on record. The finder spent 165 billion law checks on it. Between sizes 2 and 8 the solver says that there
is none. For sizes 9 to 40 it closed 160 pairs of size and cycle type and left 148 open.

At size 26, tables with these automorphisms do not exist, by exhaustion: one 26-cycle; one or two fixed elements and one cycle for the rest;
two fixed elements and any number of equal cycles. Still open at size 26 are two 13-cycles, one fixed element with five 5-cycles, and
thirteen 2-cycles. The model on record has one of these three, or a symmetry that was not tried, or none. Its table was not looked at.

"By exhaustion" rests on the C program, which is tested against brute force up to size 4; it leaves no proof that another program can check.

## What it shows

- With an assumed symmetry, models of size 17 are found in under a minute on one core. The older search stopped at size 6.
- It shows parity at best. These models are public, and Mace4 is reported to have found the size-17 ones quickly.
- **The finder is not ready for the open laws.** It has nothing to offer when a model has little symmetry and is too large for a complete search.

## What the registration says happens next

One redesign, on development laws only, then one second attempt, reported as such. It will not be blind: the first attempt has shown that
E12820 is the hard one, and that size 26 leaves three of the tried types open. If any law is then missed, the campaign on open laws ends.

## Forecasts

D almost surely: right. A, B and C about three in four each: all three found. E less than one in two: missed. All five about one in four: it failed.

## Deviations

None. The registration states what was known before: one development law had a 17-element model with a 17-cycle, as A and B turned out to have. Whether
it is equivalent to one of them has still not been checked.
