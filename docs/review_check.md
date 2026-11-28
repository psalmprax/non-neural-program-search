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
