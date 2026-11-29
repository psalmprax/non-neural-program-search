# An outside code review, checked claim by claim (28 November 2026)

The user forwarded two reviews of this repository while study 20 was in development. Each claim that
can be checked was checked against the code or by a run. This file records what held, what did not,
and what changed because of it. "Confirmed" means the code does what the review says; where the review
also names a consequence, the table says whether that consequence was measured.

## Claims about results

| # | Claim | Verdict | Evidence | Consequence |
|---|---|---|---|---|
| 1 | The search of the DeepCoder-style language tells apart the same lines in a different order (`deepcoder.py`, `nnps/domains.py`: the key is the pair "variables before, new variable") | **Confirmed.** Effect much smaller than "up to k! of the budget" | Development seed 100, 450 tasks: 54.7% solved with the old key, 55.6% with the set of variables as key | Fixed as an option in `distsearch.search` (`dedup="set"`); used by every arm of study 20; one arm keeps the old engine |
| 2 | On the last line, functions that cannot return the output's type are still tried | **Confirmed.** No measured effect | Same tasks: 54.7% with and without the filter | Fixed as an option (`last_type=True`), used by every arm of study 20 |
| 3 | The pruning is unsound: a deeper state can block a shallower one | **Not confirmed** | The key holds every variable of the state, so equal keys have the same number of variables and therefore the same depth | None |
| 4 | The test sets of studies 11-16 hold few long programs (664 / 190 / 46 tasks of 3 / 4 / 5 lines) | **Confirmed** | The generator rejects dead code, which removes long programs more often; seed 100: 223 / 65 / 12 | Study 20 generates each length separately: 150 tasks each |
| 5 | Solutions are checked on the five given examples only | **Confirmed** | `deepcoder.check` | Study 20 runs every solution on 20 fresh inputs against the reference program (test D5) |
| 6 | The network of studies 11 and 16 clips values to ±64 while the trees see exact values | **Confirmed as a fact; whether it is a handicap is still open** | 21% of output values and a third of the tasks are clipped. With the limit at 256 or 1,024 the network guide changes by -1.4 to +2.4 points on seed 100 (`explore20_nnclamp.py`, exploratory, one seed). As the reviewer pointed out afterwards, that only enlarges a look-up table whose rows for rare large values stay almost untrained; a numeric input for large values was not tried | Stated in the README. A per-line network, the matching control for study 16's per-line trees, is still missing |
| 7 | Study 15: the bigram warm start of the Kraus model is destroyed before training | **Confirmed** | The start is not an isometry with one operator per symbol. After the orthonormalisation step its one-step predictions are 1.76 bits per symbol away from the bigram's (random table, 25 symbols) | Correction in the README. The two development numbers say nothing about a bigram start |
| 8 | Study 17: the recurrent net collapsed because of a training artefact | **Confirmed in the code; the mechanism fits the data** | Training pieces of 32 tokens each end with an end symbol; scoring runs over whole streams. Study 18 had already shown the collapse after 16 payments (5.29 and 6.73 bits) and a recurrent net trained on whole streams was the best model there | Correction in the README: that row of study 17 is not a measure of the method. The registered tests of study 17 did not use it |
| 9 | Study 2: the steps-to-go heuristic failed because its cost was added to every descendant | **Confirmed in the code; supported by a run on another language** | Study 20, development: the state model's cost added to a state's children only, 63.7% of 4-5-line tasks; the same cost passed on to all descendants, 36.3% (no model: 34.7%) | Note in the README: that negative result is not evidence against a distance heuristic |
| 10 | Study 3: backward search lost because one policy must split its probability between a forward and a backward move for the same situation | **Confirmed in the code; the cause is not shown** | `bidir.dataset` emits both labels for the same row | Note in the README: the result holds for this design, not for searching from both ends in general |
| 11 | Study 2: prohibition rules hurt because the probabilities are not renormalised | **Plausible, not shown** | Forbidden moves are skipped and the rest keep their cost. Skipping alone cannot move a remaining candidate later, so the loss must come from tasks whose only cheap solution contained a forbidden pair | None; a rerun would decide |
| 12 | Study 17's rule search repeats a rule four times | **Confirmed for the exploratory run only** | The registered result has three distinct rules | None for the registered result. The score should require newly covered frauds |
| 13 | The exploratory distance check of 27 November used random competitors and a yes/no label, and its relations look one arithmetic step ahead | **Confirmed** (the first two were stated in the write-up) | `explore20_distance.py` | Study 20 trains on the states the real search visits. The relations are still hand-written and still look one arithmetic step ahead; the README says so |

