# Study 27, registered before any test task exists (30 November 2026)

## Questions

Study 26 found that a value scorer inside the fast C search (`oeg.c`) beats the same search without
it, per CPU second, on 6-line tasks. Its scorer used 50 relations written by hand for this language,
and adding the per-line guide on top cost 6.7 points (G9). This study asks:

1. **Generated relations.** Does a scorer whose relations the system makes from the language itself,
   with none written for this language, still beat the plain search per CPU second? Does it match
   the hand-written scorer?
2. **The function input.** How much does the scorer owe to knowing which function made the value?
3. **The guide.** Does scaling the guide's costs down remove the loss of study 26?

## What "generated" means here

The pool has 292 relations, made in C (`oeg.c`, `gen_feats`) from the language:

- **Slots.** The task's target, and the target passed through each of the language's 30 one-argument
  functions that take a list (21 give a list, 9 a number). A slot is left out (-1) on a task where
  the function crashes on an example or the types do not fit.
- **Comparisons.** Each new value is compared with each slot by the comparisons that fit the two
  types: for a list slot, equal, same length, same multiset, set within, set contains, prefix of,
  has prefix, suffix of, share of equal aligned positions (list values), occurs in, is the length
  of (number values); for a number slot, contains, length is (list values), equal, smaller, larger
  (number values). Each relation is the share of the 5 examples where it holds.

The 16 comparisons are generic list and number comparisons, written once; the functions are the
language's own. No relation names a DeepCoder idea (no reducers, offsets, factors, progress over
inputs, as study 26's hand-written set has). The C version agrees with an independent Python
version on every line value of 60 random programs (`test_oeg.py`, check 6).

**Choosing 50.** On the training traces of a seed, boosted trees (200 rounds) are fitted on all 292;
the 50 with the most total gain are kept. The scorer is then 64 trees of depth 4 (as in study 26) on
those 50 and the number of the function that made the value (`val_gen`), or on the 50 alone
(`val_genx`).

## Arms (all in one binary, `oeg.c`, the engine of study 26)

| arm | function costs | value scorer |
|---|---|---|
| `plain` | all 1 | none |
| `val_hand` | all 1 | study 26's: 50 hand-written relations and the function |
| `val_gen` | all 1 | 50 generated relations and the function |
| `val_genx` | all 1 | 50 generated relations |
| `guide+val_hand@g025` | `1 + min(6, floor(0.25 · -log p(f)))` | as `val_hand` |

