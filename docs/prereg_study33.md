# Study 33 registration: the state model on another group's tasks, as the package ships it

Registered on 9 December 2026, before any search of this study on the benchmark's tasks and before any guide or
model of the test seeds 60, 61 and 62 was made. The machine-readable form is
[`prereg_study33.json`](prereg_study33.json); where the two differ, the JSON file holds. The code is
`src/run33.py`.

## Why this study

Study 32 ([results](results_study32.md)) found that the package's state-aware search, `Config(state_model="hand")`,
beats the package's default search at 1 s of CPU per task: 77.0% right against 57.2%. Its tasks came from this
project's own generator, the generator the package is trained on. Before the state model becomes the package's
default, this study asks whether the gain holds on tasks written by **another group's generator, in another
format**, with the package trained exactly as it ships, at the same CPU budget.

The answer decides the default: if Q1 below passes, the package's default for DeepCoder-style tasks with training
data becomes the hand state model, and `Config(state_model="off")` keeps the earlier search. If it fails or is
inconclusive, the default stays off.

This is a replication of study 32's Q1 on a second source of tasks. It tests no new method.

## The tasks, and how they were used before

The DeepCoder-domain test files of the ExeDec repository (`github.com/google-deepmind/exedec`, commit `ef046ce`,
`data/test_data/deepcoder`; data under CC-BY 4.0), as converted for study 24 ([registration](prereg_study24.md)):
six files of 1,000 tasks, 6,000 in all. The files and the converted tasks stay outside this repository.

| file | program lines |
|---|---|
| `NONE` | 1 to 5, 200 each |
| `LENGTH_GENERALIZATION` | 5 |
| `COMPOSE_DIFFERENT_CONCEPTS`, `SWITCH_CONCEPT_ORDER`, `COMPOSE_NEW_OP` | 2 to 4 |
| `ADD_OP_FUNCTIONALITY` | 1 to 4 |

The format differs from the package's training data: 3 examples per task (5 there), lists of 0 to 5 elements (5
to 10), numbers from 0 to 5, every value of a run within -50..50. 37% of the tasks have an input the reference
program does not use; the package's generator makes none.

**These tasks are not fresh.** Study 24 searched every one of them with study 23's system (study 23's guides and
state models, which include 40 pair relations the package does not have, at 10,000 candidates) and found the state
model ahead there: +12.0 points right (+10.7 to +13.4) without retraining, on `NONE` and `LENGTH_GENERALIZATION`.
No search with the package's settings, and none under a CPU-time budget, has been run on them. None of the
package's settings was chosen with these tasks: the per-line guide is study 16's, the engine settings and the
hand-written relations are study 20's, the weight is study 20's and 21's, all fixed before study 24.

**Tasks per seed.** The task at position i of study 24's task list (positions 0 to 5,999 are the benchmark's tasks
in file order) goes to test seed 60, 61 or 62 as i mod 3 is 0, 1 or 2: 2,000 tasks per seed, each searched once
by each arm.

**Families.** L1 to L5 are the tasks whose reference program has 1 to 5 lines, the six files pooled: 380, 1,314,
1,402, 1,704 and 1,200 tasks. The decision rule uses all five, so that a loss on short tasks counts as much as a
gain on long ones. Reported with intervals and no decision: U, some input is not used by the reference program;
W, some line takes two arguments that are both computed by earlier lines; N, the longest chain of dependent lines
has at least 4 lines (2,220, 2,673 and 2,024 tasks); each of the six files; all tasks.

## Training: as the package ships

For each test seed, `nnps.domains.DeepCoderDomain` trains the per-line guide (30,000 training and 2,000 validation
tasks of its own generator, base + 1 and base + 2, base = 200000 + 1000 · seed) and the hand state model
(`state_guide()`: 750 trace tasks of each length 2 to 5, 10,000 candidates per trace task, up to 100 off-path
states per task, study 20's 42 relations, cost weight 4), under the package's own interpreter. Nothing of the
benchmark or its format is used. Seeds 60 to 62 have not been used by any study of this language.

## Arms

| Arm | Configuration | Role |
|---|---|---|
| P | `Config(state_model="off")`, the package's default today | Per-line guide, the search of study 16 |
| H | `Config(state_model="hand")` | State model on study 20's hand-written relations (study 32's arm H) |

## Budget, interpreter and measurement

Every search gets `SearchBudget(max_evaluations=10**9, max_cpu_seconds=1.0)`, as in study 32. The CPU time is the
process time of the whole search as the engine measures it, the state model's scoring included. Training is a
one-time cost per seed; it is reported and not charged to the searches.

