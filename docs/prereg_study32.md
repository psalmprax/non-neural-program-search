# Study 32 registration: the state-aware search through the package, at equal CPU time

Registered on 9 December 2026, before any task, guide or model of the test seeds 50, 51 and 52 was made. The
machine-readable form is [`prereg_study32.json`](prereg_study32.json); where the two differ, the JSON file holds.
The code is `src/run32.py`.

## Why this study

Phase 1 of [`implementation_and_validation_spec.md`](implementation_and_validation_spec.md) asks that the
state-aware search of studies 20 to 22 be selectable through the package's normal configuration, that it reproduce
earlier recorded candidate behaviour, and that it "improve at least one pre-registered fresh task family at equal
actual CPU/work budget without materially degrading other families".

Studies 20 to 22 ran the state model from study scripts, at an equal CPU time of 0.112 s per task. Since then:

- `nnps.search` gives the package one search contract (`SearchBudget`, `SearchResult`, `StateGuide`,
  `SearchEngine`) and an engine, `LineSearchEngine`, whose limits are exact and whose CPU time includes the
  state model's scoring;
- `Config(state_model="hand")` and `Config(state_model="generated")` select the state model of study 20 and of
  study 22, and `DeepCoderDomain.state_guide` trains it on the search's own traces.

This study runs every arm through that path on fresh tasks. It is mainly a replication of studies 20 and 22
through the package, at a larger budget (1 s of CPU per task), with an ablation and a blind arm added. It does not
test a new method.

## Settled on the development seed before registering

Development used seed 100 and the stored results of earlier studies only.

- With no guide, with a guide that scores every state alike, and with a state model, `LineSearchEngine` executes
  the candidates of studies 11, 16 and 20 exactly (`src/test_nnps_search.py`).
- Run on the 450 development tasks of seed 100 with study 22's stored guides and models, it reproduces study 22's
  recorded results task by task: 450 of 450 for the arm without a state model, 450 of 450 with the hand-written
  relations and 450 of 450 with the generated relations (`results/phase1/reproduce_study22_dev.txt`).
- Every stage of `run32.py` was run end to end on seed 100 at reduced sizes (`S32_SMOKE=1`).
- Every setting below is one that study 20 or 22 registered. None was tuned for this study.

## Tasks

For each test seed s, with base = 200000 + 1000 s: 150 tasks each of 3, 4 and 5 lines, made by
`deepcoder.make_dataset(150, base + 30 + L, (L,))`, the generator and seed offsets of study 20's evaluation sets.
That gives 450 tasks per seed and 1,350 in all.

The guide is trained on base + 1 (30,000 tasks) and validated on base + 2 (2,000). The state models are trained on
750 trace tasks of each length from 2 to 5 lines (base + 42 to base + 45). No search sees a task's reference
program; it is used only to check solutions on fresh inputs and to group tasks.

**Families.** L3, L4 and L5 are the tasks whose reference program has 3, 4 or 5 lines. The decision rule uses
these three. The following subgroups are reported, with intervals and no decision:

- W, two-variable wiring: some line of the reference program takes two arguments that are both computed by
  earlier lines;
- N, nested: the longest chain of dependent lines in the reference program has at least 4 lines.

On the 450 development tasks of seed 100 these hold for 253 and 227 tasks.

**Not run.** Programs of 6 and 8 lines: the language allows at most 5. Longer examples: the per-line guide's
features assume five examples per task. Unused inputs: the generator makes no task with an unused input or line
(`deepcoder.make_task` requires every input and every line to be used), so this family cannot be formed here. The C enumerator of studies 25 and 26 holds values as 8-bit integers under
the benchmark's interpreter; 111 of the 450 development tasks of this generator cannot be represented in it, and
values beyond that range in the middle of a program cannot be reached. A compiled engine for this value range is
the subject of Phase 2.

## Arms

| Arm | Configuration | Role |
|---|---|---|
| P | `Config()` | The package before Phase 1: per-line guide, the search of study 16 |
| A | P's guide, engine of study 20 (states as sets, output type on the last line), no state model | Ablation: the engine changes without the state model |
| H | `Config(state_model="hand")` | State model on study 20's hand-written relations |
| G | `Config(state_model="generated")` | State model on relations the system selects itself (study 22) |
| B | Uniform prior, no learned guide, the search of study 16 | Blind best-first enumeration |

The state models: traces with the per-line guide and study 20's engine, at most 10,000 candidates per trace task,
up to 100 off-path states per task, rows drawn with `numpy.random.default_rng(1000 * seed)`; boosted trees by
`distsearch.fit_state_model` (at most 600 trees, LightGBM seed equal to the test seed); cost weight 4, linear form,
clip 8. For G, 240 relations are selected from the graded target-side pool on the first 150 trace tasks of each
length, as in study 22. H and G learn from the same traces.

## Budget and measurement

Every search gets `SearchBudget(max_evaluations=10**9, max_cpu_seconds=1.0)`. The CPU time is the process time
of the whole search as the engine measures it: the guide's scoring and the per-task setup of the relations are
included. Training the guide and the state models is a one-time cost per seed. It is reported and not charged to
the searches.

The arms of a task run back to back in one process, in an order rotated by the task's index (P A H G B, then
A H G B P, and so on). The test stage runs one seed at a time with nothing else on the machine. Results are
written every 10 tasks. After an interruption the unsaved tasks are run again with all their arms.

## Outcome

**right(T)**, the primary outcome: a program is found within T seconds of CPU, it re-executes on the task's
examples, and it gives the reference program's output on 20 fresh inputs. These are drawn with
`random.Random(7919 * seed + task index)`; an input on which the reference program leaves the value range is drawn
again.

**solved(T)**, secondary: a program is found within T. Both are reported at T = 0.1, 0.3 and 1.0 s, read off the
same runs from the CPU time at which each solution was found.

## Tests and decision rule

| Test | Comparison | Question |
|---|---|---|
| **Q1 (gate)** | H against P | Does the state-aware search, chosen through the package, beat the package's search before Phase 1? |
| Q2 | G against P | The same with relations the system selects itself |
| Q3 | H against A | Is the gain the state model's, beyond the engine changes? |
| Q4 | H against B | Against blind enumeration |

For each test and gate family: the difference in right(1.0) between the two arms, task by task, averaged over the
family's tasks, with a 95% percentile interval from 10,000 bootstrap resamples of tasks (pairs kept; the three
seeds pooled; one generator, `numpy.random.default_rng(32)`, drawn from in the order Q1 to Q4 and, within each,
L3, L4, L5, then W and N). The margin is 3 points.

- **PASS**: on at least one gate family the interval lies above 0, and on every gate family its lower end lies
  above -3 points.
- **FAIL**: on some gate family the interval lies wholly below -3 points, or on every gate family its upper end is
  at or below 0.
- **INCONCLUSIVE**: anything else.

Phase 1's gate is met if Q1 passes. Q2 to Q4 are reported with their intervals and verdicts, without a correction
for multiplicity, and cannot change the gate.

## Expectations, which are not criteria

From studies 20 to 22 at 0.112 s per task: H ahead of P on 4- and 5-line tasks, little difference on 3-line tasks,
where nearly every task is solved; G between P and H; A a little above P; B lowest. With a budget nine times
larger, P solves more than it did there, and the gap may be smaller.

## Reported in any case

Shares for every arm, family and budget, for both outcomes and per seed; candidates and CPU time at each solution;
the training cost of the guide and the state models; solutions that fit the examples but fail on fresh inputs;
every search that raised an error. The software conditions of the gate, and any deviation from this protocol, will
be stated with the results.
