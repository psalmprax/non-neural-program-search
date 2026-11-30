# Study 25, registered before any test task exists (30 November 2026)

## Question

Studies 11 to 24 compared learned searches with each other. None compared them with a plain
enumerator that keeps each distinct value once (observational equivalence), the standard search
with no learning for this kind of task. Does the learned system of study 24 beat such an enumerator
on tasks that need four or five lines: per executed line, and per CPU second?

## Arms

| arm | what | code |
|---|---|---|
| `bu` | bottom-up search, no learning: level s holds the new values that s lines compute, each value kept once; a line on two computed values costs their shared lines once when one contains the other, and their sum otherwise | `oe.c` mode A |
| `exact` | exhaustive search, no learning: every program of 1, 2, ... lines in turn; program states with the same values and the same unread values kept once; no copies, no dead lines | `oe.c` mode B |
| `none` | study 24's matched system, guide alone | `engine3.py` |
| `pairs` | study 24's matched system, guide and state model with pair relations | `engine3.py` |

The C arms run with three fixed orders of the 38 functions (`run25.order(1..3)`), the learned arms with
study 24's training seeds 18, 19 and 20 (guide retrained exactly as in study 24, models unchanged).
`exact` finds a shortest program by construction: a state is fixed by its values and its unread
values, a program with a copied or dead line has a shorter one that fits, and lengths are tried in
increasing order. It is used to certify the tasks and as a second plain arm; `bu` is the baseline
of the registered tests.

## Tasks

Seed 22 (never used). This project's generator in the benchmark's format (3 examples, lists of 0 to 5
elements, numbers 0 to 5, values within ±50), under the benchmark's interpreter. A task is kept only
if the exact search, with no time limit, finds no program of fewer lines than its reference program:

| cell | kind | lines | tasks |
|---|---|---|---|
| bench 4, bench 5 | the generator of study 24 | 4, 5 | 200 each |
| habits 4, habits 5 | inputs may go unread; an output may equal an input in one or two of the three examples (as in the benchmark) | 4, 5 | 200 each |

## Measure and budgets

**Right:** a program that fits the 3 examples within the budget and gives the reference program's
output on 20 fresh inputs. Per task, the mean over the 3 seeds (or orders). Budgets:

- **executed lines** (10,000; 100,000; 1,000,000 for the C arms only): one candidate of `engine3` and
  one execution of `oe.c` are the same unit, a line run on the examples until it fails. This budget
  leaves the learned arms' guide and state model free of charge.
- **CPU seconds end to end** (0.077, 0.31, 1.0): for the learned arms the guide's time for one task on its
  own is added (measured per seed on 100 tasks; 7.8 ms on development). Search time alone is reported
  too.

Learned runs stop once they have tried 100,000 candidates and used 1 CPU second; C runs stop after
1 CPU second.

## Registered tests

Paired bootstrap over tasks, 10,000 resamples, 95% interval. "A ahead" if the interval of A − B is
above 0, "B ahead" if below, inconclusive otherwise.

| test | cell | budget | difference | forecast from development |
|---|---|---|---|---|
| C1 | bench 5 | 0.31 s | bu − pairs | bu ahead (+35.0) |
| C2 | bench 4 | 0.31 s | bu − pairs | bu ahead (+23.9) |
| C3 | bench 5 | 10,000 lines | pairs − bu | pairs ahead (+10.0) |
| C4 | bench 4 | 10,000 lines | pairs − bu | pairs ahead (+46.7) |
| C5 | bench 5 | 100,000 lines | pairs − bu | pairs ahead (+35.0) |
| C6 | habits 5 | 0.31 s | bu − pairs | bu ahead (+27.8) |
| C7 | habits 5 | 100,000 lines | pairs − bu | pairs ahead (+35.0) |
| C8 | bench 5 | pairs at 100,000 lines, bu at 0.31 s | pairs − bu | inconclusive (−10.0, −25.0 to +5.0) |

C8 asks whether a learned search 100 times faster than this one (100,000 candidates in 0.31 s, about
3 µs a candidate) would be enough to match the plain search as built.

## Reported without a pass mark

The `exact` arm; every budget; the ambiguity count (`oe.c` mode C: for all 4-line tasks and the first
50 of each 5-line cell, with a cap of 30 s, the number of different programs of the shortest length
that fit the three examples, counted by their values on the 20 fresh inputs, and whether the
reference program's values are among them); how often `bu` counts more lines than `exact`; both C arms
on the benchmark's 6,000 tasks (study 24 searched them all, so this is description, not a test).

## Development (seed 100, 60 tasks per cell)

`results/summary_study25_dev.json`. On 5-line tasks: `bu` 45.0% right within 0.31 s, `pairs` 10.0%;
within 100,000 executed lines `pairs` 35.0%, `bu` 0%. On 4-line tasks: `bu` 65.6% and `pairs` 41.7% within
0.31 s. The bottom-up search counts more lines than the exact one on 5-7% of runs. The ambiguity
count (20 tasks per cell) always contained the reference program; on 5-line tasks a uniform choice
among the shortest fitting programs would be right about half the time. On 253 earlier development
tasks the exact search found 5 that two searches of 100,000 candidates had wrongly passed as 5-line.

## How the review of 30 November was followed

1. **Three modes.** Adopted. Mode B is an exhaustive search with states kept once instead of the
   suggested five-case decomposition: simpler, exact by construction, and checked (never longer than
   the reference, same length for any order of the functions, nothing shorter found by a long
   `engine3` search; `test_oe.py`). Mode C counts on the 23 inputs at once, so values that agree on
   the 3 examples but not on fresh inputs stay apart.
2. **Language.** Both sides of the bracket are measured: per executed line (all learning free) and
   per CPU second as built (C against Python with C kernels), guide time included. A Python version
   of the enumerator is not built: per executed line it is the same search.
3. **Budgets.** Three CPU budgets and three line budgets, by length. Adopted.
4. **Tasks.** Fresh, certified, two kinds, three orders, the benchmark descriptive only. Adopted.
5. **Unread inputs.** Done before this registration: against one-input tasks of the same length they
   are 2.4 points harder with the state model (`explore25_stored.py`).

Code at registration: SHA-256 in `prereg_study25.json`.