Searches, re-execution of solutions and fresh inputs run under the benchmark's interpreter (`run24.bench()`: every
value of a run within -50..50; Take and Drop take a negative number as a Python slice does), switched on after
training, as in study 24.

The two arms of a task run back to back in one process, in an order rotated by task index (P H, then H P). The
test stage runs one seed at a time with nothing else on the machine. Results are written every 10 tasks. After an
interruption the unsaved tasks are run again with both arms.

## Outcome

**right(T)**, the primary outcome: a program is found within T seconds of CPU, it re-executes on the task's 3
examples, and it gives the reference program's output on the task's fresh inputs of study 24
(`run24.fresh_inputs(task, 1000003 + position)`: up to 20 inputs, lists of 0 to 5 elements with a value range
drawn per list, numbers 0 to 5, only inputs on which the reference program runs).

**solved(T)**, secondary: a program is found within T (what the benchmark's paper counts). Both are reported at
T = 0.1, 0.3 and 1.0 s, read off the same runs.

## Test and decision rule

| Test | Comparison | Question |
|---|---|---|
| **Q1** | H against P | Does the package's state model beat its default search on another group's tasks, at equal CPU time? |

For each gate family: the difference in right(1.0), H minus P, task by task, averaged over the family's tasks, with
a 95% percentile interval from 10,000 bootstrap resamples of tasks (pairs kept; the three seeds pooled; one
generator, `numpy.random.default_rng(33)`, drawn from in the order L1 to L5, then U, W, N, the six files and all
tasks). The margin is 3 points. This is study 32's rule, with five gate families instead of three.

- **PASS**: on at least one gate family the interval lies above 0, and on every gate family its lower end lies
  above -3 points.
- **FAIL**: on some gate family the interval lies wholly below -3 points, or on every gate family its upper end is
  at or below 0.
- **INCONCLUSIVE**: anything else.

## Development, before registering

Development used seed 100 and study 24's 1,000 development tasks: this project's own tasks in the benchmark's
format, 200 of each length 1 to 5. No benchmark task was searched.

- Every stage of `run33.py` ran end to end on seed 100 at the registered sizes. Preparation: 286 s of CPU for the
  guide and 451 s for the hand state model (196,853 rows, 451 trees, held-out AUC 0.886). Test stage: 175 s of
  search CPU for P and 92 s for H; no search raised an error; every task had 20 fresh inputs. Time per candidate:
  9.5 µs for P, 17.7 µs for H.
- Shares right at 1 s, P against H (solved in brackets): L1 95.5 and 95.5 (100, 100); L2 82.5 and 81.5 (100,
  100); L3 64.0 and 60.5 (96.0, 98.5); L4 32.0 and 41.0 (76.0, 91.5); L5 21.5 and 23.0 (58.5, 80.5); all 59.1 and
  60.3 (86.1, 94.1).
- The rule on these tasks gives **INCONCLUSIVE**: L1 +0.0; L2 -1.0 (-3.5 to +1.5); L3 -3.5 (-8.0 to +1.0); L4
  +9.0 (+4.0 to +14.5); L5 +1.5 (-2.5 to +5.5).

With 3 examples, many programs fit that are not right. H finds a program that fits far more often than P, but on
these tasks a right one only a little more often, and on 3-line tasks less often. These numbers showed that the
pipeline runs and how long a seed takes; they are not evidence, and no setting was changed after seeing them
(`results/results33_dev_100.json`, `results/summary_study33_100.json`).

## Expectations, which are not criteria

The development tasks say the gain in programs that fit may not become a gain in right programs, and that the
rule may end INCONCLUSIVE on L3. The benchmark's tasks differ from them in a way that matters here: their
reference programs are shortest for their examples by construction, and in study 24 a program that fit was right
more often on them (study 23's system with pair relations, at 10,000 candidates: 60.4% right of 72.7% fitting on
`NONE`, against 58.1% of 91.8% on 1,000 own tasks of the same format). Study 24 found study 23's state model far
ahead in right programs on the benchmark (+12.0 points on `NONE` and `LENGTH_GENERALIZATION`), but at 10,000
candidates, where the search without a state model stopped early; at 1 s P runs about 100,000 candidates. Which of
these wins out is what the study measures.

## Reported in any case

Shares for both arms, every family, file, seed and budget, for both outcomes; CPU time and candidates at each
solution; the training cost and peak memory of each seed's preparation; solutions that fit the examples but fail on
fresh inputs; tasks with fewer than 20 fresh inputs; every search that raised an error. Any deviation from this
protocol will be stated with the results.
