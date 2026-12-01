# Study 29, registered before any test task exists (2 December 2026)

## Why this study

Study 28 found that a small learned value scorer (`gen`) inside the C search beats the same search without it
on 6-line strings and integer lists, but not on 5-line bit-vectors. Reviews of study 28 asked for things it did not
have: baselines that learn something simple instead of nothing; alternation of the plain and the scored order;
pooled scorers compared on equal own data and with more capacity; engine fixes (pairs of arguments that can never
fit; values whose first derivation blocks later programs); a fresh test seed; timed runs on their own; a check that
no test program is a training program in disguise; primary tests named in advance. This study does those,
except where stated under "Not done".

## Questions

1. **Is the scorer better than simple learned baselines?** `static`: costs and order from how often each
   function occurs in the training programs (a fixed prior, as a probabilistic grammar would give). `t0`: costs
   and order from per-task probabilities that each function is in the program, predicted from the examples before
   the search starts (the DeepCoder idea, here with boosted trees on the universal features of each input; its CPU
   time is charged to the budget). **Primary tests P1-P6.**
2. **Does the scorer add to the prior?** `gen_static`: the scorer with `static`'s costs and order.
3. **Alternation.** `alt`: one bucket of the plain order, then one of the scored order, over one value store.
   And, computed from the plain and `gen` runs, `portfolio`: the two with separate stores sharing the CPU equally.
4. **Pooled scorers, on equal terms.** `uni_m`: the vocabulary's own rows only, as many as it gives the pool.
   `pool` (study 28's `uni_pool`), `pool3` (three times the trees), `pool3_id` (and the vocabulary as a feature),
   `loo3` (the other two vocabularies only, three times the trees).
5. **The engine.** How much the exact pair filters save (measured on the same work); how often the search goes
   through every candidate without a fit, and what the restart with copies recovers (`plain` − `plain_nr`,
   `gen` − `gen_nr`).
6. **How much faster is `gen` than `plain` where both get there?** The plain search up to 30 CPU seconds on 30
   tasks of each hard cell.

## The engine (`xe.c`), changed since study 28

- **Exact pair filters.** In the loop over pairs of argument values, pairs that the candidate test would reject
  without running a line are no longer looked at. A value that has no room for one more line pairs only with
  inputs (its own lines go by another route), and for a computed first argument only second arguments with room
  for one more line are read, from a sub-list of the pool kept in pool order. Pairs with no line in common whose
  candidate would have too many lines are skipped before their lines are merged (64-bit masks). The candidates
  run, the values and the programs are exactly those of study 28's engine (`test_pair_filter`; 67 of 67 study 28
  test runs reproduced; the DeepCoder parity check with `oeg.c` and `oe.c` passes). On the same work (each study
  28 cell's first 40 test tasks, run until the number of candidates study 28's engine ran in 1 s) the CPU time
  falls by a factor 0.99-1.03 in the hard cells, 1.09-1.45 in the 5-line integer-list and string cells, and 1.8 and
  19.6 in the 4-line bit-vector cells (the 19.6 comes mostly from a few tasks where the old engine spent long
  stretches on pairs it could never use). `results/audit29b_*.json`. A first version with the masks only gained
  about nothing (`results/audit29a_masks_*.json`, whose cycle-sampling estimate of the wasted share is not usable
  for cheap pairs: it exceeds 100% in one cell).
- **The value store, and the restart.** The store keeps one derivation per value, the first found. Development
  showed this makes the search incomplete: on the first 30 development tasks of 5-line integer lists, the plain
  search went through every candidate without a fit on 5, though each has a 5-line program. It is not about the
  number of lines (no value was found again with fewer lines in those searches) but about which lines: a value
  first found from other lines cannot share lines with the rest of the program. Keeping a copy of a value found
  again with as many or fewer lines but other ones (store mode 2) finds 4 of the 5 within half a second, but in
  the hard cells it slows the search badly (`plain` on 6-line strings: 5 of 30 right with study 28's store, 0 with
  copies), so it is used only as a **restart**: when a search has gone through every candidate without a fit, it
  starts again in mode 2 for the rest of the budget. Before the restart a search is exactly study 28's.
  `results/dupl29_*.json` has all four store modes measured (0: study 28's; 1: copies only with fewer lines; 2;
  3: copies whenever the lines differ). While measuring them, a fault in how the table of values grew with copies
  was found and fixed (it re-entered every copy; with no copies the table gives the same value for every lookup as
  before).
