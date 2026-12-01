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

## Three reviews of study 24 and of the proposed study 25 (30 November)

Three outside reviews came in together: a review of study 24 with four changes to the first plan
for study 25, a long proposal for a new design ("Track A" and "Track B"), and a review of the second
plan (several rounds of search and retraining) that advised against registering it. All three ask
for the same first step: look at the stored results and run cheap development checks before
anything is registered. That was done; no study 25 is registered. Scripts:
`src/explore25_stored.py` (stored results of study 24 only; no search) and `src/explore25.py`
(development seed 100 only; no task of the benchmark). Results: `results/explore25_stored.json`,
`results/explore25_summary.json`, `results/explore25_seeds.json`.

**Claims checked**

| Claim | Verdict |
|---|---|
| The numbers quoted from study 24 (+12.0, +13.8, +6.9, 1% → 45% at 4 lines, 57% of 5-line fits wrong) | **Confirmed** |
| "Searching on for a shorter program" cannot help on the benchmark's 5-line tasks | **Confirmed.** All 846 fits there (three seeds, matched condition, pair relations) have five lines |
| The state model's training traces are collected with the guide alone, so they hold few deep wrong states | **Confirmed.** Round one has 1,119 wrong states with four lines among 178,658 wrong states |
| The generator never leaves an input unread; the search does not force every input to be read | **Confirmed** (`deepcoder.make_task`; `engine3` starts with no unread variables) |
| Unread inputs hurt the state model ("pollute" its features) | **Small.** Among two-input tasks, those with one input unread are solved right *more* often than those that read both, at equal length (+15.7 points matched, +12.1 zero-shot), but reading both inputs is the hard case. Against tasks with a single list input, the fairer comparison (asked for by a later review), unread-input tasks are 2.4 points behind with the state model (2.7 zero-shot) and 6.9 with the guide alone |
| Wrong 5-line programs "often" read the input the reference leaves alone | **Not supported.** 26 of 991 wrong fits on such tasks do; no right fit does |
| Study 24 searched 2,000 of the 6,000 tasks, so 4,000 are untouched for study 25 | **Wrong.** Study 24 searched all 6,000 (the registered tests used 2,000; all six files are reported). No untouched benchmark task remains. A fresh test set has to come from a generator; the benchmark can still serve as a yardstick that nothing is tuned on, if that is said |
| Code facts of the design proposal: a function's probability is split evenly over its argument choices; the guide's features have two zero-padded input slots and use the line number; exact differences are clipped to ±20; empty lists reduce to 0 in `relkern.c`; the generated pool has no contiguous-slice or element-wise kinds, which the hand-written relations have | **Confirmed** in the code. Coverage kinds (share of elements found) are not missing: they are in `genrel.py` and were dropped in study 21's development because they did not help ([prereg_study21.md](prereg_study21.md), note 2) |
| That missing kinds are *the* reason generated relations trail by 3 points | **Untested.** A plausible explanation, cheap to test |
| A complete table of 2-line values plus inverse steps "solves 100%" of 1-3-line tasks and of 5-line programs built as two 2-line halves, in under 0.5 ms | **A forecast; nothing measured.** That shape is rare: only 7.8% of the benchmark's 5-line programs end in a line whose computed arguments need at most two lines each; 36% end in a one-argument line on a 4-line result; 57% reuse an intermediate result, so counting lines by expression size overcounts them (the proposal's own point about ancestor sets) |
| Two sound pruning rules: with a number as output, more unread lists than lines left is a dead end; no list function of this language lengthens a list | **Correct as far as reasoning shows** (no function that returns a number reads two lists). The second is a rule for the last line only: a short list in the middle can still feed SUM or HEAD. Neither measured |
| Labels come from the reference program (`distsearch.collect`), so a loop either "cheats" or trains on the 57% wrong fits | **Half right.** The labels do come from the reference program, but only on tasks the system generates itself, whose program is free; no proposal trains on the benchmark's tasks, so the 57% would not enter |
| Study 20's development already tried a second round (4-5-line tasks: 62.7, 62.7, 60.3% against 63.3 and 65.0% for one round) | **Confirmed** (`results/dev20_summary.json`) |
| The loop on the `chain` language went from 674 to 961.8 (studies 12-13); 572 of 9,445 positives at depth 4 in study 20 | **Confirmed** (the README line number given points at another table) |