## The second review (28 November, after study 20)

A follow-up from the same reviewer audited study 20's code and its 1,350 stored test results. Its four
findings were checked on those results, and its cheap fixes were tried on development seed 100 with the
hand-written state model (`src/engine3.py`, `src/explore22.py`; exploratory, 300 tasks of 4 and 5
lines, solved within 10,000 candidates; study 20's engine: 65.0%).

| # | Finding | Verdict | Evidence | Fix tried, and what it gave |
|---|---|---|---|---|
| 1 | With the state model the search returns programs with unused lines: a junk line can make a state look better, and its cost is not passed on | **Confirmed** | Solutions with a line nothing reads: 60 of 1,051 (arm B), 61 of 1,053 (arm E), none of 743 without the model | Not expanding states that hold more unused results than the remaining lines can read, and only lines that read every unused result on the last line: 66.0%, 5-line tasks 53.3% to 56.0%, solutions with unused lines 6 to 2 |
| 2 | The root has no state cost, so every first line is tried before any second line | **Confirmed.** Costs tens of candidates per task, nothing at 10,000 | Of 260 tasks the guide alone solves in under 35 candidates, the state model needs 35 or more for 141. Solved within 35 candidates: 19.4% without the model, 8.8% with it | A cost of 32 for the root: solved within 35 candidates 5.7% to 17.0% on the development tasks (guide alone 14.7%), result at 10,000 unchanged. A cost of 16 changes nothing |
| 3 | On-path states are 26% of the training rows at depth 1 and 1.5% at depth 3, so the model carries a penalty on deep states | **Numbers confirmed; no gain from removing it** | Training logs of seeds 6-8 | Weights that give every depth the same on-path share: 66.0% against 66.7% without them |
| 4 | The newest variable's relations depend on the order of arrival while states are merged regardless of order; and there is no relation between two variables and the target | **Facts confirmed; the second half is the larger lead** | Reference programs in which no line combines two computed results: 88.5% solved at 4 lines, 66.4% at 5. One such line: 71.2% and 57.6%. Two or more: 50.0% and 52.3% | Not tried |
| 5 | For ZIPWITH with +, *, minimum, maximum both argument orders are tried | **Confirmed** | `deepcoder.arg_choices` | One order only: 66.0% alone, 66.7% with fix 1 |

Fixes 1, 2 and 5 together: 66.7% against 65.0%, and easy tasks are fast again. The reviewer's target
for these fixes (5-line tasks from 59% to 72% at equal time) is not in sight from them: on the
development seed they move 5-line tasks from 53.3% to 56.0%.

The reviewer's notes on the first check:

- Claim 3: agrees that the pruning is sound.
- Claim 6: a wider look-up table does not test exact values for the network; accepted, the entry above
  now says so.
- Claim 11: skipping forbidden moves never moves a remaining candidate later than without rules; what
  the reviewer adds is that renormalising would have moved the legal moves of such a state *earlier*.
  Both statements hold; neither was measured.
- A duplicated phrase in `docs/final_system.md`: fixed.

Its new design ("DOQS") is not assessed here. One of its parts is concrete enough to test on its own:
for ZIPWITH with minimum or maximum, look up the partner a variable needs by a bit mask of the positions
where it already equals the target.

## The reviewer's reaction to study 21 (28 November)

- **"Graded plus target-only is the untested sweet spot."** Taken up as study 22
  ([registration](prereg_study22.md)). On the development seed the combination costs what the
  hand-written relations cost per candidate (25.0 against 24.8 µs) and is 3 to 4 points behind them, so
  the reviewer's forecast "beats the hand-written set on every metric" is not what development shows;
  the test seeds decide.
- **"The loss sits in ZIPWITH with +, - and *."** Confirmed on study 20's stored results (arm E, seeds
  6-8), by the kind of the reference program's last line:

  | last line | 4 lines | 5 lines |
  |---|---|---|
  | a function of one argument | 87.6% of 249 | 63.1% of 222 |
  | ZIPWITH with minimum or maximum | 87.0% of 54 | 51.3% of 76 |
  | TAKE, DROP, ACCESS | 73.1% of 67 | 66.7% of 84 |
  | ZIPWITH with +, - or * | 53.8% of 80 | 44.1% of 68 |

  When the target is the sum or difference of two computed lists, neither list alone looks like the
  target, and the state model reads one variable at a time.
- **"Commutative functions: change the search's line list, never the generator's."** That is how
  `engine3.py` does it; `deepcoder.arg_choices`, which the task generator also calls, is untouched.
