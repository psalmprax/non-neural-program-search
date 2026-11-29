# Study 24, registered before any search on the benchmark: another group's tasks

Written on 2026-11-29. The benchmark's files are downloaded (with the owner's permission of that
day), parsed, and their reference programs re-executed. **No search has been run on any of its
tasks.** Development used this project's own tasks (seed 100). Nothing of seeds 18, 19, 20 and 21
exists. The machine-readable part is `docs/prereg_study24.json`; `src/run24.py` and
`src/analyze_study24.py` read seeds, time limit and tests from it.

## Question

Every result of studies 20 to 23 is on tasks from this project's own generator. **Does the system of
study 23 solve tasks written by another group's generator, and does its state model still help
there, without retraining and after retraining on the benchmark's format?**

## The benchmark

The DeepCoder-domain test problems of the ExeDec repository (`github.com/google-deepmind/exedec`,
commit `ef046ce`, folder `data/test_data/deepcoder`, data under CC-BY 4.0): six files of 1,000 tasks.

| file | program lines | what it holds out of the benchmark's own training set |
|---|---|---|
| `NONE` | 1 to 5, 200 each | nothing |
| `LENGTH_GENERALIZATION` | 5 | programs of 5 lines |
| `COMPOSE_DIFFERENT_CONCEPTS`, `SWITCH_CONCEPT_ORDER`, `COMPOSE_NEW_OP` | 2 to 4 | certain combinations of operations |
| `ADD_OP_FUNCTIONALITY` | 1 to 4 | Scanl1 with +, * and max |

For this system, trained elsewhere, these are six test sets and nothing more: none of them is held
out of *its* training set.

- **Same vocabulary.** The 15 operations with their lambdas are exactly this language's 38 functions.
- **Another format.** 3 examples per task (5 here); one or two inputs; lists of 0 to 5 elements (5
  to 10 here); numbers from 0 to 5; every value between -50 and 50, also inside a run (10,000 here).
- **No held-out examples** in the files: each task has its 3 examples and its reference program.
- **Published results** (ExeDec paper, table 2, beam size 10, share of tasks with a program that
  satisfies the examples): on `NONE` 46.5% to 64.7% for four neural systems trained on the
  benchmark's own generator; 3.5% to 23.1% on average over the other five files.

## What was done with the files before this registration

1. **The two interpreters.** 5,978 of the 6,000 reference programs give the file's outputs under this
   project's interpreter as it was. The other 22 call Take or Drop with a negative number, which the
   benchmark treats as a Python slice does and this project rejected. No value of any reference
   run lies outside -50..50. `run24.bench()` switches a process to these two rules; with it all
   6,000 agree. Division of negative numbers, odd and even, Scanl1 and the argument order of Take,
   Drop and Access agreed from the start. Access keeps this project's stricter rule (index from 0 to
   length - 1): its 5 uses do not show what a negative index does, and the stricter rule cannot
   produce a program the benchmark would reject.
2. **Lengths and inputs.** No program has more than 5 lines. 620 tasks give (number, list); they are
   turned into (list, number), which renames the two inputs and changes nothing else.
3. **Counts** of input types, list lengths, values and operations (below), and the guide's features
   and the state model's first state for every task, to see that the code accepts them.

## Conditions and arms

| condition | guide and state models | training seeds |
|---|---|---|
| `zero` | those of study 23, unchanged: trained on 5 examples, lists of 5 to 10 elements, values -20..20, the old interpreter. Their files date from 28 November, before the download; their hashes are in the json | 15, 16, 17 |
| `matched` | trained by the same pipeline on this project's own tasks in the benchmark's format, under the benchmark's interpreter. No task, program or example of the benchmark is used | 18, 19, 20 |

| arm | |
|---|---|
| `none` | the per-line guide alone, with the fixed engine of study 23 |
| `pairs` | state model with the 42 hand-written relations and the 40 hand-chosen pair relations |
| `gen` | state model with no hand-written relation: 240 generated relations and the system's own 40 pair relations |

Every search runs under the benchmark's interpreter, with 10,000 candidates, and stops at the first
program that fits the 3 examples. The system is that of study 23; nothing was added for this study.

**What the matched generator takes from the benchmark:** 3 examples; lists of 0 to 5 elements;
numbers from 0 to 5; the value bound of 50 and the two Take/Drop rules; and, because a uniform draw
from -50..50 leaves that bound in almost every program that multiplies, list values drawn from a
range chosen per list (2, 5, 10, 25 or 50 either side of zero).

**What it does not take** (this project's generator keeps its rules: every input used, no output
equal to an input, at least two different outputs). These differences are the other group's
generator, and they are what the study is about:

| | benchmark, `NONE` | own tasks, same format and lengths |
|---|---|---|
| tasks with an input the program does not use | 41% | 0% |
| tasks with an output equal to an input in some example | 33% | 0% |
| tasks whose output is a list | 92% | 65% |
| tasks with one list as only input | 48% | 92% |
| input lists of at most 3 elements | 86% | 58% |
| share of program lines that are MAP / ZIPWITH / SCANL1 / COUNT | 36 / 27 / 17 / 1 | 27 / 20 / 12 / 10 |
| reference program is a shortest program for its examples | by construction | not required |

