# Study 28, registered before any test task exists (1 December 2026)

## Questions

Studies 26 and 27 found that a small learned value scorer inside the fast C search beats the same search
without it, per CPU second, on DeepCoder-style tasks that need 6 lines, also when its relations are made
from the language (study 27). Everything so far was one vocabulary. This study asks:

1. **Does the method carry to other vocabularies?** In three new ones (integer lists with values up to
   ±10,000; strings; 32-bit bit-vectors), the same procedure, redone on each vocabulary's own development
   seed: does the scorer on generated relations beat the plain search per CPU second? Which vocabulary
   gains most, and is there one where it does not pay?
2. **Is a hybrid needed?** One scorer on features that do not depend on the vocabulary, trained on all
   three vocabularies together (`uni_pool`), against the same kind of scorer trained on the vocabulary
   alone (`uni`). And the strongest form: the same scorer trained on the other two vocabularies only
   (`uni_loo`), tested on a vocabulary it has never seen.

## The engine (`xe.c`) and the vocabularies

`xe.c` is the search of studies 25-27 with the vocabulary plugged in at compile time. On the DeepCoder-style
language it reproduces `oeg.c` and `oe.c` exactly (same lines executed, same programs; `test_xe.py`). Each
vocabulary has two types, a sequence and a number, at most two arguments per function, and a C interpreter
checked against a Python one.

| vocabulary | values | functions | examples of functions |
|---|---|---|---|
| `il` integer lists | lists of up to 12 numbers within ±10,000 (16-bit cells); inputs up to 8 elements | 38 | sum, length, argmax, sort descending, prefix sums, differences, last digit, unique, every other element, take, add to each, keep those above n, zip add, concatenate |
| `st` strings | strings of up to 24 characters; numbers within ±64 | 38 | upper, title case, trim, first and last word, text before and after a comma, dash, @ or dot, digits only, initials, length, left, right, find, join with a space |
| `bv` bit-vectors | 32-bit numbers, arithmetic wraps around, nothing crashes | 30 | not, negate, shifts, lowest set bit, clear lowest bit, popcount, and, or, xor, add, multiply, and-not, unsigned min |

Input samplers: integer lists with a value range drawn per list; strings from templates with the shapes of
spreadsheet text (names, e-mail addresses, dates, phone numbers, codes, comma lists, file names, padded text);
bit-vectors from a mix of uniform, small, negative, power-of-two and repeated-byte numbers.

## The method, the same in every vocabulary

- **Generated relations.** Slots: the target, and the target passed through each one-argument function
  that takes the target's type. A new value is compared with each slot by one fixed set of 22 generic
  comparisons (for a sequence slot: equal, same length, same multiset, set within, set contains, prefix of,
  has prefix, suffix of, has suffix, share of equal positions, part of, contains, and for a number value
  occurs in, is the length of; for a number slot: contains, length is, equal, smaller, larger, bits within,
  bits contain, share of equal bits). Pools: 306 (`il`), 384 (`st`), 166 (`bv`) relations. The 22
  comparisons were written by hand once, for sequences and numbers in general; nothing is written per
  vocabulary.
- **`gen`**: the 50 relations with the most gain in boosted trees fitted on the vocabulary's training
  traces, and the function that made the value; 64 trees of depth 4.
- **Universal features** (69): for each of the 22 comparisons its value on the target itself, its maximum
  and its mean over the transformed slots; the value's type, the target's type, the function's number of
  arguments. Their width and meaning do not depend on the vocabulary. **`uni`**: 64 trees on them, trained
  on the vocabulary's traces; **`uni_pool`**: trained on the traces of all three vocabularies (the same
  number of rows from each); **`uni_loo`**: trained on the other two vocabularies only.
- **Training traces.** The plain search on 750 generated tasks of each length from 2 to one line below the
  vocabulary's shorter test cell (`il`, `st`: 2-5 lines; `bv`: 2-4), not certified; a value is positive
  when it equals a line of the task's program.
- **Penalty**: study 26's, `min(8, round(zref − z))` when positive, with `zref = −3` in every vocabulary and
  arm (chosen in development, below).

## Tasks

Test seed 31 (never used). Five examples per task, certified by the exact search to need their length. Two
cells per vocabulary, 100 tasks each: the length at which the plain search mostly has not finished within
one CPU second in development, and one line less.

| vocabulary | hard cell | easier cell |
|---|---|---|
| `il` | 6 lines | 5 lines |
| `st` | 6 lines | 5 lines |
| `bv` | 5 lines | 4 lines |

Training seeds 32, 33, 34; run k uses order k of the vocabulary's functions and training seed 31 + k. The
learned parts never see a task as long as either test cell of `il` and `st`, or the hard cell of `bv`.

## Measure, budgets, statistics

As studies 26-27. **Right:** a program that fits the 5 examples within the budget and gives the reference
program's output on 20 fresh inputs, mean over the three runs; **fits:** any program that fits. CPU seconds
(0.1, 0.31, 1, 3; no arm has a guide) and executed lines. A run stops at the first fit or after 3 CPU
seconds. Paired bootstrap over tasks, 10,000 resamples, 95% interval; "A ahead" if the interval of A − B is
above 0, "B ahead" if below, else inconclusive.