- **A generic form of the missing two-variable relation** (my note, untested): apply the language's own
  two-list functions to (target, variable). ZIPWITH(-) of the target and a variable is exactly the
  partner that ZIPWITH(+) would need, and the reverse for subtraction, without writing an inverse by
  hand. The relations of the other variables to that partner are then a second view of the state.

## The audit of commit 24a7074 (28 November, while study 22's test ran)

Checked on the code and on development seed 100 (`src/explore23.py`, `results/explore23_summary.json`;
exploratory, 300 tasks of 4 and 5 lines, engine and time limit of studies 20-22).

| # | Finding | Verdict | Evidence | What fixing it gave on the development seed |
|---|---|---|---|---|
| 1 | The guides of studies 11-22 are trained on tasks whose lengths follow the generator, which rejects most long programs | **Confirmed** | Seed 100, 30,000 training tasks: 65.3% one line, 24.9% two, 7.4% three, 2.0% four, 0.46% five. 137 of the per-line guide's 44,218 training rows are at line 5 | A guide trained on 6,000 tasks of each length: guide alone 36.3% against 35.3%; with the hand-written state model 67.0% against 65.0% (5 lines: 58.7% against 53.3%). Real, and far from "massive" |
| 1b | The guide's features are category codes passed as numbers, and a missing second input is padded with 0, which is also a code | **Confirmed in the code** | `deepcoder.task_features`, `nnps/domains.py` | Not tried |
| 2 | The generated relations treat a number as a list of one element; with "best over the variables" one integer pins some relations at their maximum | **Confirmed** | The ratio of lengths against a one-element list is 1.0 for any target of two or more elements. 24% of the development tasks have an integer among the intermediate results, 8% an integer input | Separate slots for lists and numbers (`genrel.FastTypedRel`): 64.7% against 62.0% per candidate with the old guide, 64.7% against 64.7% with the balanced guide; at equal time 56.3% against 56.7% and 57.3% against 57.7%. No clear gain |
| 2b | The selection does not see the types, so relations get chosen as stand-ins for a type | **Confirmed** (for example "length of HEAD(target) over length of x") | `results/selection22_test.json` | In the typed selection the trees see the target facts |
| 2c | The generated transforms skip the language's limit of +-10,000 | **Confirmed** | `genrel.make_kit` | Study 22 limits them at +-10^15 so that C and Python agree; the language's own limit was not tried |
| 3 | The dead-end rule of `engine3.py` could be tighter (counting unused lists and numbers separately; lists too short for the target; a state with fewer unused results dominates) | **The reasoning is right** | No function takes two numbers, and none turns two lists into a number | Not implemented |
| 4 | The 14-19% of 5-line solutions that fail on fresh inputs are not caused by the state model | **Confirmed** | Same share per length in every arm of studies 20, 21 and 22 | n/a |

The audit called findings 1 and 2 "the two biggest hidden bugs" and proposed this check. Both are real
descriptions of the code. On the development seed each is worth between 0 and 2.7 points, which is
inside the noise of 300 tasks. The measured weak spot remains the one in the previous section: programs
whose last line is ZIPWITH with +, - or *.

The audit's new design ("Q-SYNTH") is not assessed here.

## The design advice for study 23 (28 November), and what the study found

The reviewer accepted that two of the review's forecasts for studies 21 and 22 had missed, and advised: take
the two-variable steps first, then a public benchmark. Each point of the advice, what was done with
it, and what came out ([study 23](../README.md), seeds 15 to 17, 900 tasks of 4 and 5 lines):

| # | Advice | What was done | Outcome |
|---|---|---|---|
| 1 | Pair relations must not hide function runs: compute them from cached numbers per variable, in compiled code | `rk_pairs` in `relkern.c`: six reducers stored per variable, 40 relations of a pair and the target, no list read again, no function run | **Held.** +7.2 points per candidate (P1), +3.7 at equal CPU time (P2), +25.0 on the tasks that end in ZIPWITH with +, - or * (P3); all passed |
| 2 | Or an explicit partner look-up, with every look-up counted and judged at equal CPU time and equal function runs | Built with inverse rules the program finds by trying pairs of functions on random lists (three rules); each rule application is one counted function run | **It costs more than it finds.** +3.3 per candidate, -1.1 at equal CPU time (P7 inconclusive), -4.9 within 10,000 function runs. On top of the pair relations -2.0 at equal CPU time |
| 3 | An arm for the small fixes alone (no dead ends, root cost, one argument order for commutative functions, balanced guide) | Arm `fix`; dropping the lines a solution does not need was added to the bundle | **Held as a bundle.** +3.0 per candidate against study 20's system (P4 passed), +2.7 at equal CPU time. Not taken apart |
| 4 | Apply the commutative rule in the search's list of lines only, never in `deepcoder.arg_choices` | Done so (`engine3.children`); the generator and the reference programs are untouched | n/a |
| 5 | Aim at ZIPWITH with +, - and *, and keep it generic | The operations of the pair relations are read from the language's five two-list functions and checked against them; the look-up rules are found, not written. No rule exists for * (the language has no two-list division) | The system's own choice of 40 pair relations from a pool of 725 came within 1.7 points of the hand-chosen 40 (P8 inconclusive) and was level at equal CPU time |
| 6 | Then a public benchmark | Not started. It needs a download, which needs the owner's permission | n/a |

