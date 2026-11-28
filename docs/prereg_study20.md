# Study 20, registered before the test data: a state model inside the search

Written on 2026-11-28, after development on seed 100 and before any task of seeds 6, 7 and 8 was
generated. The machine-readable part is `docs/prereg_study20.json`; `src/run20.py` reads its arms,
settings and time limit from that file.

## Question

The guides of studies 11-16 say which function is likely at which line of a program. The search never
looks at what a line produced. Study 18 measured the cost: 86% of 3-line tasks solved, 47% of 4-line
tasks, 41% of 5-line tasks, and even a perfect guide of that kind leaves a third of the 5-line tasks
unsolved.

Does a second model help that reads the **state** a line produced next to the **target** and says how
likely that state is to lie on a path to the target? The search adds the model's cost to the state's
children, so the guide gives the direction and the state model a sense of distance. A candidate stays
one executed line.

## What is tested

- **State model** (`src/distsearch.py`): 42 relations between a variable and the target, averaged over
  the five examples (same multiset, prefix, suffix, constant difference, how many target elements one
  arithmetic step reaches, ...). A state's 89 features: the best value of each relation over its
  variables, the relations of its newest variable, five facts about the target. No depth, no number of
  variables, no program text. Boosted trees, on-path against off-path.
- **Training data: the search's own traces.** 3,000 fresh tasks per seed (750 each of 2, 3, 4 and 5
  lines), searched with the non-neural guide for 10,000 candidates. On-path: states that hold only
  variables of the reference program or of the program found. Off-path: 100 other visited states per
  task. One round. The model never sees the network.
- **In the search:** a state with score z (log-odds) adds `4 x (8 - z)` to the cost of its children, z
  limited to [-8, 8]. The cost is not passed on to grandchildren.
- **Short-programs variant:** the same model trained only on tasks of at most 3 lines and states of at
  most 2 lines, then used on 4- and 5-line tasks.

## Two engine fixes, taken from an outside code review

A review the user forwarded during development pointed at two faults of the search engine of studies
11-16. Both are right, both are fixed for every arm, and one arm keeps the old engine as a reference.

1. The engine told apart the same lines in a different order. A state is now the set of its variables.
2. On the last line a program may have, only functions that return the output's type are tried.

On development seed 100 the two fixes together move the baseline from 54.7% to 55.6%.

The same review pointed out that the studies' test sets hold few long programs (664 / 190 / 46 tasks of
3 / 4 / 5 lines on seeds 3-5) and that solutions are only checked on the five given examples. Hence
the balanced test set and test D5 below.

## Data

Per seed, `base = 200000 + 1000 x seed`:

| set | tasks | generator seeds |
|---|---|---|
| guide training and validation (as in study 16) | 30,000 and 2,000 | base + 1, base + 2 |
| traces for the state model | 750 each of 2, 3, 4, 5 lines | base + 42 ... 45 |
| **test** | **150 each of 3, 4, 5 lines** | base + 33, 34, 35 |

Development seed: 100. **Test seeds: 6, 7, 8** (1,350 test tasks, 900 of them with 4 or 5 lines).
Nothing of these seeds exists yet.

## Arms

All arms: budget 10,000 candidates, smoothing 0.02, every solution re-executed.

| arm | guide | engine | state model |
|---|---|---|---|
| A0 | per-line trees & network (best guide of study 16) | as in studies 11-16 | none |
| **A** | per-line trees & network | fixed | none |
| **B** | per-line trees & network | fixed | yes |
| C | per-line trees & network | fixed | short-programs variant |
| D | per-line trees (no network) | fixed | none |
| E | per-line trees (no network) | fixed | yes |

## Registered tests

Unit: test task. 95% interval from a paired bootstrap over tasks, resampled within seed, 10,000
resamples. A test **passes** when the whole interval is above 0, **fails** when the whole interval is
below 0, and is **inconclusive** otherwise. Tasks: the 900 tasks of 4 and 5 lines, seeds 6-8.

| test | difference | measure |
|---|---|---|
| **D1** | B - A | solved within 10,000 candidates |
| **D2** | B - A | solved within 0.112 s of CPU time per task |
| **D3** | C - A | solved within 10,000 candidates |
| **D4** | E - A | solved within 10,000 candidates (no network anywhere, against the best guide with one) |
| **D5** | B - A | solved within 10,000 candidates by a program that also gives the reference program's output on 20 fresh inputs |