A fourth document, a status comparison written against `fff37f4` (before these checks), adds four
points. All four hold: coverage kinds were tried and dropped in study 21 (corrected in the table);
the length rule holds on the last line only (corrected); the unread-input numbers in
`analysis_study24_output.txt` pool lengths (27.2% against 20.5% for the guide alone, mostly because
unread inputs are common among short programs), which the within-length comparison below replaces;
and the loop that worked on the `chain` language (studies 12-13) trained on the programs the system
had found itself (`nnps/chain.py`), while the DeepCoder state model learns from the generator's own
programs plus the traces of its search. A second round here is therefore closer to DAgger with free
labels than to the `chain` loop's self-training. Its request for a 5-example yardstick was not
followed: gen5 keeps the benchmark's 3 examples and counts a program right only on 20 fresh inputs,
which keeps search reach (fits) apart from ambiguity (fits that are wrong).

**What the stored results of study 24 say** (`explore25_stored.py`)

- On 4-line tasks a fit longer than the reference is wrong 70% of the time (456 of 648), one of the
  reference's length 28% (818 of 2,910). On 5-line tasks every fit has five lines.
- Tasks with an output equal to one of the inputs (this generator makes none) are solved right
  less often, at equal length: −4.9 points (matched), −5.7 (zero-shot).

**Development check 1: a second round of traces** (`explore25.py`)

Development tasks that need five lines ("gen5"): 1,500 5-line tasks in the benchmark's format from
this project's generator; the 253 for which two searches of 100,000 candidates each (guide alone,
and with the round-one state model), allowed at most four lines, found no program that fits. As a
yardstick they behave like the benchmark's 5-line file: round one gets 12.3% right on them, against
10.1% on `LENGTH_GENERALIZATION` in study 24. Four trainings of the state model, each fitted with
three seeds of the boosted trees (rows of 3,000 trace tasks each):

| training | right | fits | right at equal CPU time |
|---|---|---|---|
| r1: study 24's matched rows (guide alone) | 11.3 | 32.3 | 2.0 |
| r2: new tasks, traces with r1 switched on | 15.7 | 40.1 | 4.0 |
| r12: rows of r1 and r2 | 12.9 | 35.4 | 2.9 |
| r1x2: rows of r1 and of 3,000 more tasks under the guide alone (same number of trace tasks as r12) | 13.6 | 37.9 | 0.9 |

r2 − r1: +4.3 points right (+0.7 to +8.0); r1x2 − r1: +2.2 (−0.1 to +4.9); r2 − r1x2: +2.1 (−1.4 to
+5.8). Three fits of the same rows differ by up to 2.3 points. On the 400 own tasks of 4-5 lines
(most of which have shorter solutions; one fit each) nothing changes (32.8 to 33.8%). The traces with the state
model on do hold the deep wrong states that round one lacks (10,807 with four lines, against
1,119). So a second round adds a few points on tasks that need five lines, and at most half of that
is due to the traces being collected with the state model on rather than to there being more of
them. At equal CPU time every variant gets 1-4% of these tasks.

**Development check 2: choosing among programs that fit**

The search goes on after the first fit (up to 5 fits, at most 10,000 more candidates; round-one
model), the fits are run on 20 made-up inputs of the task's format (made without the reference
program), and the largest group of fits that agree is chosen.

| tasks | with a fit | first fit | shortest | largest agreeing group | any of the fits right |
|---|---|---|---|---|---|
| gen5 (253) | 83 | 12.3 | 12.3 | 12.6 | 19.0 |
| own, 4-5 lines (400) | 346 | 32.8 | 34.2 | 33.2 | 42.2 |

Agreement − first fit: +0.4 (−0.8 to +1.6) on gen5. The made-up inputs separate right from wrong
programs well (right fits fall into more than one group on 1 of 83 and 13 of 346 tasks), but the
wrong fits agree among themselves just as often: on 110 of the 346 own tasks all five fits agree on
all 20 inputs. Choosing has head-room (12 → 19% on gen5) that agreement does not reach.

**What this changes**

- Study 25 as last proposed (rounds of retraining on 5-line tasks) would measure a gain of a few
  points that is mostly "more traces". Not registered.