The penalty is study 26's (`min(8, round(-2 - z))` when positive). The guide is study 26's per-line
guide; its CPU time for one task on its own is added to the clock of the arm that uses it. Each
scorer is trained on traces of `plain` on the same 3,000 generated 5-example tasks of 2-5 lines per
seed (study 26's recipe); the relations are chosen on those traces only.

## Seeds and tasks

Training seeds 27, 28, 29 (order k of the functions pairs with seed 26 + k). Test tasks: seed 30,
never used, made by study 26's generator and certified by the exact search of `oe.c` to need their
lines: 150 tasks in each of `bench 6`, `bench 5` and `habits 6`. The learned parts never see a
6-line task.

## Measure, budgets, statistics

As study 26. **Right:** a program that fits the 5 examples within the budget and gives the reference
program's output on 20 fresh inputs, mean over the three runs; **fits:** any program that fits. CPU
seconds end to end (0.05 to 3), CPU seconds of the search, executed lines. A run stops at the first
fit or after 3 CPU seconds. Paired bootstrap over tasks, 10,000 resamples, 95% interval; "A ahead" if
the interval of A − B is above 0, "B ahead" if below, else inconclusive.

## Registered tests

Forecasts from development (seed 100, both development sets, 120 tasks per cell, one run each).

| test | cell | budget | difference | forecast |
|---|---|---|---|---|
| H1 | bench 6 | 1 s | `val_gen` − `plain`, right | `val_gen` ahead (+13.3) |
| H2 | bench 6 | 1 s | `val_gen` − `plain`, fits | ahead (+32.5) |
| H3 | bench 6 | 3 s | `val_gen` − `plain`, right | ahead (+9.2) |
| H4 | habits 6 | 1 s | `val_gen` − `plain`, right | ahead (+5.8) |
| H5 | bench 6 | 1 s | `val_gen` − `val_hand`, right | inconclusive (0.0) |
| H6 | habits 6 | 1 s | `val_gen` − `val_hand`, right | `val_hand` ahead (−5.8) |
| H7 | bench 6 | 1 s | `val_gen` − `val_genx`, right | `val_gen` ahead (+6.7) |
| H8 | habits 6 | 3 s | `val_gen` − `val_genx`, right | `val_gen` ahead (+10.0) |
| H9 | bench 6 | 1 s | `guide+val_hand@g025` − `val_hand`, right | inconclusive (0.0) |
| H10 | habits 6 | 1 s | `guide+val_hand@g025` − `val_hand`, right | inconclusive (−2.5) |
| H11 | bench 6 | 3 s | `guide+val_hand@g025` − `val_hand`, right | ahead (+6.7) |
| H12 | bench 5 | 1 s | `val_gen` − `plain`, right | `plain` ahead (−10.8) |
| H13 | bench 6 | 1 s | `val_hand` − `plain`, right | `val_hand` ahead (+13.3) |

H1 is the main question; H5 and H6 ask whether the generated relations match the hand-written ones;
H13 repeats study 26's G1 with new training seeds and tasks.

## Reported without a pass mark

Every budget and arm; right among fits; executed lines and scored values per CPU second; tasks whose
reference program reuses a result against tree-shaped ones; the relations chosen per seed and the
held-out AUC of each scorer.

## Development (seed 100)

`results/summary_study27_dev.json` (both sets), `results/summary27_dev_batches.json` (every batch).
A second development set was made for this study (seed 100, another offset, 80 tasks per cell)
because 40 tasks per cell could not separate the settings. On 6-line tasks within 1 s, right:
`plain` 0.0, `val_hand` 13.3, `val_gen` 13.3, `val_genx` 6.7, study 26's `guide+val` 9.2, with the
guide scaled by 0.5 13.3, by 0.25 13.3 (habits 6: 0.8, 12.5, 6.7, 4.2, 5.8, 9.2, 10.0). On 5-line
tasks within 1 s `plain` is ahead of every learned arm (65.0 against 54.2 to 57.5): the learned arms
fit about as often (90 to 93% against 97%) but fewer of their fits are right.

The four causes the review of 30 November proposed for study 26's G9, tested on the first set
(study 26's guide and scorer, 40 tasks per cell):

| change | bench 6, 1 s / 3 s | habits 6, 1 s / 3 s | bench 5, 1 s |
|---|---|---|---|
| none (study 26) | 15.0 / 20.0 | 2.5 / 27.5 | 62.5 |
| (i) guide costs scaled by 0.5 | 15.0 / 27.5 | 15.0 / 27.5 | 65.0 |
| (i) scaled by 0.25 | 20.0 / 25.0 | 15.0 / 30.0 | 65.0 |
| (i) scaled by 0.5, capped at 2 | 15.0 / 27.5 | 15.0 / 27.5 | 65.0 |
| (ii) all one-line values first (`ONELINE`) | 15.0 / 20.0 | 5.0 / 27.5 | 62.5 |
| (iii) base counts shared lines once (`DAGBASE`) | 15.0 / 20.0 | 2.5 / 27.5 | 62.5 |
| (ii) and (iii) | 15.0 / 20.0 | 5.0 / 27.5 | 62.5 |
| (iv) presence 1 − Π(1 − p) for max | 20.0 / 27.5 | 5.0 / 27.5 | 52.5 |

Only the scale of the guide's costs matters. A function the guide thinks unlikely cost up to 7 in
study 26, as much as several lines, so on 6-line tasks its programs came late; scaled by 0.25 a
function costs 1 unless the guide gives it less than 1.8%, and never more than 4. `ONELINE` and `DAGBASE` stay in `oeg.c` as switches, off.

The generated relations were made faster during development (value cells read once, slots and
values sorted once; the features are identical, checked on the traces). On the second set
`val_gen` executes 3.6 million lines per CPU second against 5.4 for `val_hand`, but scores about as
many values (412,000 against 433,000 per CPU second): it leads the search to lines that make more
new values, rather than costing more per value. Right among fits within 3 s: `plain` 56.7%,
learned arms 44 to 48% (second set).

Relations chosen on the development seed: 50 of 292, of which 40 compare with the target passed
through a function (16 "set within" or "set contains", 11 aligned share, ...). Held-out AUC: all 292
0.879, the 50 with the function 0.898, the 50 alone 0.870; study 26's hand-written scorer 0.906.

## How the review of 30 November was followed

1. **Bug fixes first.** Done in the commit before this one (12b5cd5).
2. **Generated relations in `oeg.c` on `int8_t` cells, 50 of them, with and without the function.**
   Adopted, as above.
3. **Ablations of guide+val on seed 100: (i)-(iv).** Done, table above; (i) is adopted.
4. **Second vocabulary.** Left to study 28.

Code at registration: SHA-256 in `prereg_study27.json`.
