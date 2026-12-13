# Implementation status

Kept alongside
[`implementation_and_validation_spec.md`](implementation_and_validation_spec.md),
whose section 10 defines the states used here. A row says what has been shown
and no more. "Software verified" means that the code does what its contract
says on controlled inputs; it carries no claim about performance on real
problems.

| State | Meaning |
|---|---|
| `PLANNED` | In the specification; not implemented |
| `IMPLEMENTED_UNTESTED` | Code exists; its declared test has not passed |
| `SOFTWARE_VERIFIED` | Contract and regression tests pass |
| `BENCHMARKED_EXPLORATORY` | Measured, but not under a protocol fixed before the run |
| `CONFIRMATORY_PASS` | Criteria registered in advance passed on fresh tasks or data |
| `REPLICATED` | A confirmatory result reproduced independently |
| `INCONCLUSIVE` | The evidence does not settle the question asked |
| `FAILED` | A criterion registered in advance was not met |
| `UNRESOLVED` | The method or proof did not finish within its limits |

Last revised 9 December 2026, with the repair recorded in
[`check_242bc30.md`](check_242bc30.md), and again that evening with study 33 ([`results_study33.md`](results_study33.md)).

## Phase 0: repository integrity and CI

| Item | State | Code | Tests | Evidence | Limits |
|---|---|---|---|---|---|
| Continuous replay across machines | `SOFTWARE_VERIFIED` | `src/scientia_x/continuous.py` (`_replay_observation`, `_replay_rejuvenation`, `_adopt_registration`, `from_dict`) | `src/test_scientia_x_continuous.py`, 70 tests; 18 mutations, each noticed | `docs/check_242bc30.md`; `results/check_242bc30/` | Tried on two sets of glibc maths routines on x86-64 only. Events are about 15 times larger than fingerprints. Reopening a long ledger reruns every rejuvenation. |
| Ledgers written before the repair | `SOFTWARE_VERIFIED` | same, schema 1 path | two tests on the earlier form, two on the unmerged forms | `results/check_242bc30/earlier_ledgers.txt` | Replay only where arithmetic matches the writer's bit for bit; elsewhere a stated refusal. |
| Ledger checks its chain only when something changed | `SOFTWARE_VERIFIED` | `src/scientia_x/core.py` (`_change_marker`, `_verify_if_changed`, `append`) | `src/test_scientia_x.py`, 34 tests, 8 of them new; 7 mutations, each noticed | `docs/check_242bc30.md`, section 13; `results/check_242bc30/sqlite_change_counters.txt`, `ledger_mutations.txt` | A change written into the file behind SQLite's back while a ledger is open is found at the next opening or `verify()`, not at the next read. Counters checked on SQLite 3.45.1 only. |
| Evolutionary checkpoint traceback | Audited, no change needed | `src/scientia_x/proposers.py` | `src/test_scientia_x_evolutionary_checkpoint.py`, 7 tests | `docs/check_242bc30.md`, section 10 | The traceback belongs to commits `e4f8180` and `4476a97`. |
| Both CI workflows green on the head | Green on `70e574a` (core run 48213564647, QPhase run 48213564639) and on `2a8c953` before it; for later commits see the pull request | `.github/workflows/` | | `results/check_242bc30/ci_commands_run_locally.txt` | |
| Whole test directory passes, skips reported (spec section 8.2) | `SOFTWARE_VERIFIED` on the Phase 0 head, and on `c415104` after the engine repair (706 passed, none skipped on this machine; [`results/phase1/checks_c415104.txt`](../results/phase1/checks_c415104.txt)) | `src/test_nnps.py`, `src/test_xe.py` | `python -m pytest -q -rs` from `src/` | `docs/check_242bc30.md`, section 9; `results/check_242bc30/ci_commands_run_locally.txt` (step `broad_suite`) | `test_study3.py`, a script outside pytest and CI, needs jax and was not run. CI logs cannot be read from where this was checked. Later on 9 December `test_xe.py::test_time_limit_integer_lists` failed: the compiled engine could overrun a 1 s time limit by up to 0.37 s; it skips on CI. Repaired that day (the value table grows from stored hashes; 360 of 360 searches identical to the earlier build; overruns at most 0.025 s; [`results/phase1/xe_time_limit.txt`](../results/phase1/xe_time_limit.txt), [open_questions.md](open_questions.md), section 15). |

## SCIENTIA-X

Protocol documents in `docs/prereg_scientia_x_*.md` were committed together
with the code they describe, so none of the benchmark results below counts as
confirmatory. The documents themselves now say so.

