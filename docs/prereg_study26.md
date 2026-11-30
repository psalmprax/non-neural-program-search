# Study 26, registered before any test task exists (30 November 2026)

## Question

Study 25 compared a learned search written in Python with a plain search written in C. This study holds
the language and the search fixed: one bottom-up search in C (`oeg.c`, built on `oe.c`), run with
and without learned guidance. Does learning make the same search better per CPU second?

## The search and the arms

`oeg.c` keeps each value once (observational equivalence, as `oe.c`) and works through cost
buckets. A line `f(a, b)` is tried in bucket `cost(f) + prio(a) + prio(b)`, or `cost(f) + prio(a)` when
`b` is an input or one of `a`'s own lines; a new value `c` gets `prio(c) = max(base(c) + pen(c),
bucket)`, where `base` sums the function costs only. A value's penalty is therefore not passed on to
the values built from it (the finding of study 20). Lines are counted with shared results once, and
programs have at most as many lines as the task needs.

| arm | function costs | value penalty |
|---|---|---|
| `plain` | all 1 | none |
| `guide` | `1 + min(6, floor(-log p(f)))`, with `p(f)` the guide's highest probability for `f` over the lines | none |
| `val` | all 1 | `min(8, round(-2 - z))` if positive, `z` the value scorer's raw score |
| `guide+val` | as `guide` | as `val` |

- **Guide.** The per-line guide of studies 16-24 (38 boosted-tree models on 1,186 task features),
  trained on 5-example tasks of 1-5 lines. Its CPU time for one task on its own (16 ms in
  development) is added to the clock of the arms that use it.
- **Value scorer.** 64 boosted trees of depth 4 on 50 relations between a new value and the target,
  computed in C. The relations cover lengths, equality, multisets, prefixes, suffixes,
  subsequences, element-wise offsets and factors, five reducers, the same for numbers, and two
  measures of progress over the best input; the number of lines is not among them. The scorer
  scores only new values that are kept (never copies, crashes or candidates for the last line).
- **Training.** Traces of the `plain` search on 3,000 generated 5-example tasks of 2-5 lines (not
  certified). A value is positive when it equals a line of the task's program; about 200,000 rows.
  The trees in C give LightGBM's raw score (`test_oeg.py`).

Each run uses one of three fixed orders of the 38 functions (`run25.order`). The learned arms pair
order k with training seed 22 + k (23, 24, 25).

## Tasks

Seed 26 (never used). Five examples, lists of 0 to 5 elements, numbers 0 to 5, values within ±50,
the benchmark's interpreter. Each task is certified by the exact search of `oe.c` (no time limit) to
have no program of fewer lines than its reference. Three cells, 150 tasks each:

| cell | generator | lines |
|---|---|---|
| bench 6 | study 24's | 6 |
| bench 5 | study 24's | 5 |
| habits 6 | inputs may go unread; an output may equal an input in up to 4 of the 5 examples | 6 |

The learned parts never see a 6-line task, so the 6-line cells also test length generalization.

## Measure and budgets

**Right:** a program that fits the 5 examples within the budget and gives the reference program's
output on 20 fresh inputs (mean over the three runs). **Fits:** any program that fits. Budgets: CPU
seconds end to end (0.05, 0.1, 0.31, 1, 3; guide time included), CPU seconds of the search alone, and
executed lines (10⁶, 10⁷). A run stops at the first fit or after 3 CPU seconds.

## Registered tests

Paired bootstrap over tasks, 10,000 resamples, 95% interval. "A ahead" if the interval of A − B is
above 0, "B ahead" if below, inconclusive otherwise. Forecasts from development (seed 100, 40 tasks per
cell, two runs):

| test | cell | budget | difference | forecast |
|---|---|---|---|---|
| G1 | bench 6 | 1 s | `val` − `plain`, right | `val` ahead (+15.0) |
| G2 | bench 6 | 1 s | `guide+val` − `plain`, right | ahead (+12.6) |
| G3 | bench 6 | 1 s | `guide` − `plain`, right | ahead (+8.8) |
| G4 | bench 6 | 3 s | `val` − `plain`, right | ahead (+7.4) |
| G5 | habits 6 | 1 s | `val` − `plain`, right | ahead (+17.5) |
| G6 | bench 5 | 0.1 s | `val` − `plain`, right | ahead (+18.8) |
| G7 | bench 5 | 1 s | `val` − `plain`, right | inconclusive (−1.2) |
| G8 | bench 6 | 1 s | `val` − `plain`, fits | ahead (+42.5) |
| G9 | bench 6 | 1 s | `guide+val` − `val`, right | inconclusive (−2.4) |

G1 is the main question. G9 asks whether the guide adds anything once the scorer is there.

## Reported without a pass mark

Every budget and arm; right among fits; executed lines and scored values per CPU second; tasks whose
reference program reuses a result against tree-shaped ones.

## Development (seed 100)

`results/summary_study26_dev.json`. On 6-line tasks within 1 s: `plain` 1.2% right (5.0% fits), `guide`
10.0%, `val` 16.2% (47.5%), `guide+val` 13.8%. Within 3 s: 13.8, 22.5, 21.2, 18.8. On 5-line tasks the
plain search is as good from 0.31 s on (62.5 against 63.7). Programs that fit are right 59% of the
time for `plain` and 51-55% for the learned arms. The value scorer slows the search from 6.6 to 5.3
million executed lines per CPU second. The first development run compared tree thresholds in single
precision. That was fixed before this registration (LightGBM compares in double precision), and the
development figures above come from the rerun.

## How the review of 30 November was followed

1. **A regime that is not saturated.** Adopted: 5 examples, certified 6-line tasks (the plain search
   fits 5% within 1 s), 5-line tasks, a habits split, and length generalization. Not done: the second
   regime (values up to 10,000, longer lists), because `oe.c` holds values as 8-bit numbers.
2. **A compact scorer inside C.** Adopted, as above.
3. **Non-accumulating costs in buckets; no line count among the features.** Adopted. Two progress
   features (change over the best input) are included.
4. **Arms.** `plain`, `guide`, `val` and `guide+val` are built, all in the same binary, with the guide's
   time charged. Not built: the arm with generated relations (porting the generated pool of
   `relkern.c` into this search is left open), and no symbolic look-ups. Tree-shaped and reusing
   programs are reported apart.
5. **First fit only, several budgets.** Adopted; no choosing among fits.

Code at registration: SHA-256 in `prereg_study26.json`.