**The time limit of D2.** 0.112 s is the median CPU time arm A needs for 10,000 candidates on the
development tasks it does not solve, measured in the test harness with both cores busy. Every arm
runs until it has used both 10,000 candidates and 0.112 s, so each arm has both numbers for each task.
All arms of a task run one after the other in the same process. Times are CPU seconds of this
implementation: search loop and relations in Python, tree evaluation in C.

Reported without a pass mark: all six arms by program length and over all 1,350 tasks, A - A0 (the
engine fixes), E - D, solved against candidates from 100 to 10,000, time per candidate, how many
candidates arm B needs to match arm A at 10,000, and the share of solutions that hold on fresh inputs.

## Settings chosen on development seed 100

450 development tasks, 150 each of 3, 4, 5 lines. Solved within 10,000 candidates, 4- and 5-line
tasks, guide: per-line trees & network.

| setting | 4-5 lines | all |
|---|---|---|
| no state model, old engine | 34.7% | 54.7% |
| weight 0.25 / 0.5 / 1 / 2 / **4** / 8 (old engine) | 37.0 / 40.0 / 48.0 / 58.3 / **63.7** / 60.3 | 56.7 / 59.1 / 64.9 / 71.6 / **74.2** / 71.1 |
| cost = code length of "on-path", weight 1 / 2 / 4 / 6 / 8 / 16 | 43.7 / 53.7 / 62.7 / 62.3 / 62.3 / 56.0 | 62.0 / 68.4 / 74.0 / 73.1 / 72.7 / 67.1 |
| weight 4, cost passed on to all descendants | 36.3 | 57.3 |
| weight 4, fixed engine | 65.3 | 76.0 |
| weight 4, fixed engine, second round of traces under the model | 62.7 | 74.4 |
| weight 4, fixed engine, model trained on traces of the other guide | 65.0 | 75.8 |

Chosen: weight 4, linear cost, one round, traces under the non-neural guide, one model for both guides.

The registered pipeline run once on the development seed:

| arm | 3 lines | 4 lines | 5 lines | 4-5 lines | all | within 1,000 | solved and right on fresh inputs, 4-5 lines | µs per candidate |
|---|---|---|---|---|---|---|---|---|
| A0 | 94.7 | 42.0 | 27.3 | 34.7 | 54.7 | 37.3 | 31.3 | 11.8 |
| A | 95.3 | 43.3 | 28.0 | 35.7 | 55.6 | 38.4 | 32.0 | 11.5 |
| B | 96.7 | 76.7 | 56.0 | 66.3 | 76.4 | 60.4 | 59.3 | 26.3 |
| C | 97.3 | 74.0 | 54.7 | 64.3 | 75.3 | 57.6 | 58.0 | 23.5 |
| D | 93.3 | 44.0 | 26.7 | 35.3 | 54.7 | 38.0 | 31.7 | 11.6 |
| E | 96.0 | 76.7 | 53.3 | 65.0 | 75.3 | 60.7 | 59.0 | 26.5 |

These numbers selected the settings and are not evidence. Expected on the test seeds: smaller.

## Stated in advance

- **The relations are hand-written for this language.** Earlier studies generated their features from
  the language itself; this one does not. A pass says a state model of this kind works here, not that
  the system builds one by itself for a new language.
- **One language, programs of at most 5 lines, 38 functions.**
- **Known methods.** Value functions over partial programs (Ellis et al. 2019), policies over
  intermediate states (PCCoder, Zohar and Wolf 2018), learned search heuristics in planning. New here,
  as far as I know: nothing fundamental. The test is whether the idea closes this system's measured
  gap, with trees instead of a network.
- **The engine is faster than in studies 11-16** for every arm (about 11 µs per candidate against
  about 120): line lists built once per type sequence, variable sets carried along, no cyclic garbage
  collection during a search. With default settings it executes the same candidates as study 16's
  search (checked on development tasks).
- **What would count against the idea:** D1 failing or inconclusive; D2 failing (the gain does not pay
  for its time); D3 failing (the model only works at lengths it was trained on); D5 failing (the extra
  solutions fit the five examples and nothing else).