| Component | State | Code | Tests | Result on record | Limits |
|---|---|---|---|---|---|
| Hypothesis archive, Bayes update, expected information gain, hash-chained ledger | `SOFTWARE_VERIFIED` | `scientia_x/core.py` | `test_scientia_x.py` | | The posterior is conditional on the hypotheses and likelihoods supplied. The ledger detects alteration; it does not stop an owner replacing the file. |
| Experiment selection by information gain against random, fixed and mean-residual choice (`SCIENTIA-X-BENCH-001`) | `INCONCLUSIVE` | `scientia_x/benchmark.py` | `test_scientia_x_benchmark.py` | 500 synthetic trials per condition: better than random on several measures; against a fixed schedule and the mean-residual choice the differences are small and go both ways | Synthetic only. |
| Exact multi-step planner with a node cap (`SCIENTIA-X-BENCH-002`) | `SOFTWARE_VERIFIED` | `scientia_x/core.py` (`plan_adaptive_experiments`) | `test_scientia_x_adaptive.py` | One constructed four-hypothesis example | Exponential in depth; returns `UNRESOLVED_SEARCH_BUDGET` at the cap. |
| Dirichlet uncertainty over categorical likelihoods (`SCIENTIA-X-BENCH-003`) | `SOFTWARE_VERIFIED` | `scientia_x/uncertainty.py` | `test_scientia_x_uncertainty.py` | One constructed example | Concentrations are supplied by the caller; nothing calibrates them. |
| Hypothesis lineage and unverified equivalence claims | `SOFTWARE_VERIFIED` | `scientia_x/lineage.py` | `test_scientia_x.py`, `test_scientia_x_verification.py` | | A matching digest is not a proof of equivalence. |
| Exact polynomial equivalence checker | `SOFTWARE_VERIFIED` | `scientia_x/verification.py` | `test_scientia_x_verification.py` | | Rational polynomials with integer constants only; anything else is `UNRESOLVED`. |
| Three proposers under a static work budget (`SCIENTIA-X-PROP-BENCH-001`) | `BENCHMARKED_EXPLORATORY` | `scientia_x/proposers.py`, `proposer_benchmark.py` | `test_scientia_x_proposers.py` | 18 synthetic tasks: enumeration 12, random 10, evolutionary 8 forward-test passes | The budget lets enumeration reach every 3-node target and no 5-node target, which fixes its score. Six equation families. |
| Proposal memory and validation receipts | `SOFTWARE_VERIFIED` | `scientia_x/memory.py` | `test_scientia_x_memory.py` | | Not a cross-domain learning system. |
| Thompson allocation of compute among proposers, simulated rewards (`SCIENTIA-X-ALLOC-001`) | `BENCHMARKED_EXPLORATORY` | `scientia_x/allocation.py`, `allocation_benchmark.py` | `test_scientia_x_allocation.py` | Gains of about 7 to 8 discoveries in 120 where one arm is clearly best | Rewards are simulated coin flips with fixed rates. |
| The same with the real proposers (`SCIENTIA-X-ALLOC-REAL-001`) | `INCONCLUSIVE` | `scientia_x/real_allocation_benchmark.py` | `test_scientia_x_real_allocation.py` | 11 against 8 passes in 144 paired tasks; interval includes zero | The 500-unit cap keeps enumeration from reaching the targets. Fixed equal allocation stays the default. |
| Resumable evolutionary search (`SCIENTIA-X-EVO-RESUME-001`) | `SOFTWARE_VERIFIED` | `scientia_x/proposers.py` | `test_scientia_x_evolutionary_checkpoint.py` | 18 of 18 tasks: split run equals single run | The checkpoint digest shows accidental change, not deliberate change. |
| Continuous and censored Gaussian inference with particles (`SCIENTIA-X-CONT-001`) | `SOFTWARE_VERIFIED` | `scientia_x/continuous.py` | `test_scientia_x_continuous.py` | Six software checks pass on one two-hypothesis example | Scalar Gaussian only. No calibration on measured data. |
| Particle rejuvenation (`SCIENTIA-X-CONT-002`) | `SOFTWARE_VERIFIED` as software | `scientia_x/continuous.py` (`rejuvenate`) | same file | Eight software checks pass | Accuracy against a reference posterior has not been registered or shown. |

## Quantum adapters

| Component | State | Code | Tests | Limits |
|---|---|---|---|---|
| QPhase bounded search with proof-gated equivalence | `SOFTWARE_VERIFIED` for its stated gate language | `src/qphase_*.py`, `src/voc_qphase.py` | `src/test_qphase*.py` | Not a compiler, no optimality claim. The referee still counts a global phase as a difference (Phase 8). |
| QEC-X algebra, decoding and repeated-round circuits | `SOFTWARE_VERIFIED` | `src/qec_x*.py` | `src/test_qec_x*.py` | Simulated noise on small codes. No threshold, scaling or hardware claim. |
| Exact categorical fault model | `SOFTWARE_VERIFIED` | `src/qec_x_categorical.py` | `src/test_qec_x_categorical.py` | One code size. |
| Constructive subsystem-code search and gauge circuits | `SOFTWARE_VERIFIED` | `src/constructive_qec*.py`, `src/qec_candidate_circuit_eval.py` | `src/test_constructive_qec*.py`, `src/test_qec_candidate_circuit_eval.py` | Bounded searches. The puncture search reproduces a listed code and is labelled not novel. No advantage at equal qubit count. |

