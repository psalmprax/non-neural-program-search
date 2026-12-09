# The package's search contract (`nnps.search`)

Phase 1 of [`implementation_and_validation_spec.md`](implementation_and_validation_spec.md) asks for one stable
search interface in the `nnps` package and for the state-aware search of studies 20 to 22 to be selectable through
the package's normal configuration. This page describes what was built on 9 December 2026, how it was checked, and
what it does not yet do. The study that decided Phase 1's gate, study 32, was registered in
[`prereg_study32.md`](prereg_study32.md) and passed ([`results_study32.md`](results_study32.md)): on 1,350 fresh
tasks at 1 s of CPU per task, the state model's scoring included, `Config(state_model="hand")` is right on 77.0%
of tasks against 57.2% for the package's earlier search.

## The contract

| Name | What it is |
|---|---|
| `SearchBudget` | What one search may spend: `max_evaluations` (always applied), and optionally `max_ast_work`, `max_cpu_seconds`, `max_wall_seconds`, `max_memory_bytes` |
| `SearchResult` | What a search found and spent: `status` (`FOUND`, `EXHAUSTED`, `UNRESOLVED_BUDGET`), `candidates`, `unique_states`, `evaluations`, `interpreter_work`, `guide_work`, `cpu_seconds`, `elapsed_seconds`, `peak_memory_bytes`, `stop_reason`, and a `record` with the engine, its settings, the guide, the problem and grammar fingerprints and the budget |
| `StateGuide` | Anything with `score(state, target, depth, context) -> float`, lower meaning a smaller estimated remaining cost. Optional: `begin(problem)`, `hidden_work(context)`, `max_hidden_work_per_state(n_examples)` |
| `SearchEngine` | Anything with `search(problem, guide, budget) -> SearchResult` |

