# Study 22, registered before the test data: generated relations at the hand-written relations' speed

Written on 2026-11-28, after development on seed 100 and before any task of seeds 12, 13 and 14 was
generated. The machine-readable part is `docs/prereg_study22.json`; `src/run22.py` reads its arms,
engine, cost and time limit from that file.

## Question

Study 21: relations the system generates and selects itself give a state model nearly as good as the
hand-written one per candidate, but they took two to three and a half times as long to compute, so at
equal CPU time the hand-written relations stayed 14 to 17 points ahead. Two side results pointed at a
combination that was not tested:

- transforming only the target lost nothing against also running functions on the state's variables;
- graded pooling (in what share of the examples a relation holds) closed the gap per candidate.

Relations of that kind need the transformed targets once per task and after that only comparisons per
value. **Computed in compiled code, are they level with the hand-written relations at equal CPU time?**

## What is tested

Everything is study 21's procedure except the pool and where it is computed.

- **Pool:** the graded templates of study 21 (share of the examples with equal reducers, with a smaller
  reducer, same difference in every example, the six list relations, ratio of lengths) between a
  variable x and T(target), for T one of the language's 30 one-list functions or none, plus "T leaves
  the target unchanged". 805 relations. No function is ever run on a state's variable.
- **Selection** as in study 21: boosted trees on every relation over the first 600 trace tasks, the 240
  with the largest gain are kept.
- **Computation:** `src/relkern.c`, checked against the Python version of study 21 on every relation
  of the pool (largest difference 2e-16). Numbers a transform produces are limited to +-10^15 in both
  versions so that 64-bit arithmetic and Python agree; only running products get that large.
- Guides, traces, engine, state-model training, cost `4 x (8 - z)` and budget: as in studies 20 and 21.

## Arms

| arm | relations of the state model | computed in |
|---|---|---|
| D | none | |
| E | the 42 hand-written relations (study 20) | Python |
| **F** | generated: graded, target only, 240 relations | C |
| Gg | generated: graded, either side, 240 relations (arm Gg of study 21) | Python |

## Registered tests

Unit: test task. 95% interval from a paired bootstrap over tasks, resampled within seed, 10,000
resamples. Tasks: the 900 tasks of 4 and 5 lines of **seeds 12, 13, 14** (150 tasks each of 3, 4 and 5
lines per seed, generated as in study 20). Nothing of these seeds exists yet.

| test | difference | measure | passes when the whole interval is |
|---|---|---|---|
| **F1** | F - E | solved within 0.112 s of CPU time | above -3 points (fails when wholly below -3) |
| **F2** | F - E | solved within 10,000 candidates | above -3 points (fails when wholly below -3) |
| **F3** | F - D | solved within 0.112 s of CPU time | above 0 |
| **F4** | F - Gg | solved within 0.112 s of CPU time | above 0 |
| **F5** | F - D | solved within 10,000 candidates by a program right on 20 fresh inputs | above 0 |

F3, F4 and F5 fail when the whole interval is below 0 and are inconclusive otherwise. The margin of 3
points is the one registered in study 21. The time limit is the one of studies 20 and 21.

Reported without a pass mark: every arm by length; F against Gg per candidate (does target-only lose
anything under graded pooling); time per candidate; and F against E with E's relation time taken away
(see below).

## Fairness of the time comparison, stated before the test

Arm F's relations are compiled; arm E's are Python. Measured in development, E's relation code takes
5.7 of its 25.6 µs per candidate (22%). So besides F1 the analysis reports F within 0.112 s against E
within 0.144 s, which is E with all of that time removed. The tree evaluation is compiled for every arm.

## Development (seed 100, 450 tasks; the registered pipeline run once)

| arm | 3 lines | 4 lines | 5 lines | 4-5 lines | within 0.112 s, 4-5 | right on fresh inputs, 4-5 | µs per candidate |
|---|---|---|---|---|---|---|---|
| D | 93.3 | 44.0 | 26.7 | 35.3 | 36.3 | 31.7 | 10.7 |
| E | 96.0 | 76.7 | 53.3 | 65.0 | 60.3 | 59.0 | 24.8 |
| F | 97.3 | 72.7 | 51.3 | 62.0 | 56.3 | 56.3 | 25.0 |
| Gg | 98.0 | 76.0 | 48.7 | 62.3 | 40.7 | 55.7 | 93.4 |

These numbers chose the settings and are not evidence. On them F3, F4 and F5 would pass, F1 would be
inconclusive (-4.0, -8.0 to -0.3) and F2 inconclusive (-3.0, -7.0 to +1.0). On this seed the
hand-written relations were about 3 points ahead of study 21's graded arm as well, and on study 21's
test seeds that arm ended level with them; so the development seed may flatter the hand-written set,
or not.

Tried in development and not adopted: all 805 relations without selection (61.0% of 4-5-line tasks
against 62.0%), up to 2,000 trees instead of 600 (62.0%), weight 3 (61.3%) and 6 (62.3%). The same
240 relations computed in Python give the same candidates at 70.6 µs per candidate against 25.4.

## Stated in advance

- **What a pass of F1 would mean:** on this language the hand-written relations of study 20 can be
  replaced by ones the system selects from a generic kit, at no cost in solved tasks per CPU second.
  It would not mean the system found a new kind of relation, and it says nothing about another
  language.
- **What changed against study 21 besides compilation:** the pool is smaller (805 against 2,335
  relations) and its numbers are clamped at +-10^15.
- **Same engine as studies 20 and 21.** The cheap engine fixes of the second outside review (no dead
  ends by construction, a cost for the root, one argument order for commutative functions) are not in
  this study.
