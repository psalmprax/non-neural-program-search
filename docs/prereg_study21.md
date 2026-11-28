# Study 21, registered before the test data: can the system build the state model's relations itself?

Written on 2026-11-28, after development on seed 100 and before any task of seeds 9, 10 and 11 was
generated. The machine-readable part is `docs/prereg_study21.json`; `src/run21.py` reads its arms,
engine, cost and time limit from that file.

## Question

Study 20 lifted the solved share of 4- and 5-line tasks from 38% to 69% with a model that reads the
state each line produced next to the target. Its 42 relations between a variable and the target were
written by hand for this language, so the gain cannot move to another language as it stands. Studies 4,
5 and 11 had the system generate its features from the language itself.

Does that generator, pointed at (variable, target) pairs and selected on the search's own traces, give
a state model as good as the hand-written one?

## What is tested

Guides (per-line trees, no network), tasks, traces, engine, cost `4 x (8 - z)` and budget are those of
study 20. Only the relations change (`src/genrel.py`).

- **Generator: `featsynth.py`, unchanged since study 4.** It knows no language. Its kit: six reducers
  (length, sum, minimum, maximum, first, last), six list relations (equal, prefix, suffix, subsequence,
  sub-multiset, subset), elementwise order, and "a transform leaves it unchanged", each pooled over the
  five examples as all-or-nothing.
- **Transforms: every function of the language that takes one list**, 30 of the 38, by that rule and
  not by choice. A number counts as a list of one element.
- **Candidates:** for a variable x and the target, compare T(x) with T(target), T(x) with the target,
  x with T(target) and x with the target. 1,789 candidate relations; each value of each is a yes/no
  column, 4,792 columns.
- **State features**, the same two views as in study 20: does any variable of the state have the
  column, and does the newest variable have it; plus the types of the newest variable and the target.
- **Selection, automatic, on training traces only:** the first 150 trace tasks of each length (600
  tasks, about 40,000 states), boosted trees on every column, keep the 240 columns with the largest
  gain.

## Arms

| arm | relations of the state model |
|---|---|
| D | none (per-line trees alone) |
| E | the 42 hand-written relations (arm E of study 20) |
| **G** | generated: generator unchanged, 240 columns |
| **Gt** | generated, only candidates that transform the target or nothing, 240 columns |
| Gg | generated with graded templates (see below), 240 relations |
| H | hand-written and G together |

## An accounting problem, stated before the test

A relation that compares T(x) with something runs the function T on a variable of the state. That is
a look-ahead the candidate count does not see: in development arm G runs 3.8 functions per candidate
for its relations. So:

- the plain candidate claim is made with **Gt**, which never runs a function on a state's variable;
- arm G is also judged within 10,000 **function runs** (candidates plus functions run for relations)
  and within the CPU time limit;
- the hand-written relations run no function, but ten of them answer "could one arithmetic step
  produce this" by a closed formula. That is look-ahead too, of a kind the system did not find itself.

## Registered tests

Unit: test task. 95% interval from a paired bootstrap over tasks, resampled within seed, 10,000
resamples. Tasks: the 900 tasks of 4 and 5 lines of **seeds 9, 10, 11** (150 tasks each of 3, 4 and 5
lines per seed, generated as in study 20). Nothing of these seeds exists yet.

| test | difference | measure | passes when the whole interval is |
|---|---|---|---|
| **G1** | Gt - D | solved within 10,000 candidates | above 0 |
| **G2** | G - D | solved within 10,000 function runs | above 0 |
| **G3** | G - E | solved within 10,000 candidates | above -3 points (fails when wholly below -3) |
| **G4** | G - D | solved within 0.112 s of CPU time | above 0 |
| **G5** | G - D | solved within 10,000 candidates by a program right on 20 fresh inputs | above 0 |

G1, G2, G4 and G5 fail when the whole interval is below 0 and are inconclusive otherwise. The margin
of 3 points in G3, a tenth of the hand-written gain, was fixed before the first development result.

Reported without a pass mark: every arm by length, at equal function runs and at equal time; Gt, Gg
and H against E; time and function runs per candidate; which relations were selected.

## Development (seed 100, 450 tasks; the registered pipeline run once)

| arm | 3 lines | 4 lines | 5 lines | 4-5 lines | within 10,000 function runs, 4-5 | within 0.112 s, 4-5 | µs per candidate | functions run per candidate |
|---|---|---|---|---|---|---|---|---|
| D | 93.3 | 44.0 | 26.7 | 35.3 | 35.3 | 36.0 | 11 | 0 |
| E | 96.0 | 76.7 | 53.3 | 65.0 | 65.0 | 60.0 | 26 | 0 |
| G | 97.3 | 74.0 | 47.3 | 60.7 | 46.7 | 44.7 | 73 | 3.8 |
| Gt | 97.3 | 68.7 | 46.7 | 57.7 | 57.7 | 44.3 | 52 | 0 |
| Gg | 98.0 | 76.0 | 48.7 | 62.3 | 46.0 | 40.7 | 97 | 4.2 |
| H | 98.0 | 77.3 | 58.7 | 68.0 | 50.7 | 46.3 | 83 | 3.8 |

These numbers chose the settings and are not evidence. On them G1, G2, G4 and G5 would pass and G3
would be inconclusive (-4.3 points, -8.7 to -0.3).

## What was changed during development

1. **The selection rule.** First: the rule of study 4 (rank by mutual information, keep 400 distinct
   columns, then trees, keep 120). Arm G then solved 56.0% of the 4-5-line tasks. Trees on every column
   and 240 kept: 60.7%. The second rule is registered. 480 columns for Gt: 59.3% against 57.7%, not
   adopted.
2. **Graded templates (arm Gg).** The hand-written model leans on graded quantities. I added a second
   pool with the same construction and graded pooling: in what share of the examples a relation holds,
   and the ratio of two lengths. Two "share of elements found" templates did not help and were
   dropped. This pool is my addition and was shaped by looking at the hand-written model, so arm G,
   not Gg, carries the registered tests.
3. Weight 4 was kept (2: 58.7%, 8: 61.0% for the graded pool).

## Stated in advance

- **"Builds itself" means: selects and composes.** The generator's kit (reducers, list relations) is
  hand-made, generic, and unchanged since study 4. What the system contributes is the transforms (the
  language's own functions), the combination, and the selection. It does not invent a template.
- **Same language.** A pass says the hand-written relations can be replaced here. Transfer to another
  language is not tested.
- **Cost.** The generated relations are computed in Python at 52 to 97 µs per candidate against 26 for
  the hand-written ones. G4 will show whether they still pay for their time against no model; against
  the hand-written model they do not in development (44.7% against 60.0%).
- **A second outside review arrived during development.** Its four findings about study 20 were
  checked on the stored results and hold: solutions with unused lines appear only with the state model
  (60 of 1,051), the search sweeps the whole first line before going deeper (141 of 260 easy tasks need
  35 candidates or more), on-path states are 26% of the training rows at depth 1 and 1.5% at depth 3,
  and tasks with a two-argument function are solved 18 to 19 points less often. None of this is
  changed here, so that the arms differ in their relations only. It is the next study.