## Registered tests

Forecasts from development (seed 100, 60 tasks per cell, one run; the scorer arms of batch b, after the
universal features were made faster). A forecast is "ahead" only where the development interval excludes
zero.

| test | cell | budget | difference | forecast (development) |
|---|---|---|---|---|
| IL1 | il 6 | 1 s | `gen` − `plain` | `gen` ahead (+6.7, +1.7 to +13.3) |
| IL2 | il 6 | 3 s | `gen` − `plain` | `gen` ahead (+16.7) |
| IL3 | il 5 | 1 s | `gen` − `plain` | inconclusive (−1.7) |
| IL4 | il 6 | 3 s | `uni_loo` − `plain` | `uni_loo` ahead (+15.0) |
| IL5 | il 6 | 3 s | `uni_pool` − `uni` | `uni` ahead (−6.7, −13.3 to −1.7) |
| IL6 | il 6 | 3 s | `gen` − `uni` | inconclusive (0.0) |
| ST1 | st 6 | 1 s | `gen` − `plain` | `gen` ahead (+26.7) |
| ST2 | st 6 | 3 s | `gen` − `plain` | `gen` ahead (+18.3) |
| ST3 | st 5 | 1 s | `gen` − `plain` | `gen` ahead (+8.3, +1.7 to +16.7) |
| ST4 | st 6 | 3 s | `uni_loo` − `plain` | inconclusive (−3.3) |
| ST5 | st 6 | 3 s | `uni_pool` − `uni` | inconclusive (−3.3) |
| ST6 | st 6 | 3 s | `gen` − `uni` | inconclusive (+5.0) |
| BV1 | bv 5 | 1 s | `gen` − `plain` | inconclusive (−3.3) |
| BV2 | bv 5 | 3 s | `gen` − `plain` | `plain` ahead (−6.7, −13.3 to −1.7) |
| BV3 | bv 4 | 1 s | `gen` − `plain` | inconclusive (−1.7) |
| BV4 | bv 5 | 3 s | `uni_loo` − `plain` | inconclusive (+1.7) |
| BV5 | bv 5 | 3 s | `uni_pool` − `uni` | inconclusive (+5.0, 0.0 to +11.7) |
| BV6 | bv 5 | 3 s | `gen` − `uni` | inconclusive (−1.7) |

Tests 1-3 of each vocabulary answer question 1, tests 4-5 question 2, test 6 whether the vocabulary's own
chosen relations beat the vocabulary-free features.

**Which vocabulary is "best"** is not one test: the study reports, per vocabulary, the gain of `gen` over
`plain` on the hard cell (tests 1 and 2) and where it does not pay. Development's answer to compare
against: strings gain most (+26.7 at 1 s), integer lists gain (+6.7 at 1 s, +16.7 at 3 s), bit-vectors do
not (−3.3 and −6.7). Per executed line the scorer is ahead on bit-vectors too (within 10 million lines 23.3%
against 15.0% right, batch a), but a bit-vector line is so cheap that the plain search runs more lines per
second than any scorer can make up for: scoring a value costs microseconds, a line a fraction of one.

## Reported without a pass mark

Every budget, arm and cell; right among fits; executed lines and scored values per CPU second; held-out AUC
of every scorer, the pooled ones on each vocabulary; the relations chosen per vocabulary and seed; each test
per run.

## Development (seed 100)

`results/explore28_*.json` (calibration: how fast certification is, how far the plain search gets),
`results/summary_study28_dev.json`, `results/summary_study28_dev_estimates.json` (the registered tests on
development data). Two batches: batch a compared zref −1, −2, −3 for `gen` and ran the universal arms at −2;
summed over the three hard cells, −3 was best at 1 s (50.1 against 48.3 and 36.7 right) and at 3 s (83.4
against 73.4 and 64.9), so it was adopted for every arm. Between the batches the universal features were made
faster (one slot at a time with element filters, identical slots computed once, only the comparison kinds
the trees read; the searches are unchanged, `test_xe.py` checks it): 1.3-1.6 times. They remain the slowest
arm (on strings 1.0-1.5 million executed lines per CPU second, against 2.4 for `gen` and 5.7 for `plain`).
The machine restarted twice during development; the runs resume from their files.

Held-out AUC on the development traces: `gen` 0.867 (`il`), 0.950 (`st`), 0.857 (`bv`); `uni` 0.850, 0.944,
0.823; `uni_pool` 0.830, 0.943, 0.795; `uni_loo` (the vocabulary never seen) 0.787, 0.883, 0.705.

## How the request was followed

The request was to build all three proposed vocabularies, test which is best, and whether a hybrid is
needed. All three are built on one engine; "best" is read as where the method pays per CPU second; "hybrid"
as one scorer for all vocabularies (pooled, and trained without the vocabulary at all). A second training
round and a choice among fits, proposed earlier, are not in this study.

Code at registration: SHA-256 in `prereg_study28.json`.