- Neither a length rule nor agreement on made-up inputs is worth a registered test as it stands.
- The generator's habits are not the cause of the 5-line wall: unread inputs cost about 2 points,
  outputs equal to an input about 5.
- What the project has never measured is a plain bottom-up enumerator (values that agree on the
  examples kept once, exact line counts with shared results) at equal CPU time. It is also the tool
  for an exact "needs five lines" filter (gen5 relies on two searches) and for counting how often
  three examples leave several different shortest programs. Its parts are published
  ([prior work](prior_work.md): BUSTLE and CrossBeam search bottom-up); the comparison here is not.

**The review that recommended study 25 (30 November).** It asked for a plain bottom-up enumerator as
study 25, with five details: three modes of the enumerator, both sides of the language question,
three time budgets, fresh certified tasks of two kinds with three function orders, and a fairer
unread-input comparison. How each was followed is in [prereg_study25.md](prereg_study25.md); the
fifth changed one finding above (unread inputs cost about 2 points, not nothing). The study's result
is in the README.

**The review that recommended study 26 (30 November).** It asked for learned guidance inside the C
bottom-up search, on tasks that the plain search does not finish, with five details. How each was
followed is in [prereg_study26.md](prereg_study26.md). Its predictions against what was measured:

| Prediction | Measured |
|---|---|
| Certifying a 6-line task with 5 examples takes 1.5-4 s | 1-3 s for a task that passes; about 1 in 6 to 1 in 8 generated tasks passes |
| The plain search gets 0-10% of such tasks within 0.31-1 s | 0.0% at 0.31 s, 0.2% at 1 s |
| Five examples lift the share of fits that are right to 75-85% | 57.8% for the plain search, 53-54% for the learned arms |
| A compact scorer in C cuts the learned search's cost from 700 times to 2-6 times | 12% slower per executed line |

## An outside rating of `fff37f4` (30 November): 6.5 of 10

A rating of the code, logs and results as of study 24 (8.0 as a research code base, 4.5 as integrated
software), with a list of defects. Checked against the code and data of `a46f81d`:

| Claim | Verdict |
|---|---|
| A fit counts as right if no valid fresh input was found (`run20.generalizes`, `run24.right_on`) | **True of the code, never happened.** Every test task of studies 24 (7,000), 25 (800) and 26 (450) has 20 fresh inputs, and so do the 5,400 evaluation tasks of seeds 6-17. Not changed: the study scripts are the record |
| The intervals resample tasks only and ignore the spread between training seeds | **True of the method.** Every registered test of studies 24, 25 and 26 points the same way for each seed or run on its own (`src/seeds_check.py`, `results/seeds_check.json`; study 24 recomputed the same way). The one soft spot is G9, whose third run touches zero (−6.0, −12.0 to +0.0) |
| `analyze_study24.py` reads `NNPS_CACHE`, not `NNPS_CACHE20`, and skips the breakdown by kind | **True of the code, harmless here:** both default to the same folder, and the breakdown is in the output |
| Studies 17 and 18 call a test failed when it is behind on average, even if the interval crosses zero | **True.** It was study 18's registered rule, and its three failures all have intervals below zero. Study 17's H-b (−0.006, −0.014 to +0.001) crosses zero: the README now says so |
| Study 22 compares generated relations in C with hand-written ones in Python | **True, and handled there:** study 22 also reports the comparison without the hand-written relations' time (−6.4), and the generated ones stay behind |
| Non-minimal tasks inflated the levels of studies 11-23; held-out AUC chose pair relations that lost in the search | **True**, reported since studies 24 and 23 |
| A use-after-free in `ctxmix.py` (`np.ascontiguousarray(...).ctypes.data_as`) | **Wrong:** NumPy's `data_as` keeps a reference to the array for as long as the pointer lives |
| A fixed output buffer in `ctxmix.py` | **Guarded:** the coder stops writing at the buffer's end and `compress` asserts on it |
| Side contexts hash categories with a count `K` computed again on each stream (`tokctx.side_contexts`) | **True:** a test stream whose largest category differs from training would scramble the trained keys |
| The planner of `src/nnps/` emits guides the domains reject (`trees&tt` on the DeepCoder-style language, the per-depth split with a neural net on the chain language), its explanation can contradict the plan, and `seq_lambda` is never read | **True** |
| `src/nnps/` stops at study 18 | **True**; studies 19-26 are not in the package |
| Unchecked allocations in `ctxmix.c`; an unchecked `o[4096]` in `tsetlin.c` | **True** (no failure seen in the runs) |
| Old test files run their work on import; `test_codec.py` asserts nothing | **True:** they are scripts |
| `requirements.txt` calls JAX "study 3 only" | **True:** the tensor-train guide of many operations uses it too. Corrected; matplotlib added for the charts |
| `memory_mb()` under-reports the compressor's memory | **True of the function** (it counts the hash tables only); the 4.4 GB in the README is measured |