The first engine is `LineSearchEngine`: best-first search over straight-line programs of the DeepCoder-style
language, the search of studies 11, 16 and 20 behind this contract. A candidate is one line, a function with its
arguments, executed on every example. Its options are study 20's: `dedup` (`"pair"`, a state is the variables
before and the new one; `"set"`, a state is the set of its variables), `last_type` (on the last line only
functions that return the output's type), `accumulate`, and `record_provenance`, which keeps every program that
reached a state while still expanding the state once. `max_lines` lowers the line limit. `LineProblem` holds a
task's examples and the line probabilities that order candidates; it keeps only `ins`, `outs`, `sig` and
`out_type`, so a reference program stored with a task cannot reach the engine or a guide.

Two guides come with it. `ConstantGuide` gives every state the same score, and the search order is then the
baseline's. `RelationStateGuide` wraps a `distsearch.StateModel`, the boosted trees of studies 20 to 22 on the
relations between a state and the target.

## Counters and limits

- `evaluations`: candidate lines executed.
- `interpreter_work`: applications of a function of the language to one example, made by the engine.
- `guide_work`: one unit per example for every state the guide scored, plus every application of a function of
  the language that the guide made itself (study 21's generated relations run functions on a state's variables;
  the hand-written relations and the compiled target-only relations of study 22 run none).
- `work` = `interpreter_work` + `guide_work`, the quantity `max_ast_work` limits.
- `cpu_seconds` and `elapsed_seconds`: the whole search, the guide's scoring and its per-task setup included.

A work unit is a count, not a time: scoring a state takes more time than one unit suggests when relations are
computed in Python, and less when they are compiled. Counts are for deterministic comparisons and tests. A
comparison at equal cost has to say whether it means work or time, and study 32 uses time.

Limits are exact. A candidate starts only if it fits: evaluations stay at or below `max_evaluations`, and work at
or below `max_ast_work` whatever the candidate turns out to do. A guide that runs functions of the language and
cannot bound how many per state cannot be held to a work limit, and the engine refuses that combination. Time and
memory are read before every candidate, so a search overruns them by at most one candidate. `EXHAUSTED` means the
queue ran empty before any limit: every candidate within the line limit was executed. A score is a ranking hint,
never a certificate; no guide here claims to be admissible.

## Choosing the state-aware search

```python
from nnps import Config, System, SearchBudget
out = System(Config(state_model="hand")).solve_deepcoder(seed=3, budget=SearchBudget(10_000, max_cpu_seconds=1.0))
```

`Config.state_model` is `"off"` (the default: the package's search before Phase 1, unchanged), `"hand"` (study
20's hand-written relations) or `"generated"` (relations the system selects itself, study 22). `"hand"` stays opt-in:
on another group's tasks with 3 examples each (study 33, [results](results_study33.md)) it was right more often
overall (+8.6 points) but 5.1 points less often on 2-line tasks, where it picks programs that fit the examples but
are wrong more often. The plan says why,
with the studies it rests on, and refuses the state model where it was not built: for the chain and many-operations
languages, and when there is no training data. With a state model, `DeepCoderDomain.state_guide` collects traces of
the search on 750 trace tasks of each length from 2 to 5 lines, labels each visited state as on a path to a
solution or not, fits boosted trees, and for `"generated"` first selects 240 relations from a generic graded pool.
The two kinds learn from the same traces; `"hand"` collects them without the raw states and values that only
`"generated"` needs. The plan then uses study 20's engine (states as sets, output type on the last line).

**Cost.** At the default sizes, on one core: the per-line guide, which every configuration trains, takes about
290 s of CPU; the hand state model adds about 440 s (traces about 425 s, fit about 12 s) and the whole preparation
peaks at about 1.1 GB. The generated relations' selection peaks at about 3.5 GB, so two such preparations do not
fit side by side in 6.44 GB ([`results/phase1/state_model_memory.txt`](../results/phase1/state_model_memory.txt)). With no state model and a candidate count, `solve_deepcoder` runs the old search code, so
`nnps.regress` still compares the package with the studies' stored results.

## How it was checked

`src/test_nnps_search.py`, 17 tests, in the core CI workflow:

- with no guide the engine executes study 16's candidates (`nnps.domains.search_lines`), and with one row of
  probabilities study 11's (`deepcoder.search`); a guide that scores every state alike changes nothing;
- with a state model it executes study 20's candidates (`distsearch.search`), with each engine option;
- results are deterministic; the problem and the guide never see the reference program;
- every program found re-executes, on generated tasks and on tasks with empty lists and values at the edges of the
  range;
- the evaluation limit is exact, the work limit is never exceeded and charges the guide, and CPU, wall-clock and
  memory limits stop the search;
- `EXHAUSTED` only when every candidate within the line limit has run, counted exactly;
- with provenance on, every recorded program reaches its state, and the state is expanded once;
- a guide must return a finite number; the relation guide states what it runs per state;
- the plans, and `System` end to end with a small state model;
- the hand state model learns from the same rows whether or not the traces keep their raw states.

`scripts/phase1/run_search_mutations.py` breaks 17 pieces of the engine and the plan one at a time; each change
makes at least one test fail (`results/phase1/search_mutations.txt`).

`scripts/phase1/reproduce_study22_dev.py` runs the engine with study 22's stored guides and models on the 450
development tasks of seed 100. For each of study 22's arms without a state model, with the hand-written relations
and with the generated relations, all 450 tasks come out as recorded: the same number of candidates and the same
program, or no solution within 10,000 candidates (`results/phase1/reproduce_study22_dev.txt`). That script needs
the study cache, which is not in the repository.

## Not done yet

Phase 1 of the specification lists more than this: a feature contract with consumed values, remaining budget and
pairwise relations as standard features; a scorer of remaining program cost rather than of being on a path; a
cheaper mode that scores selected states only; guide heads per depth; a bottom-up interface; meet in the middle; a
curriculum of certified shortest programs; and the switchable strategies A to D (pattern databases, bottom-up
composition with learned selection, failure-derived constraints, lexicase and evolution strategies). None of these
is built. They are listed in [`implementation_status.md`](implementation_status.md); the specification orders them
after the gate, which study 32 has now passed. Each needs its own registered comparison.
