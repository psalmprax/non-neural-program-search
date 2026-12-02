# Study 30, registered before any benchmark task is opened (2 December 2026)

## Question

Studies 25-29 tested the learned value scorer only on random programs from vocabularies written for this project.
Here it meets tasks that people wrote: the 38 string tasks BUSTLE's authors wrote (Odena et al., 2021) and the 89
SyGuS string tasks BUSTLE used, as packaged with CrossBeam (Shi et al., 2022). **Does the scorer, trained only on
synthetic tasks, solve more of them per CPU second than the same bottom-up search without it, and are the programs it
finds right on the tasks' held-out examples?**

## The files, and what has been looked at

From `github.com/google-research/crossbeam` (Apache-2.0), shallow clone of commit `c43cb52`, downloaded on 2 December
with the user's permission:

| file | size | SHA-256 |
|---|---|---|
| `crossbeam/data/new/new_benchmarks.json` (BUSTLE's 38) | 54,878 B | `908f224cf8a2f904e057e1baf805c20b61c4eb40f4f7bad9b8d98b6d8920623e` |
| `crossbeam/data/sygus/sygus_benchmarks.json` (SyGuS's 89) | 108,025 B | `e16b74d241acfb7d29a68f543148f360a8c0af177b44ff8dc9f8d6ebcf6ba4ca` |

Before this registration only their structure was printed (types and key names, no values: each task has `name`,
`trainExamples`, `testExamples` of `{inputs, output}`, `expectedProgram`, `tags`). The repository's code that defines
the language (`crossbeam/dsl/bustle_operations.py`, `domains.py`, `checker.py`, `task.py`), the constant extractor and
input generator (`crossbeam/datasets/bustle_data.py`) and the baseline search (`crossbeam/algorithm/baseline_enumeration.py`)
was read, and written again here (`src/bustle.py`, `src/sx.c`); none of the downloaded code was run. The pickled
copies of the tasks are not used (opening a pickle can run code).

## The search (`sx.c`) and the language (`bustle.py`)

- **BUSTLE's 22 operations**, as in CrossBeam: Add, Concatenate, Find (2 and 3 arguments), Left, Len, Mid, Minus,
  Replace, Right, Trim, Lower, Upper, Proper, Rept, Substitute (3 and 4 arguments), To_Text, If, Exact, Gt, Gte; three
  types (string, integer, boolean), up to four arguments. An operation that raises on any training example makes the
  value invalid; values must pass BUSTLE's small-value filter (integers within ±99, strings shorter than 100).
- **Constants**: BUSTLE's extractor: '', 0, 1, 2, 3, 99; the longest common substring of each pair of outputs, or of
  inputs in one column, when it has at least two characters; each of 24 common characters that occurs in an input or
  output. Taken from the training examples only.
- **Order**: CrossBeam's baseline enumeration: constants and inputs weigh 1, an operation 1 plus its arguments;
  weights in increasing order, argument weights in the order of its `generate_partitions`, argument values in
  `itertools.product` order; a value is kept once per behaviour on the training examples.
- **Limits**: characters beyond U+FFFF are not supported (such a task is skipped and counted); a case change where a
  character maps to more than one character (ß → SS), and lowering a capital sigma (Python lowers it by its
  context), are not available to the search (tasks that need them can still be solved otherwise); outputs that are
  not strings make a task skipped and counted (BUSTLE's output type is string). At most 20 million stored values per
  search (about 3 GB); a search that reaches it stops, and this is counted.
- **Checks** (`src/test_sx.py`): every operation gives the same value or error in C and in Python on 65,435 random
  calls (characters beyond ASCII included); for 60 random programs the search finds a program that Python confirms,
  never heavier than the program; a run repeats exactly. Every program found in the test is checked in Python on the
  training examples and run on the test examples.

## Arms

- **`plain`**: the search above, no scorer. Its order is fixed, so it runs once.
- **`scored`**: a new value is placed at its weight plus a penalty min(8, round(−3 − z)) when positive, where z is
  the score of 64 boosted trees (depth 4) on 53 features of the value against the target on the training examples,
  each a share of the examples (so it does not depend on how many there are): for a string value, against the target
  and the target through Lower, Upper and Trim: equal, prefix of, suffix of, inside, contains, same length, shorter,
  empty, share of its characters found in the slot, common prefix over the slot's length; for an integer value:
  equal to the target's length, a position in it, its text inside it, not negative; for a boolean: share true,
  mixed; type; the operation that made it; its weight; its length over the target's; constant across examples.
  Three runs, with scorers trained on training seeds 32, 33, 34.
- **Training**: 6,000 synthetic tasks per seed, made as BUSTLE makes its training data: inputs from BUSTLE's input
  generator (1-3 inputs, 4 examples), the plain search run on them for 300,000 candidates, and one string value of
  weight 3-9 that differs between examples and is no input chosen as the target; the values of its subexpressions are
  the positives; traces of the plain search on each task. No benchmark task, and nothing from the benchmark files, is
  used in training or development.
- **Development** (seed 100): 60 synthetic tasks, random programs of weight 8-14 on generated inputs that the plain
  search does not solve within 0.5 s. zref was chosen among −1, −2, −3 by the most right at 1 s plus 10 s: −3 (69),
  −1 (68), −2 (66). On development the scorer was ahead: right at 1 s 46.7% against 25.0% (+21.7, +8.3 to +35.0), at
  10 s 68.3% against 56.7% (+11.7, 0.0 to +23.3); solved at 10 s 90.0% against 70.0%. Held-out AUC of the seed-100
  scorer on its own synthetic traces: 0.997 (the synthetic targets are easy to tell apart; this says little about
  search).

## Measures and statistics

Budgets 0.1, 0.31, 1, 3, 10, 30 CPU seconds; a search stops at a fit or at 30 s. **Solved**: a program that fits every
training example within the budget, confirmed in Python (BUSTLE's and CrossBeam's measure). **Right**: solved, and the
program gives the expected output on every test example; it is run there without the small-value filter, which is a
device of the search, and only tasks that have test examples count. A program the C search returns that does not fit
in Python counts as not solved, and is reported. A task with an input or output that is not a string, or no training
examples, is skipped and reported, as above. A test on fewer than 10 tasks is not run. Per task the scorer's value is the mean over its three runs and the plain
search's its one run. Paired bootstrap over tasks, 10,000 resamples, 95% interval and two-sided p. **Primary tests
P1-P4 by Holm's correction over the four**; an exact McNemar test (scorer run 1 against plain) is reported beside
each. Every timed run is alone on the machine.

| test | primary | set | measure | budget | forecast (development) |
|---|---|---|---|---|---|
| P1 | yes | BUSTLE 38 | solved | 30 s | `scored` ahead (development: +20.0, +8.3 to +31.7) |
| P2 | yes | SyGuS 89 | solved | 30 s | `scored` ahead (same) |
| P3 | yes | BUSTLE 38 | right | 30 s | inconclusive (development: +11.7, 0.0 to +23.3) |
| P4 | yes | SyGuS 89 | right | 30 s | inconclusive (same) |
| S1 | | BUSTLE 38 | solved | 1 s | `scored` ahead (development: +36.7) |
| S2 | | SyGuS 89 | solved | 1 s | `scored` ahead (same) |
| S3 | | BUSTLE 38 | right | 3 s | inconclusive (development: +10.0, −1.7 to +21.7) |
| S4 | | SyGuS 89 | right | 3 s | inconclusive (same) |

The development runs stopped at 10 s, so the 30 s forecasts use the 10 s development numbers. The development tasks
are random programs, not tasks people wrote, so these forecasts carry less than earlier ones. (On development, test
examples were checked with the small-value filter on; that can only have lowered right there.)

**Reported without a pass mark**: every budget; right among solved; tasks skipped and why; values stored per second;
searches that hit the value cap. After the test, as context only and with citations: the numbers BUSTLE and
CrossBeam published for these sets, and CrossBeam's own baseline results in its repository (`iclr2022/bustle_results/`),
which use other machines and time limits.

## Not in this study

- The SyGuS `.sl` files' grammar constants (an ablation the review proposed): matching each packaged task to its
  `.sl` source is not done here.
- BUSTLE's and CrossBeam's own learned models are not run (they are neural); their published numbers are context.

## How the request was followed

The request (pasted reviews, then the user's own approval of the download on 2 December) was to test the method on
BUSTLE's and SyGuS's tasks with BUSTLE's exact language, its constant extraction and a synthetic trainer, frozen
before any task file is opened, with budgets up to 30 s, fit against held-out generalization, and McNemar tests.
Several inputs, If and up to four arguments are supported; the If is plain enumeration (no unification of partial
fits, which the review also proposed).

Code at registration: SHA-256 in `prereg_study30.json`.