The rating's points on capability are older than studies 25 and 26: a plain enumerator in C gets
45% of the benchmark's 5-line file right in one second, and a learned scorer inside it adds 13.8 points
on 6-line tasks.

## A rating of `fcaa497` (30 November, 7.0 of 10) and study 27

The rating found three points in study 26's write-up (penalties do carry on through the buckets; the
pooled drop in fits that are right is a Simpson's paradox; the function input is `x[47]`), all
confirmed and corrected in `12b5cd5`, together with the software fixes it asked for. It proposed
study 27. What its proposals gave:

| Proposal | Measured |
|---|---|
| (i) The guide's costs outweigh the scorer's penalty: scale them down | **Right.** Scaled by 0.25 the guide adds 4.0 points on top of the scorer on 6-line tasks at 1 s (H9), where study 26 measured −6.7; level at 3 s and with the benchmark's habits |
| (ii) A cheap chain shadows an expensive one-line value: try one-line values first | No effect in development (identical except one task) |
| (iii) A value reached two ways is counted twice in the base cost | No effect in development (identical on all three cells) |
| (iv) The guide's presence, 1 − Π(1 − p), in place of its maximum | Worse in development (5-line tasks, 1 s: 52.5 against 62.5) |
| About 50 generated relations on the 8-bit cells of `oeg.c`, with and without the function | Built (50 of 292). Ahead of the plain search per CPU second (H1, +10.7), 5 points behind the hand-written relations (H5, H6), the function worth 5.6 (H7) |

A second message the same evening set the bar for study 27 as "generated relations reproduce (or
match) study 26's win with zero hand-written features". They reproduce the win over the plain search
and do not match the hand-written relations. "Zero hand-written features" is too strong: the 16
comparisons were chosen by hand, once, for lists and numbers in general.

## Three reviews of study 28 (1 December, afternoon), checked against the data

Three outside reviews read the study 28 write-up and the chat summaries, then posed ten audit questions.
Every answer below comes from the result files or a new measurement (`src/audit28.py`,
`results/audit28_*.json`). "Not logged" means the test did not record it.