Two arms went beyond the advice: the system's own choice of pair relations, and the same with no
hand-written relation left. The second is 4.9 points behind the hand-written arm (P9 inconclusive,
below zero) and 3.9 ahead of study 20's hand-written system at equal CPU time (P10 passed).

## Audit of 90cc86a (study 23) and the advice for study 24 (28 November, evening)

**The code-level points on study 23.** Checked against the code and measured in a scratch copy. The
committed code was not changed: the audit itself advises against speed changes before study 24.

| # | Claim | Verdict | Check |
|---|---|---|---|
| 1 | `rk_pairs` computes both orders of a pair for every relation, although for a commutative operation with the same reducer on both variables the two orders are equal; this holds for 28 of the 40 hand-chosen relations and would save nearly half of the work | **Right; the saving is smaller** | 28 of 40 confirmed (24 with one reducer in all three places, 4 counting ones). With the proposed guard the results are identical and a call takes 9% less with one earlier variable, 19% with four, 25% with six: about 1 µs per call, 0.6 µs of the 39.9 µs per candidate |
| 2 | `PairTarget.child` copies all stored reducers into the new state even when the state has one line left; its children are last lines and never read the copy | **Right, small** | 24% of the scored states have four lines (2%, 22%, 53%, 24% for one to four). The copy costs about 1.3 µs there: 0.2 µs per candidate |
| 3 | In arm `gen` every new value is flattened and reduced twice, once for the pair relations and once for the generated relations of single variables | **Right** | `rk_vector` reduces its argument itself (`relkern.c`, line 73). Both results are kept per value, so the cost is paid once per new value |
| 4 | The models with pair relations have more trees (527 to 600 against 414 to 519) | **Right** | `results/selection23_test.json` |
| 5 | The system's choice of pair relations is unstable (13 of 40 on all three seeds, 79 different ones) because 725 relations are selected on 600 tasks; this lets noisy relations such as `length(a) - sum(b) = length(target)` in, overfits the traces, and explains a better held-out AUC with 1.7 points fewer solved | **Facts right, explanation not supported** | The two relations named are not noise. For a number the sum is the number, so they are the length rules of DROP and TAKE, and the first was chosen on all three seeds. Most of the change between seeds is among relations that coincide for numbers (sum, minimum, maximum, first and last of a number are the number): merged that way, 31 to 32 of each seed's 40 fall into a class chosen on every seed. The real cost of the redundancy: the 40 slots hold 24 to 25 different classes where the hand-chosen 40 hold 40. Overfitting is not shown: the AUC is measured on held-out trace tasks, and the difference in solved tasks (-1.7, -3.4 to +0.1) lies inside its interval |

What follows: a pool typed by the kind of each variable (list or number), as the audit of 24a7074
proposed for single variables, would remove the duplicates. The three speed points together are worth
about 1 µs per candidate plus the double reduction. Both are left for after study 24.

**The five checks asked for before study 24 is registered,** as they stood when the registration
was committed (29 November, `47066c4`; details in [the registration](prereg_study24.md)).

| # | Check | Outcome |
|---|---|---|
| 1 | Run the benchmark's reference programs through `deepcoder.run` and require the same outputs (division of negative numbers, Take, Drop and Access at the edges, empty lists, bounds on intermediate values) | **Done.** 5,978 of 6,000 gave the file's outputs as the interpreter was. The other 22 call Take or Drop with a negative number, which the benchmark treats as a Python slice. No value of any reference run leaves -50..50, so that is the benchmark's bound, where this project had 10,000. With both rules switched on (`run24.bench()`) all 6,000 agree. Division of negative numbers, odd and even and the argument order agreed from the start, as the audit suspected they might not. Access (5 uses) cannot be settled from the files; the stricter rule is kept |
| 2 | Program lengths and input types against what the code assumes (`MAXT = 5`, three input signatures in `task_features`) | **Done.** No program has more than 5 lines (`NONE` has 200 of each length 1 to 5, which the paper does not say). 620 tasks give (number, list), on which `task_features` would have raised, as the audit said; they are renamed to (list, number). No task has three inputs or only a number |
| 3 | Make correctness on held-out inputs the primary measure | **Adopted.** The files hold no extra examples, so a program is right when it equals the reference program on 20 fresh inputs. On own tasks in the benchmark's format two thirds of the programs that fit are right |
| 4 | Two training conditions, zero-shot and matched; arms without state model, with pair relations, and with no hand-written relation | **Registered so**, with three training seeds per condition. The matched generator takes the format and nothing of the other generator's habits (41% of the benchmark's tasks have an input the program never uses; this project's generator has none) |
| 5 | No speed changes before study 24 | **Followed** |