- **Alternation** (`alt`): the plain order (family 0) and the scored order (family 1) each run their own loop over
  buckets, in two threads that take turns holding one lock, in slices of work (32,768 units: 8 per candidate run,
  1 per candidate looked at; so a run repeats exactly), handing over only at the head of a loop over candidates. One
  value store; a new value goes into both families' pools, at the bucket its own order gives it (at least the bucket
  that family is on). A program found, or the time limit, ends both; a family that runs out leaves the other alone.
  A first version took turns by whole buckets in one thread. An outside review of 2 December showed it could not
  work, and the code confirms it: a value's scored priority is never below its plain one, so at each bucket the
  scored family met only candidates the plain family had already run (development, 6-line integer lists: 0 of 30
  right, against `gen`'s 7). On 20 development tasks of each hard cell the threaded version gets 0, 7 and 9 right
  (integer lists, strings, bit-vectors), `gen` 5, 7, 8 and `plain` 0, 5, 9.
- **Counters**: dropped re-derivations with fewer lines, copies, skipped pairs, whether a search ran out.

## Not done, and why

- **6-line bit-vectors.** A test task of L lines is kept only if the exact search finds no program of L − 1 lines.
  For a 6-line bit-vector task that means searching every 5-line program: about 80 CPU seconds and 4 GB for a
  one-input task, and two-input tasks were killed by the memory limit at 5.7 GB (the machine has 8 GB). Bit-vector
  cells stay at 5 and 4 lines, as in study 28, and their scorers stay study 28's.
- **Study 30** (BUSTLE and SyGuS string tasks): nothing has been downloaded or looked up. It waits for the user's
  own permission to download the files.

## Tasks

Test seed 35 (never used). As study 28: five examples per task, certified by the exact search to need their length,
100 tasks per cell.

| vocabulary | hard cell | easier cell |
|---|---|---|
| `il` integer lists | 6 lines | 5 lines |
| `st` strings | 6 lines | 5 lines |
| `bv` bit-vectors | 5 lines | 4 lines |

Run k uses the k-th order of the vocabulary's functions and training seed 31 + k (32, 33, 34): study 28's traces,
`gen` scorers and selected relations are reused (the study 29 engine gives the same traces). New on the same
seeds: function frequencies, the `t0` model, the pooled scorers.

## Arms

| arm | what |
|---|---|
| `plain` | unit costs, the k-th function order, no scorer |
| `static` | cost of function f: 1 + round(0.5 · log2(p_max / p_f)), p from function counts in the training programs (add-one); most frequent first |
| `t0` | the same, with p from a model of which functions a task's program has: one LightGBM model (200 trees) over (task, function) rows, features: input count, output and input types, the 69 universal features of each input; prediction time charged |
| `gen` | study 28's scorer (50 generated relations and the function, 64 trees), zref −3 |
| `gen_static` | `gen` with `static`'s costs and order |
| `alt` | the plain order and `gen`'s in two threads taking turns in slices of work, over one store |
| `uni_m` | 64 trees on the universal features of the vocabulary's own rows, as many as it gives the pool |
| `pool` | 64 trees, all three vocabularies, equal rows (as study 28's `uni_pool`) |
| `pool3` | as `pool`, 192 trees |
| `pool3_id` | as `pool3`, with the vocabulary as a feature (its splits are resolved before the search) |
| `loo3` | 192 trees, the two other vocabularies only |
| `plain_nr`, `gen_nr` | computed: the same runs, a run that restarted counts as no program |
| `portfolio` | computed: `plain` and `gen` sharing one CPU in equal slices with separate stores (solved by b if either is by b/2) |

Every arm restarts with copies when its search runs out. `plain`, `static`, `t0`, `gen`, `gen_static`, `alt` run on
every cell; the five universal scorers on the hard cells. Every timed run is solo: one search process at a time on
the machine, nothing else running. The plain search also runs up to 30 CPU seconds on the first 30 tasks of each
hard cell (order 1).

## Measure and statistics

As study 28. **Right:** a program that fits the 5 examples within the budget and gives the reference program's
output on 20 fresh inputs; mean over the three runs. CPU seconds 0.1, 0.31, 1, 3. Paired bootstrap over tasks,
10,000 resamples, 95% interval and two-sided p. **Primary tests P1-P6 are judged after Holm's correction over the
six (family-wise 0.05);** every other test by its 95% interval ("a ahead" above 0, "b ahead" below, else
inconclusive).

**Overlap check** (`overlap29.py`): every test program is run on 40 inputs per signature and compared with every
training program of seeds 32-34; matches are confirmed on 500 more inputs. If any test task computes a training
program's function, the primary tests are also reported without those tasks (as a check, not a second verdict).
On the development tasks: 1 of 240 (a 5-line string task equals a 5-line training program).

## Registered tests

Forecast: the verdict the same rules give on development (30 tasks per cell, three runs each; Holm over P1-P6 for the
primary tests). Development difference in points with its 95% interval. With 100 test tasks per cell the test has more
power than development, so some forecasts of "inconclusive" are expected to turn out otherwise.

| test | primary | cell | budget | difference | development | forecast |
|---|---|---|---|---|---|---|
| P1 | yes | il 6 | 3 s | `gen` − `static` | +7.8 (-1.1 to +17.8) | inconclusive |
| P2 | yes | st 6 | 3 s | `gen` − `static` | +14.4 (-1.1 to +31.1) | inconclusive |
| P3 | yes | bv 5 | 3 s | `gen` − `static` | +2.2 (-4.4 to +11.1) | inconclusive |
| P4 | yes | il 6 | 3 s | `gen` − `t0` | +14.4 (+5.6 to +25.6) | `gen` ahead |
| P5 | yes | st 6 | 3 s | `gen` − `t0` | +21.1 (+5.6 to +37.8) | inconclusive |
| P6 | yes | bv 5 | 3 s | `gen` − `t0` | +5.6 (-3.3 to +16.7) | inconclusive |
| R1 |  | il 6 | 3 s | `gen` − `plain` | +14.4 (+5.6 to +25.6) | `gen` ahead |
| R2 |  | st 6 | 3 s | `gen` − `plain` | +20.0 (+6.7 to +34.4) | `gen` ahead |
| R3 |  | bv 5 | 3 s | `gen` − `plain` | +1.1 (-2.2 to +4.4) | inconclusive |
| R4 |  | il 6 | 1 s | `gen` − `plain` | +5.6 (+0.0 to +13.3) | inconclusive |
| R5 |  | st 6 | 1 s | `gen` − `plain` | +24.4 (+12.2 to +37.8) | `gen` ahead |
| R6 |  | bv 5 | 1 s | `gen` − `plain` | -5.6 (-13.3 to +1.1) | inconclusive |
| B1 |  | il 6 | 3 s | `static` − `plain` | +6.7 (+0.0 to +16.7) | inconclusive |
| B2 |  | st 6 | 3 s | `static` − `plain` | +5.6 (-5.6 to +17.8) | inconclusive |
| B3 |  | bv 5 | 3 s | `static` − `plain` | -1.1 (-6.7 to +3.3) | inconclusive |
| B4 |  | il 6 | 3 s | `t0` − `plain` | +0.0 (+0.0 to +0.0) | inconclusive |
| B5 |  | st 6 | 3 s | `t0` − `plain` | -1.1 (-15.6 to +13.3) | inconclusive |
| B6 |  | bv 5 | 3 s | `t0` − `plain` | -4.4 (-13.3 to +2.2) | inconclusive |
| C1 |  | il 6 | 3 s | `gen_static` − `gen` | -4.4 (-13.3 to +4.4) | inconclusive |
| C2 |  | st 6 | 3 s | `gen_static` − `gen` | -1.1 (-15.6 to +13.3) | inconclusive |
| C3 |  | bv 5 | 3 s | `gen_static` − `gen` | +1.1 (-2.2 to +5.6) | inconclusive |
| A1 |  | il 6 | 3 s | `alt` − `gen` | -11.1 (-21.1 to -3.3) | `gen` ahead |
| A2 |  | st 6 | 3 s | `alt` − `gen` | -10.0 (-22.2 to +1.1) | inconclusive |
| A3 |  | bv 5 | 3 s | `alt` − `gen` | -5.6 (-15.6 to +2.2) | inconclusive |
| A4 |  | il 6 | 3 s | `portfolio` − `gen` | -7.8 (-14.4 to -2.2) | `gen` ahead |
| A5 |  | st 6 | 3 s | `portfolio` − `gen` | -11.1 (-18.9 to -4.4) | `gen` ahead |
| A6 |  | bv 5 | 3 s | `portfolio` − `gen` | -1.1 (-6.7 to +3.3) | inconclusive |
| A7 |  | il 6 | 3 s | `portfolio` − `plain` | +6.7 (+0.0 to +15.6) | inconclusive |
| A8 |  | st 6 | 3 s | `portfolio` − `plain` | +8.9 (-3.3 to +21.1) | inconclusive |
| A9 |  | bv 5 | 3 s | `portfolio` − `plain` | -0.0 (-5.6 to +4.4) | inconclusive |
| E1 |  | il 5 | 3 s | `plain` − `plain_nr` | +10.0 (+2.2 to +20.0) | `plain` ahead |
| E2 |  | st 5 | 3 s | `plain` − `plain_nr` | +2.2 (+0.0 to +6.7) | inconclusive |
| E3 |  | bv 4 | 3 s | `plain` − `plain_nr` | +1.1 (+0.0 to +3.3) | inconclusive |
| E4 |  | il 5 | 3 s | `gen` − `gen_nr` | +5.6 (+0.0 to +14.4) | inconclusive |
| E5 |  | st 5 | 3 s | `gen` − `gen_nr` | +0.0 (+0.0 to +0.0) | inconclusive |
| E6 |  | bv 4 | 3 s | `gen` − `gen_nr` | +3.3 (+0.0 to +8.9) | inconclusive |
| E7 |  | il 5 | 1 s | `gen` − `plain` | +5.6 (-5.6 to +17.8) | inconclusive |
| E8 |  | st 5 | 1 s | `gen` − `plain` | +5.6 (-1.1 to +13.3) | inconclusive |
| E9 |  | bv 4 | 1 s | `gen` − `plain` | -4.4 (-11.1 to +0.0) | inconclusive |
| U1 |  | il 6 | 3 s | `pool` − `uni_m` | -10.0 (-21.1 to -1.1) | `uni_m` ahead |
| U2 |  | st 6 | 3 s | `pool` − `uni_m` | -5.6 (-14.4 to +1.1) | inconclusive |
| U3 |  | bv 5 | 3 s | `pool` − `uni_m` | +0.0 (+0.0 to +0.0) | inconclusive |
| U4 |  | il 6 | 3 s | `pool3` − `pool` | +4.4 (-1.1 to +12.2) | inconclusive |
| U5 |  | st 6 | 3 s | `pool3` − `pool` | +11.1 (-0.0 to +24.4) | inconclusive |
| U6 |  | bv 5 | 3 s | `pool3` − `pool` | -3.3 (-8.9 to +0.0) | inconclusive |
| U7 |  | il 6 | 3 s | `pool3_id` − `pool3` | -4.4 (-12.2 to +0.0) | inconclusive |
| U8 |  | st 6 | 3 s | `pool3_id` − `pool3` | +1.1 (-6.7 to +10.0) | inconclusive |
| U9 |  | bv 5 | 3 s | `pool3_id` − `pool3` | +1.1 (+0.0 to +3.3) | inconclusive |
| U10 |  | il 6 | 3 s | `loo3` − `plain` | +18.9 (+6.7 to +33.3) | `loo3` ahead |
| U11 |  | st 6 | 3 s | `loo3` − `plain` | +1.1 (-12.2 to +14.4) | inconclusive |
| U12 |  | bv 5 | 3 s | `loo3` − `plain` | -1.1 (-6.7 to +3.3) | inconclusive |

P1-P6 answer question 1; R the replication of study 28; B the baselines against plain; C question 2; A question 3;
E the restart and the easier cells; U question 4. Question 6 (speed-up) and every arm, budget and cell are reported
without a pass mark, with right among fits, candidates run per CPU second, restarts, and the overlap check.

## Development (seed 100)

- **Lambda screen** (stage A: order 1, first 30 tasks of each cell; `results/dev29_a.txt`). Rule fixed before
  looking: the lambda with the most right at 1 s plus 3 s summed over the three hard cells, ties to the smaller.
  `static`: 0.5 (100.1) against 1 (66.6) and 2 (86.7); `t0`: 0.5 (83.3) against 1 (80.0) and 2 (83.2);
  `gen_static`: 0.5 (133.4) against 1 (120.1). All three use 0.5.
- **Stage B**: orders 2 and 3 with the chosen lambdas, and the pooled scorers on the hard cells (orders 1-3), first
  30 tasks of each cell; alternation rerun in threads (orders 1-3). The registered tests on these runs are the
  forecasts below (`results/analysis29_dev.json`).
- **Store modes** (`results/dupl29_*.json`), above.
- **Held-out AUC** of the new models (seeds 32-34): `t0` 0.71-0.72 (`il`), 0.74-0.75 (`st`), 0.64-0.67 (`bv`) on
  (task, function) rows; the pooled scorers in `results/pooled29_*.json`.
- Development timed runs mostly ran alone; during part of stage A a task generator ran beside them.

## Points from the reviews of 1-2 December, checked against the code

| point | finding | done |
|---|---|---|
| alternation by whole buckets is dead | right (see Engine) | rewritten in threads with slices of work; checked that turns happen and runs repeat |
| first derivation kept | right, and larger than thought: which lines, not how many | restart with copies; measured |
| `+4` line filter is loose | right (a no-op at 5 lines or fewer) | replaced by exact filters |
| self-pairs f(a, a) dropped | wrong: the route over a value's own lines tries them | none |
| `MAXL` 7 or more breaks the filter | cannot happen: programs are capped at 6 lines | none |
| `xe.c` dropped `oeg.c`'s shared-line cost | it was a switch tried in study 27's development and left off; `xe.c` matches `oeg.c` with it off | none |
| study 28 runs over their time limit | right: string and integer-list order-1 shards ran before the clock fix, up to 21 s on a 3 s limit; no run found a program after 3 s, so no result changes | all study 29 timed runs on the fixed engine, solo |
| `uni_pool` confound (fewer own rows) | right | `uni_m`, `pool3`, `pool3_id`, `loo3` |
| `t0` set the task up twice | right (its time is charged, so it was slower than needed) | once; features identical on 129 tasks |
| a check needs files not in the repository | right | it skips when they are missing |
| older modules (`src/nnps/`, `ctxmix.c`, `relkern.c`, `oe.c`), packaging | not touched by this study | left for an engineering pass |

## How the request was followed

The request (the pasted reviews) was to run study 29 first, with these fixes and baselines, then stage study 30
under its constraints. Study 30 needs benchmark files from outside; nothing has been downloaded, because the user's
own approval of a download has not been given (a template with an empty approval line is not one). The reviews'
later suggestions (information-based value features, partner lookup for bit-vectors, a code prior for choosing
among fits) are not part of this study; the two that need nothing from outside are next, after this test.

Code at registration: SHA-256 in `prereg_study29.json`.