## Scientific adapters

Nine families are described in the README. Each has tests on data generated
from a planted model, and the fitting adapters carry the term-support rule of
7 December. None has passed a test on measured data that it had not seen,
with an independent comparator. Their state is `BENCHMARKED_EXPLORATORY`.
Phase 7 of the specification lists what each needs first.

## NNPS program search

The study record, with each study's registration and result, is in
`README.md` and `docs/project_log.md`; it has not been re-audited for this
register. The rows here are the items the specification schedules.

| Item | State | Where |
|---|---|---|
| Search contract (`SearchBudget`, `SearchResult`, `StateGuide`, `SearchEngine`) and `LineSearchEngine` | `SOFTWARE_VERIFIED` (Phase 1) | `src/nnps/search.py`; `src/test_nnps_search.py`, 16 tests at the gate (17 since), 17 mutations each noticed; executes the candidates of studies 11, 16 and 20 exactly; [nnps_search.md](nnps_search.md) |
| State-aware search (`distsearch.py`, `genrel.py`) selectable through `nnps.System` | `SOFTWARE_VERIFIED` (Phase 1) | `Config(state_model="hand" / "generated")`, `DeepCoderDomain.state_guide`; reproduces study 22's 450 recorded development results for each of its three arms (`results/phase1/reproduce_study22_dev.txt`) |
| State-aware search beats the package's earlier search on fresh tasks at equal CPU time (Phase 1 gate, study 32) | `CONFIRMATORY_PASS` | [results_study32.md](results_study32.md): 1,350 fresh tasks, 1 s of CPU each; right 77.0% against 57.2%; +2.2 / +32.2 / +25.1 points on 3- / 4- / 5-line tasks, all intervals above 0; the generated relations, the ablation and the blind arm passed too. One generator and vocabulary; inside the Python search only; not replicated on another task source |
| The hand state model as the package's default for DeepCoder-style tasks (study 33: replication of study 32's Q1 on another group's tasks, the ExeDec benchmark) | `FAILED`: the default stays `"off"` | [results_study33.md](results_study33.md): 6,000 tasks, 1 s of CPU each; right 51.9% against 43.4% (+8.6 points, +7.6 to +9.6), ahead on 3- to 5-line tasks and in all six files, but -5.1 points (-6.5 to -3.7) on 2-line tasks, past the registered margin of -3: with 3 examples it picks programs that fit but are wrong more often. The tasks were not fresh (study 24 used them). Hand training now peaks at 1.1 to 1.2 GB ([`results/phase1/state_model_memory.txt`](../results/phase1/state_model_memory.txt)) |
| Rest of Phase 1: standard feature contract, remaining-cost scorer, cheaper scoring of selected states, guide heads per depth, bottom-up interface, meet in the middle, shortest-program curriculum, strategies A to D | `PLANNED` (Phase 1, after the gate) | [nnps_search.md](nnps_search.md), "Not done yet" |
| Compiled engine behind a stable Python interface | `PLANNED` (Phase 2) | `src/xe.c` is the current engine |
| Computed arguments, reachability benchmark, fit ranking, active examples | `PLANNED` (Phase 3) | |
| Budget-matched self-improvement loop | `PLANNED` (Phase 4) | Feature generation, guide retraining and library growth exist as measured components |
| Context mixer on ARM, drift, signal vocabulary | `PLANNED` (Phase 5) | `src/ctxmix.c` |
| Calibration records, resource vectors, verifier registry, closed-loop runner | `PLANNED` (Phase 6) | |
| Adapter validation on measured data | `PLANNED` (Phase 7) | |
| QPhase global phase, cost profiles; QEC-X preparation, readout, second size | `PLANNED` (Phase 8) | |
| External proposer under isolation | `PLANNED` (Phase 9) | |
| Packaging, licence, manifests | `PLANNED` (Phase 10) | No licence has been chosen |


## Deferred extension: SEMANTIA-X

Owner sequencing decision (12 December 2026): [SEMANTIA-X](semantia-x-roadmap.md), the proposed non-neural semantic understanding and evidence-grounded world-knowledge subsystem, is `PLANNED` / deferred. All SEM-01–SEM-12 milestones remain unimplemented. Finish and review the existing NNPS / SCIENTIA-X / AXIOM-X² programme and its declared validation gates first; the next active increment remains RESIDUAL-ABLATION-015C3B. Do not start semantic implementation without an explicit owner release of the sequencing gate. This addition changes no existing acceptance criteria, verifier contracts, production defaults or prior research status.