**What study 24 then found** (registered `47066c4`, 6,000 benchmark tasks, three training seeds per
condition): the state model with pair relations adds 13.8 points right on fresh inputs after
retraining on the format and 12.0 with study 23's models unchanged; retraining adds 2.4. The audit's
worry that relations trained on 5 examples would misfire on 3 is not borne out at that size. Its
third check mattered most: on the benchmark 16 to 23% of the programs that fit are wrong on fresh
inputs, and 57% on 5-line tasks. What nobody had asked about turned out larger than all of it: the
benchmark's programs are shortest programs, this project's are not, and on tasks that need five
lines the system gets 10% right ([README](../README.md), study 24).

**The format alone, on this project's own generator** (exploratory; development seed 100; 300 tasks
of 4 and 5 lines; 3 examples, lists of 1 to 5 elements, values from -50 to 50;
`results/dev24_summary.json`). "Fits": solved within 10,000 candidates on the 3 examples. "Right":
and equal to the reference program on 20 fresh inputs.

| | fits | right | of the fits, right |
|---|---|---|---|
| zero-shot, guide only | 48.7% | 29.3% | 71% |
| zero-shot, pair relations | 82.7% | 48.0% | 67% |
| zero-shot, no hand-written relation | 80.0% | 47.7% | 68% |
| matched, guide only | 48.7% | 29.0% | 71% |
| matched, pair relations | 84.0% | 50.7% | 69% |
| matched, no hand-written relation | 84.7% | 53.3% | 70% |

- The state model carries over to the new format without retraining: +18.7 points right (+13.7 to
  +23.7) zero-shot, +21.7 (+16.7 to +26.7) matched.
- Retraining on the new format adds little for the hand-written arm (+2.7, -0.7 to +6.3) and more for
  the generated one (+5.7, +1.7 to +9.7). The guide does not care (-0.3).
- A third of the programs that fit are wrong, and 99 of 126 wrong ones are shorter than the reference
  program: three short examples do not pin a 4- or 5-line program down. The benchmark's own tasks are
  built so that no shorter program fits their examples, so this number will differ there.
- The zero-shot guide was checked against study 23's on the old tasks (largest difference 3e-08).

**The download** was not made on 28 November: the forwarded audit recommends approving it, but the
approval has to come from the owner's own words. The owner gave it on 29 November; only the six
DeepCoder test files were fetched, into a folder outside this repository.

## Claims about the code as software

Spot checks confirm the list. None of it was changed in this session.

- `run17.py`, `run18.py` and `banksim.py` create directories under `/home/claude` when imported.
- `Config` has fields nothing reads (`seq_lambda`, `seed`); some combinations contradict each other.
- `test_codec.py` prints its flipped-bit check without asserting it.
- `ctxmix.c` and `tsetlin.c` do not check allocations or argument ranges.
- No licence, no packaging file, no continuous integration; script numbers drifted from study numbers.

## The two proposals

- **"Track 1"** (fix the engine, value bank with partner look-up, a cost-to-go trained on the search's
  own runs, top-m look-ahead, parameterised library learning, a compiled core). Study 20 is the
  cost-to-go item. The others are untested here.
- **"Track 2", a new system of five engines.** Its parts are known methods: bottom-up search over
  values that agree on the examples, inverse semantics for the last step, library learning by
  anti-unification, counterexample-guided disambiguation. Its speed figures are estimates; nothing in
  it has been measured. One part is this project's own open idea (a transfer-matrix heuristic over
  abstract states), and the review's warning about it is worth keeping: with 0/1 transitions almost
  every abstract state is one or two steps from the goal, so the transitions must carry probabilities.
- **The rating** (7.2 of 10; 8.5 as a research record, 5.0 as a library) is a fair reading. The record
  is a research record at toy scale and was never packaged for others to use.
