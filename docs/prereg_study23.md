# Study 23, registered before the test data: steps that combine two computed results

Written on 2026-11-28, after development on seed 100 and before any task of seeds 15, 16 and 17 was
generated. The machine-readable part is `docs/prereg_study23.json`; `src/run23.py` reads its arms,
cost and time limit from that file, and `src/analyze_study23.py` reads the tests from it.

## Question

The state model of studies 20 to 22 compares **one** variable at a time with the target. Its
measured weak spot (check of the audit of 24a7074, `docs/review_check.md`): when the reference
program's last line combines two computed lists with ZIPWITH and +, - or *, 53.8% of the 4-line tasks
were solved, against 87.6% when the last line takes one argument. No single variable looks like the
target one step before such a line.

**Does it help to give the state model relations between two variables and the target, computed
without running any function? Is an explicit look-up of the missing partner better at the same
cost? And do the small engine and guide fixes of the second outside review help as a bundle?**

## What is tested

**The bundle of small fixes** (arm `fix`), each tried separately on the development seed after
study 22 (`docs/review_check.md`), here together:

- *Guide.* The per-line trees are trained on 30,000 tasks with 6,000 of each length 1 to 5 (90,000
  lines). Study 20's guide is trained on 30,000 tasks as the generator gives them: 65% have one line,
  0.5% have five (44,218 lines).
- *No dead ends* (`src/engine3.py`). A created variable no later line reads is "unread". A state with
  more unread variables than lines left + 1 is not expanded, and the last possible line must read
  every unread variable. A state is the pair (set of values, set of unread values).
- *One argument order* for ZIPWITH with +, *, min, max, in the search's list of lines only.
- *A cost for the root*: 32, so that a second line can be tried before every first line has been.
- A line can give the target while a created variable is still unread. Such a solution is returned
  with the lines its answer does not need dropped, so that they cannot fail on other inputs.
- The state model is trained on this engine's own traces under this guide (3,000 trace tasks, budget
  10,000, 100 off-path states per task, as before).

**Pair relations** (arm `pairs`). For every pair of variables (a, b) of a state: in what share of
the examples does `op(r1(a), r2(b)) = r3(target)` hold. `op` is one of the scalar operations of the
language's five two-list functions (+, -, *, min, max; checked against those functions), `r` one of
the six reducers of the kit (length, sum, minimum, maximum, first, last); a number counts as a list
of one element. Both orders of a pair are tried. Two views per relation, as for single variables:
the best over all pairs of the state, and the best over the pairs that contain the newest variable.
40 relations chosen by hand: the 30 with the same reducer in all three places, 5 with
first(a), length(b), length(target), and 5 that count how many of the six reducers fit in every
example. They are computed from the six reducers each variable got when it was created
(`rk_pairs` in `src/relkern.c`): **no list is read again and no function of the language is run.**

**Partner look-up** (arms `partner`, `both`). `engine3.partner_rules` tries every pair of two-list
functions on random lists and keeps the pairs where one undoes the other. It finds three rules
(for ZIPWITH with + and with -). When a new list appears and the target is a list, each rule
computes the partner the new list would need (one function run on the five examples, counted as a
hidden run) and looks it up among the state's variables. On a hit the completing line is executed
and counted as a candidate. Only a partner of exactly the computed value is found; a longer list
that starts with it is not.

**The system's own pair relations** (arms `ownpairs`, `gen`). Pool: every (op, r1, r2, r3), without
the mirror images of the commutative operations, plus the five counting relations: 725. Boosted
trees see the whole pool next to the generated relations of single variables and the target facts
on the first 600 trace tasks; the 40 with the largest gain are kept. Arm `gen` also replaces the
42 hand-written relations of single variables by 240 generated ones, chosen per variable type
(lists and numbers separately) from study 22's pool: no hand-written relation is left.

## Arms

All arms use the per-line trees as guide, 10,000 candidates, cost `4 x (8 - z)` for a state.

| arm | guide and engine | relations of the state model |
|---|---|---|
| `base` | study 20's (arm E of studies 20 to 22, unchanged) | 42 hand-written |
| `fix` | balanced guide, fixed engine | 42 hand-written |
| `pairs` | as `fix` | hand-written + 40 hand-chosen pair relations |
| `partner` | as `fix`, with partner look-up | 42 hand-written |
| `both` | as `fix`, with partner look-up | hand-written + 40 hand-chosen pair relations |
| `ownpairs` | as `fix` | hand-written + the system's own 40 pair relations |
| `gen` | as `fix` | 240 generated + the system's own 40 pair relations |

`pairs`, `partner`, `both`, `ownpairs` and `gen` share guide, engine and training traces with `fix`.
`base` differs from `fix` in guide, engine and training traces at once.

## Registered tests

Unit: test task. 95% interval from a paired bootstrap over tasks, resampled within seed, 10,000
resamples. Tasks: the 900 tasks of 4 and 5 lines of **seeds 15, 16, 17** (150 tasks each of 3, 4 and
5 lines per seed, generated as in study 20). Nothing of these seeds exists yet.