| # | Question or claim | Answer | Verdict on the claim |
|---|---|---|---|
| 1 | The 7 failed registrations are hidden | All 18 are in the README's test table with forecast and result, misses marked. The misses: IL3 (forecast inconclusive; `plain` ahead −6.3), IL6 (inconclusive; `gen` ahead +7.7), ST3 (`gen` ahead; inconclusive +1.3), ST4 (inconclusive; `uni_loo` ahead +6.7), ST5 (inconclusive; `uni` ahead −12.0), ST6 (inconclusive; `gen` ahead +8.3), BV2 (`plain` ahead; inconclusive +2.7). The registration named no primary tests: it grouped the 18 by question, all of equal weight, so "none of the misses is a main test" (said in chat) was a framing made afterwards and is withdrawn; the count is 11 of 18 | Wrong about the README, right about the chat summary and about the framing |
| 2 | Fit against right is missing | The analysis output always had fits in brackets; the README gave only pooled shares. Per cell, within 3 s, the share of fits that are wrong (`plain` / `gen`): strings 6 lines 45% / 32%, 5 lines 34% / 33%; integer lists 6 lines one fit / 33%, 5 lines 21% / 25%; bit-vectors 5 lines 38% / 38%, 4 lines 21% / 19%. Now in the README | Right that it was not shown per cell. My plain-language "about a third or more" was too broad: a fifth to almost half, by cell |
| 3 | The −6.3 on 5-line integer lists is spurious early stops | Of 300 task-runs at 1 s: the scorer lost 22 that the plain search got right and won 3. In 17 of the 22 it had found nothing yet (its penalties pushed the needed values back); in 5 it stopped on a wrong fit (4 of them before the plain search's right one). Mostly misranking, partly overfitting. "Only buys speed" was wrong for this cell; corrected | Right that it was brushed aside; the cause is mostly the other one of the two it named |
| 4 | The hybrid confounds features with pooling (reconstructed: pooled 34.3% and 14.6%) | Within 3 s on 6-line tasks, strings: `uni` 38.0, `uni_pool` 26.0, `gen` 46.3, `uni_loo` 17.7; integer lists: 12.7, 7.0, 20.3, 8.0. ST5 and IL5 compare `uni_pool` with `uni`, the same features, so they measure pooling alone. Feature choice is ST6 and IL6 (`gen` − `uni`, +8.3 and +7.7). The reconstruction misreads the deltas. Two real caveats found while checking: the pooled scorer used 53% of the integer-list rows the vocabulary's own scorer used (86-92% for strings), and a hybrid of shared features plus the vocabulary's own relations was not tested | Wrong on the arithmetic; right that the better hybrid was not tried |
| 5 | Bit-vectors quietly cut from 6 lines to 5 | The registered rule picked the length where the plain search mostly had not finished within 1 s in development. Bit-vectors met it at 5 lines (25% fits at 1 s); integer lists and strings at 5 did not (80%, 100%), so they used 6. A 6-line bit-vector calibration was started twice and never finished: one was stopped by a machine restart, one by me once 5 lines met the rule. Not logged: any 6-line bit-vector result. The cells are not matched in difficulty (the plain search gets 30.7% of 5-line bit-vectors right within 3 s, against 11.0% and 0.3%) | Right that "bit-vectors do not gain" is shown for 5 lines only; now stated so |
| 6 | The 40-minute hang; what "92 of 92 identical" checked | Diff: commit `f8a2b2f` (clock read every 4,096 rejected candidates and every argument pair). Cause: in each cost bucket the search pairs values from two pools and rejects pairs whose lines exceed the limit before running them. On 4-line bit-vectors the pools are large and almost every pair is rejected, so the loop ran without reaching the clock. New measurement: pools are indexed by priority, not by line count, so the search looks at argument pairs it then skips or rejects. Their share of the CPU time (cycle counter on one pair in 256, `src/audit28b.py`): hard cells at most 1.1% in either arm; 5-line integer lists 16% (`plain`) against 29% (`gen`), 5-line strings 38% against 41%, 4-line bit-vectors 59% against 60%. "In both arms alike" was wrong for 5-line integer lists. The check of 92 runs compared the executed lines at the fit and the program's length, not pass or fail; the throughput change was not measured | Right that it is wasted work and not only a missing clock; the loop is unchanged (it would need a tighter filter on pairs) |
| 7 | The plain search varies across runs, so timing jitter contradicts "92 identical"; pseudoreplication | Each run uses a different order of the functions (and training seed), not a repeat. With a fixed order the search is deterministic: rerun, 219 of 221 runs that fit before 2.5 s gave the same line count at the fit. The 2 others ended near the time limit, where the machine's load decides whether a fit comes in time; a second rerun matched them too. Tests: per task the mean over the three runs, bootstrap over the 100 tasks, so N = 100 paired by task; per-run tests are in `results/check28.json` | Wrong on both: runs differ by order, and N is 100 |
| 8 | Throughput, and what the plain search prunes | Median executed lines per CPU second over runs: integer lists `plain` 2.2 million, `gen` 2.0, universal 1.1; strings 8.7, 1.2, 0.7-1.2; bit-vectors 17.4, 4.6, 3.3-4.0 (totals divided by totals, as in the README: 2.7/2.2, 5.5/1.8, 8.2/5.3). Lines at equal executed lines: `results/check28.json`. Pruning in the plain search: observational equivalence (a value equal on all examples to a stored one is dropped), types, commutative functions tried once per pair, crashes dropped, at most the task's length in lines, the last line of the target's type; programs are graphs of shared lines, so they have no dead lines | Fair questions; the plain search is the pruned bottom-up enumerator of studies 25-27, not naive |
| 9 | The 22 comparisons and the training split | Listed in `docs/prereg_study28.md`. 16 come from study 27; 6 were added in study 28 after the vocabularies were chosen (has suffix, part of, contains, bits within, bits contain, equal bits). On integer lists and strings all 22 take values in the traces; on bit-vectors 6 (equal, smaller, larger and the three bit comparisons). Training per seed: integer lists 3,000 tasks (182,000 rows, 5,800 positive), strings 3,000 (106,000-109,000 rows, 4,700 positive), bit-vectors 2,250 (94,000-98,000 rows, 3,300 positive), 10% of tasks held out for AUC. The 50 relations and the trees come from those rows only. Development (seed 100) used its own scorers and tasks; test tasks (seed 31) and training seeds (32-34) are separate | Right that "written once, in general" overstated how blind the comparisons were to the vocabularies |
| 10 | Task realism | Random programs of each vocabulary's functions, 5 examples from the input sampler, 20 fresh inputs per task (all 600 have 20). String inputs look like spreadsheet text; the programs are not tasks people wrote. My plain-language "pulling names out of e-mail addresses" described functions, not tasks, and implied more realism than there is. A comparison with BUSTLE needs its benchmark tasks, which are not in this repository | Right |

A second round of reviews (1 December, evening) added: the timer is `clock()`, the process's CPU time,
not wall-clock time, and the 2 flips of 221 come from the other run sharing the machine. The pooled scorer
took the same number of rows from each vocabulary, as many as bit-vectors had (the smallest), so bit-vectors
did not flood it. Pooled against leave-one-out on 6-line integer lists within 3 s: −1.0 (−4.7 to +2.3), so
"below zero-shot" is not shown. No training or development program equals a test program (checked: 0 of 24,750
training tasks, 0 shared with development). Per run, the scorer's gain on strings holds under each of the
three function orders (6-line, 3 s: 44, 48, 47 against 8, 13, 12 of 100). The orders are random, though, and
a plain search with a function order learned from data, or a per-task order fixed at the start, was not
tested in this study. Study 26's guide was such a per-task order on DeepCoder.

Also raised: comparing +31.7 on strings with +16.0 on DeepCoder depends on where the plain search
starts. On these two cells it starts at the same place: 0, 0, 0 and 11.0% right at 0.1, 0.31, 1 and 3 s
on strings, against 0, 0, 0 and 10.0% on DeepCoder. Averaged over the four budgets, the scorer adds 21.2
points on strings against 6.8 and 10.4 on DeepCoder. The four budgets were registered; averaging over
them was chosen afterwards. A speed-up ratio cannot be computed on either: within 3 s the plain search never
reaches what the scorer reaches in 1 s. The
machine restarts were during development, not the test. The two processes of a run share the machine,
so cache contention is not controlled; the arms of one task run one after another in the same process.

## The search's time limit (found in study 28's test)

Not from a review: two bit-vector runs of study 28's test hung, because the search rejected candidates with
too many lines without reading the clock. The same code is in `oeg.c`, where it let runs of studies 26
and 27 overrun their 3 seconds by at most 1.7 s. No test run of studies 26-28 found a program after its 3
seconds, so no reported figure changes. `xe.c` now reads the clock on rejections too; `oeg.c` is left as it was run.

## Claims about the code as software

Spot checks confirm the list. Fixed on 30 November, after the rating above (no result changes; the
analyses were rerun and their outputs are identical):

- Side contexts take the number of categories from the training stream when the package calls them
  (`tokctx.side_contexts(..., K=)`, `nnps/sequence.py`), so a test stream gets the same keys whatever
  its own largest category; study 18's calls are unchanged (`test_side.py`).
- The planner names only guides its domain builds and explains what it chose; `seq_lambda` reaches the
  search; the unused `seed` field is gone; `python3 -m nnps seq` asks for missing folders
  (`test_nnps.py`).
- Every allocation in `oe.c`, `oeg.c` and `ctxmix.c` is checked; `cm_next_dist` no longer keeps the
  caller's arrays, and `next_dist` checks their lengths; the Tsetlin machine refuses more than 4,096
  clauses, T ≤ 0 or s ≤ 1.
- `test_codec.py` asserts its flipped-bit check; five old test scripts, `analyze_study24.py` and
  `seeds_check.py` do nothing on import; the analyses read the cache folder from `NNPS_CACHE20`.

Not changed: `run17.py`, `run18.py` and `banksim.py` still create directories when imported, because
their module level is the study itself; no licence, packaging file or continuous integration; script
numbers drifted from study numbers.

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