## Measures

- **Right** (primary): solved within 10,000 candidates, and the program gives the reference
  program's output on 20 fresh inputs (lists of 0 to 5 elements with the range-per-list values,
  numbers 0 to 5, only inputs on which the reference program runs; the same 20 for every arm). A
  program that leaves the value range on a fresh input is wrong there.
- **Fits**: solved within 10,000 candidates on the 3 examples. This is what the benchmark's paper
  counts.
- **Right within the time limit**: 0.077 s of CPU time, the guide-only arm's median time for 10,000
  candidates on the development tasks.

## Registered tests

Tasks: the 2,000 tasks of `NONE` and `LENGTH_GENERALIZATION`. Per task and arm, the mean over the
three training seeds of the condition. 95% interval from a paired bootstrap over tasks, resampled
within file, 10,000 resamples.

| test | difference | measure | passes when the whole interval is |
|---|---|---|---|
| **B1** | `matched pairs` - `matched none` | right | above 0 |
| **B2** | `zero pairs` - `zero none` | right | above 0 |
| **B3** | `matched pairs` - `zero pairs` | right | above 0 |
| **B4** | `matched gen` - `matched pairs` | right | above -3 points |
| **B5** | `matched pairs` - `matched none` | right within the time limit | above 0 |

Reported without a pass mark: every arm and condition on each of the six files and by program
length; 1,000 own tasks of a fresh seed (21) in the same format under the same models, which shows
what the other generator costs; right against fits; the registered set by input type, by unused
input and by the kind of the last line; time per candidate; the published results next to this
system's share of fits on `NONE`.

## Development (seed 100; 1,000 own tasks in the benchmark's format, 200 of each length)

Share right / share that fits, in percent:

| lines | `zero none` | `zero pairs` | `zero gen` | `matched none` | `matched pairs` | `matched gen` |
|---|---|---|---|---|---|---|
| 1 | 97.5 / 100 | 90.5 / 100 | 96.0 / 100 | 96.5 / 100 | 96.5 / 100 | 96.5 / 100 |
| 2 | 82.0 / 100 | 79.0 / 100 | 82.5 / 100 | 83.5 / 100 | 82.5 / 100 | 81.5 / 100 |
| 3 | 56.0 / 88.5 | 58.5 / 98.5 | 61.5 / 99.0 | 59.0 / 92.5 | 63.5 / 100 | 64.0 / 100 |
| 4 | 27.0 / 64.0 | 36.5 / 90.5 | 40.5 / 92.5 | 28.5 / 67.5 | 43.0 / 93.5 | 42.5 / 91.5 |
| 5 | 16.0 / 46.0 | 22.0 / 75.5 | 23.0 / 73.5 | 18.5 / 48.5 | 23.0 / 79.5 | 23.5 / 77.0 |
| all | 55.7 / 79.7 | 57.3 / 92.9 | 60.7 / 93.0 | 57.2 / 81.7 | 61.7 / 94.6 | 61.6 / 93.7 |

On these 1,000 tasks B1 would be +4.5 (+2.7 to +6.4), B2 +1.6 (-0.4 to +3.6), B3 +4.4 (+2.5 to
+6.3), B4 -0.1 (-1.3 to +1.1), B5 +2.3 (+0.6 to +4.0). These numbers fixed the time limit and
showed that the pipeline runs; they are not evidence.

## Stated in advance

- **The state model finds a program that fits far more often than a right one.** With pair
  relations 94.6% of the development tasks get a program that fits and 61.7% a right one; two thirds
  of the programs that fit are right. Three short examples leave several programs standing, and
  the system returns the first one it meets. It has no rule for choosing among programs that fit,
  and none was added for this study. On own tasks a shorter program than the reference often fits;
  on the benchmark the reference is a shortest one, so the share will differ there.
- **On 1- and 2-line tasks the state model can hurt** (zero-shot: 90.5% right against 97.5% with the
  guide alone): it is given a say before every first line has been tried.
- **What I expect:** B1 passes, with a gain of a few points. B2 is uncertain. B3 passes or is
  inconclusive. B4 passes or is inconclusive. B5 is uncertain: the state model costs four times
  the time per candidate (37 µs against 8).
- **What a pass of B1 or B2 would mean:** the state model of studies 20 to 23 is not tied to the
  generator it was built on. It would say nothing about another vocabulary: the benchmark has the
  same 38 functions.
- **The published numbers are not a comparison.** They count programs that fit, at beam size 10, for
  models trained on the benchmark's own generator; this system searches 10,000 candidates and was
  trained elsewhere. They are shown for orientation next to this system's share of fits.
- **Anything that has to be changed after this commit** (a crash on an unforeseen task, say) is
  reported as a deviation with the reason.