| test | difference | measure | passes when the whole interval is |
|---|---|---|---|
| **P1** | `pairs` - `fix` | solved within 10,000 candidates | above 0 |
| **P2** | `pairs` - `fix` | solved within 0.112 s of CPU time | above 0 |
| **P3** | `pairs` - `fix` | solved within 10,000 candidates, only tasks whose reference program ends in ZIPWITH with +, - or * | above 0 |
| **P4** | `fix` - `base` | solved within 10,000 candidates | above 0 |
| **P5** | `pairs` - `base` | solved within 0.112 s of CPU time | above 0 |
| **P6** | `pairs` - `base` | solved within 10,000 candidates by a program right on 20 fresh inputs | above 0 |
| **P7** | `partner` - `fix` | solved within 0.112 s of CPU time | above 0 |
| **P8** | `ownpairs` - `pairs` | solved within 10,000 candidates | above -3 points |
| **P9** | `gen` - `pairs` | solved within 10,000 candidates | above -3 points |
| **P10** | `gen` - `base` | solved within 0.112 s of CPU time | above 0 |

A test fails when the whole interval is below its mark and is inconclusive otherwise. The margin of
3 points and the time limit are those of studies 20 to 22. A candidate is one executed line on the
five examples; the completing line of a partner hit is a candidate.

Reported without a pass mark: every arm by length; the arms by the kind of the reference program's
last line; `partner` and `both` within 10,000 function runs (candidates plus hidden runs); `both`
against `pairs`; `fix` against `base` at equal time; time per candidate; which pair relations the
system chose on each seed and how many of them are among the hand-chosen 40.

## Development (seed 100, 450 tasks; the registered pipeline run once)

| arm | 3 lines | 4 lines | 5 lines | 4-5 lines | within 0.112 s, 4-5 | right on fresh inputs, 4-5 | µs per candidate | hidden runs per candidate |
|---|---|---|---|---|---|---|---|---|
| `base` | 96.0 | 76.7 | 53.3 | 65.0 | 59.3 | 59.0 | 26.8 | |
| `fix` | 98.0 | 77.3 | 61.3 | 69.3 | 60.0 | 62.3 | 28.0 | |
| `pairs` | 99.3 | 84.7 | 66.0 | 75.3 | 66.3 | 68.0 | 39.5 | |
| `partner` | 99.3 | 82.0 | 65.3 | 73.7 | 60.3 | 66.7 | 40.0 | 1.49 |
| `both` | 99.3 | 85.3 | 66.7 | 76.0 | 63.0 | 68.7 | 51.5 | 1.40 |
| `ownpairs` | 100.0 | 85.3 | 67.3 | 76.3 | 63.7 | 68.0 | 41.2 | |
| `gen` | 99.3 | 82.0 | 64.7 | 73.3 | 60.7 | 66.0 | 34.1 | |

These numbers chose the settings and are not evidence. On them P1 to P6 and P8 would pass; P7
(+0.3, -2.3 to +3.0), P9 (-2.0, -5.7 to +1.7) and P10 (+1.3, -3.3 to +6.0) would be inconclusive.
On the 62 development tasks that end in ZIPWITH with +, - or *: `fix` 41.9%, `pairs` 64.5%,
`partner` 58.1%, `ownpairs` 56.5%.

Tried in development and not adopted: weight 3 and 6 for `pairs` (75.0% and 74.3% of the 4-5-line
tasks against 75.3%) and weight 6 for `fix` (66.7% against 69.3%); generated relations of single
variables without pair relations under the fixes (64.3%); generated relations of single variables
with the hand-chosen pair relations (73.0%).

## Stated in advance

- **What I expect.** P1, P2, P3 pass. P4 passes or is inconclusive. P7 is inconclusive: the look-up
  finds programs (+4.3 points per candidate in development) and costs about what it finds (1.5
  function runs and 12 µs per candidate). P9 and P10 are inconclusive, as the same comparisons were
  in studies 21 and 22.
- **The fixes do not pay at equal time on the development seed** (+0.7, -2.0 to +3.3). They remove
  candidates on the last line, which were the cheapest ones, so the average candidate costs more.
  P4 is per candidate; the comparison at equal time is reported next to it.
- **The bundle is not taken apart.** P4 cannot say which of its parts matters. P1 to P3 test the
  pair relations alone: same guide, engine and traces on both sides.
- **What a pass of P1 to P3 would mean:** on this language, relations between two variables and the
  target, read off six numbers per variable, let the state model see a two-variable last step coming.
  The operations are those of this language's two-list functions and the reducers those of this
  kit. It says nothing about another language.
- **Hand-chosen or not.** The 40 relations of arm `pairs` are my choice; arms `ownpairs` and `gen`
  use the system's choice from the full pool. On the development seed 15 of its 40 are among mine,
  and it picked the relation for dropping the first n elements, `length(a) - first(b) =
  length(target)`, which my 40 do not contain.
- **Time comparison.** The hand-written relations of single variables are Python in every arm that
  has them; pair relations, generated relations and the tree evaluation are compiled.
- **Not in this study:** a partner look-up that also finds longer partners; pair relations on
  transformed targets; a second round of traces collected with the state model switched on.
