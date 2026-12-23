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

Last revised 22 December 2026: the UMSD skeleton miner, the Phase 1 and 2 software and studies, and the finite-model finder, in their own section. Before that, 19 December 2026: study 35 ([`results_study35.md`](results_study35.md)) and study 34 ([`results_study34.md`](results_study34.md)), each in its own section. Before that, 14 December 2026: rows for the work added after Phase 1. Before that, 9 December 2026, with the repair recorded in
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

## Work added after Phase 1 (10 to 13 December 2026)

Rows added on 14 December 2026, after a review of stage at `cfc0af8`. The states come from each component's own
documents, tests and CI results; the experiments were not rerun one by one, except RDTE IV's benchmark, which
reproduced its documented numbers exactly on this machine. None of this work is a phase of the specification; it
sits beside it.

| Item | State | Code | Tests | Evidence | Limits |
|---|---|---|---|---|---|
| UMSD exact structure gates: dynamical equivalence under a supplied linear map (STRUCT-003), semantic envelope (STRUCT-005), exact polyhedral domain equivalence with rational counterexamples (STRUCT-006, -009), Farkas certificates and bounded multiplier search (STRUCT-007, -008), rational-growth budgets | `SOFTWARE_VERIFIED` | `src/umsd/` (`system_equivalence.py`, `semantic_envelope.py`, `polyhedral_equivalence.py`, `farkas_*.py`, `constraint_preservation.py`, `rational_budget.py`, and others) | `src/test_umsd_*.py` in the core workflow | `docs/umsd_*_v0.1.md`, [UMSD research charter](umsd_research_charter.md) | Checks maps and declarations that the caller supplies, in exact rational arithmetic within budgets. No discovery and no cross-domain transfer is shown |
| UMSD frozen cross-domain controls v1 | `SOFTWARE_VERIFIED` | `src/fixtures/umsd_frozen_cross_domain_v1.json` | `src/test_umsd_frozen_cross_domain_fixtures.py` | [fixture note](umsd_frozen_cross_domain_fixtures_v1.md), [delegated review](reviews/umsd_frozen_cross_domain_v1_delegated_review_2026-12-11.md), [AI adversarial review](reviews/umsd_frozen_cross_domain_v1_ai_review_2026-12-11.md) | Synthetic controls only. Reviewed by an AI at the owner's request, not by a human (`human_review: false`). Not transfer evidence |
| UMSD-GEN-001 representation and verification: candidate schema v1.1, JSON-to-Lean importer, Lean reference verifier and field-dependency audits, bounded finite-model search, Lean countermodel certificates, multi-symbol observations and terms | `SOFTWARE_VERIFIED` | `src/umsd/generative_schema.py`, `lean_import.py`, `finite_models.py`, `lean_finite_certificate.py`, `lean_finite_model_certificate.py`, `multisymbol_*.py`; `formal/umsd-lean/` | `src/test_umsd_generative_schema.py`, `test_umsd_lean_importer.py`, `test_umsd_finite_models.py`, `test_umsd_finite_certificate.py`, `test_umsd_finite_model_certificate.py`, `test_umsd_multisymbol_*.py`, `test_umsd_hidden001_pipeline.py`; the UMSD Lean workflow | [UMSD-GEN-001](umsd_generative_structure_discovery.md) and the `docs/umsd_gen_*_v1.md` notes | A bounded one-sorted algebra language with hand-authored reference controls. By its own account not a discovery engine. UMSD-GEN-HIDDEN-001 is a design draft |
| UMSD-GEN-AXIOM-PROP-001: bounded symbolic axiom proposers v0.1 | `BENCHMARKED_EXPLORATORY` | `src/umsd/axiom_proposers.py`; `src/fixtures/umsd_gen_axiom_observations_v1.json` | `src/test_umsd_axiom_proposers.py` | [preregistration](prereg_umsd_gen_axiom_proposer_001.md), [v0.1 note](umsd_gen_axiom_proposers_v0.1.md), [post-hoc follow-up](umsd_gen_axiom_proposer_followup_001.md) | Its own status: exploratory. A false identity, (x·x)(y·y) = (y·y)(x·x), survived the held-out controls. Outputs are conjectures only |
| UMSD-GEN-AXIOM-PROP-002: semigroup-diversity control v0.2 | `CONFIRMATORY_PASS` on its preregistered finite controls | same proposers; `src/fixtures/umsd_gen_axiom_observations_v2.json` | `src/test_umsd_axiom_proposers.py` | [preregistration](prereg_umsd_gen_axiom_proposer_002.md), [results](results_umsd_gen_axiom_proposer_002.md) | Known finite algebras chosen by the designers, with the same algorithms and budgets as v0.1. Conjectures only; no novelty claim |
| AXIOM-X native runtime (Rust, no dependencies) and its Python bridges | `SOFTWARE_VERIFIED` | `axiom_x/`; `src/scientia_x/axiom_*.py` | `cargo test` (35 tests) and `src/test_axiom_x_*.py` in the AXIOM-X workflow, on pull requests and, from 14 December, on pushes to stage | [AXIOM-X README](../axiom_x/README.md) | A bounded integer and rational IR. Transformations are proposals and are never substituted silently |
| ODE-X experiments 002 to 014 (AXIOM-X) | `BENCHMARKED_EXPLORATORY` | `src/scientia_x/axiom_*_benchmark.py` and their modules | AXIOM-X workflow | `axiom_x/ODE_X_*.md` | Development studies by their own account; several record negative results (for example 009 and 010). No novelty or superiority claim |
| SCIENTIA-X discovery and transfer extensions: sparse discovery, discovery portfolio, blind discovery trials, grammar composition, ranking self-improvement, operation memory and transfer, operator learning and inverse evolution with Lean identity checks | `SOFTWARE_VERIFIED`; its benchmarks `BENCHMARKED_EXPLORATORY` | `src/scientia_x/` (`_sparse.py`, `portfolio.py`, `discovery.py`, `_composition.py`, `_ranking.py`, `operation_memory.py`, `operator_learning.py`, `lean_operator.py`, `inverse_evolution.py`, and others) | the sparse and scientific discovery workflow (its Lean-dependent tests need Lean 4) | [discovery examples](discovery_examples.md), [representation evolution](representation_evolution.md) | Synthetic and public benchmark tasks with replayable digests. Not general scientific discovery |
| RDTE I to III: representation discovery, recovery procedures, integer recovery operators | `BENCHMARKED_EXPLORATORY` | `src/scientia_x/rdte.py`, `_rdte_arithmetic.py`, `_rdte_tensor.py` | `src/test_scientia_x_rdte*.py` | [RDTE](rdte.md), [RDTE II](rdte_ii.md), [RDTE III](rdte_iii.md) | Bounded synthetic tasks. RDTE I states that it shows no general speedup and nothing on noisy data |
| RDTE IV: hidden structure in published measurements (Takahashi et al. 2026; Zenodo record 15114443, CC-BY 4.0, with attribution in `data/rdte_iv/`) | `BENCHMARKED_EXPLORATORY` | `src/scientia_x/hidden_structure.py`, `latent_geometry.py`, `witness_data.py`, `witness_models.py` | `src/test_scientia_x_hidden_structure.py`, `test_scientia_x_latent_geometry.py`, `test_scientia_x_transition_challenges.py`, `test_scientia_x_witness_data.py` | [RDTE IV](rdte_iv.md); `scripts/bench_rdte_iv.py` reproduced its tables exactly on 14 December | Retrospective, on one published data set. Interpolation is the best point predictor; the competing response models are phenomenological. Not a replication |
| VTX pilot and VTX-II | `BENCHMARKED_EXPLORATORY` | `src/scientia_x/vtx.py`, `vtx_alternatives.py`, `_vtx_physics.py` | `src/test_scientia_x_vtx*.py`; one test needs an external APEDP checkout and runs on stage only once the APEDP workflow of pull request #41 is merged | [VTX pilot](vtx_pilot.md), [VTX-II](vtx_ii.md) | Bounded pilots on published figures, with documented controls. No new measurement |
| Geometric and residual reasoning for the program search: partner projection for the 64-bit domain, residual search and ablations, cost profiles, resource-limited worker runners | `SOFTWARE_VERIFIED`; its benchmarks `BENCHMARKED_EXPLORATORY` | `src/xe.c` (`DOM_PARTNER_PROJECTION`, defined by `src/dom_b64.h` only), `src/scientia_x/residual*.py` and planners, `physical_fused.py`, `metered_fused.py` | 28 test files in the geometric and residual reasoning workflow | [geometric reasoning](geometric-reasoning.md) | The engine change is confined to the 64-bit domain: `check_engine.py` found 360 of 360 searches identical for the existing domains (14 December). The worker runners now report output that reached the file-size limit as `FILE_LIMIT`; before 14 December that outcome depended on the platform |

## Study 34 (19 December 2026)

Three claims the owner chose to pursue at once ([registration](prereg_study34.md), [results](results_study34.md)).

| Item | State | Code | Tests | Evidence | Limits |
|---|---|---|---|---|---|
| Answers that come with proofs: superopt.py's loop on seeded tasks that hide a 1- to 3-line 64-bit program behind MBA rewrites | `CONFIRMATORY_PASS` | `src/run34.py`, `src/mba_tasks.py`, `src/superopt.py` | `src/test_run34.py`, `src/test_mba_tasks.py` | Q1 60 of 60 within the hidden program's lines (bar 54); 120 of 120 proofs reproduced; smaller than clang -O2's output on 26 of 60, larger on none | synthetic tasks, at most three lines, easy for the search; MUL left out; one compiler; no language model tested |
| Cost per right answer against Nemotron 3 Ultra | `BENCHMARKED_EXPLORATORY` | `scripts/study34_parts13.py` | | engine $0.0005 per right answer, model $0.0029 to $0.0125; right on 143 against 249 | study 31's tasks, already used; list prices |
| Routing hybrid: the engine answers when a fixed rule trusts it, otherwise the model | `BENCHMARKED_EXPLORATORY` | `scripts/study34_parts13.py` | | no rule beats the model alone (best 72.5% against 76.1%); ceiling 80.1% | same tasks; rules fixed before computing |
| Proposer run: the model writes programs, the restricted runner checks them, the engine repairs with their constants | `SOFTWARE_VERIFIED` | `src/llm_repair34.py`, `scripts/llm34/run_propose_repair.py` | `src/test_llm_repair34.py` (fake model) | not run: it spends the owner's credits | needs a fresh task set and the owner's approval |

## Study 35 (19 December 2026)

Study 34's proposer run, run with the owner's approval on tasks people wrote, with the changes its registration lists
([registration](prereg_study35.md), [results](results_study35.md)).

| Item | State | Code | Tests | Evidence | Limits |
|---|---|---|---|---|---|
| Hybrid (Nemotron 3 Ultra writes programs, the restricted runner checks them, the engine repairs) against the model's first program (P1) and against the model with the same check (P2), on BUSTLE's 38 and SyGuS's 89 string tasks | `INCONCLUSIVE` | `src/propose35.py`, `scripts/llm35/run35.py`, `src/analyze35.py` | `src/test_propose35.py` (fake model and HTTP), `src/test_analyze35.py` | P1 4 to 0 (p 0.125), P2 0 to 0; the hybrid and the model with the check right on 127 of 127, the first program on 123, the engine alone on 96; every checked answer right | the repair was never needed, so it is untested; public tasks the model may have seen; one model, one run |
| The engine first, the model only where the engine has no checked program within a budget | `BENCHMARKED_EXPLORATORY` | `results/study35/exploratory_routing.json` | | at 1 to 10 CPU seconds, 127 of 127 right with 34% to 47% of the model's tokens; at 30 s, 125 | budgets chosen after the run; waiting time not priced; list prices |

## UMSD skeleton miner and its follow-on phases (22 December 2026)

| Item | State | Code | Tests | Evidence | Limits |
|---|---|---|---|---|---|
| Skeleton canonical form v1.1, Python reference | `SOFTWARE_VERIFIED` | `src/skeleton_canon.py` | `src/test_skeleton_canon.py` (T-BS1 to T-BS10, worked examples, parser, divergence set) | `docs/umsd_skeleton_canonical_form_v1.1.md` | Exhaustive over S_n, so n ≤ 8; larger systems are refused. |
| Independent Rust implementation and T-BS4 | `SOFTWARE_VERIFIED` | psalmprax/axiom-gtc `rust/skeleton_canon` (commit `33052ba`, pull request 3 into stage) | 54 crate tests; `scripts/umsd_skeleton/differential_fuzz.py` | `results/umsd_skeleton_miner_001/fuzz_full_report.json`: 1,002,000 cases, 0 divergences; three batch-encoding divergences found earlier and resolved for Rust (`src/fixtures/umsd_skeleton_divergences_v1.json`) | Written by an AI agent from the specification alone: weaker independence than a second human author. Built and tested here with Rust 1.97 only: GitHub Actions could not start any job on 22 December 2026 (the account is locked over billing), so no Rust 1.85.1 build has run. |
| Phase 0 miner (gates, store, lift, replay, transfer, null model) | `SOFTWARE_VERIFIED` | `src/skeleton_mine.py`, `src/skeleton_store.py` | `src/test_skeleton_mine.py` | | Exact identity up to permutation and one global scale only. Replay checks both directions since the post-run review (the registered run checked only member to canonical form); transfers count only results carried to another member. |
| UMSD-SKEL-MINER-001 (Phase 0 study) | `FAILED` (O5); O1 to O4 passed | `scripts/umsd_skeleton/run_001.py` | | `docs/results_umsd_skeleton_miner_001.md`; `results/umsd_skeleton_miner_001/` | The null margin failed (fixture rate 1/24, null rate 43/240) and the registered stop rule ended Phase 0's iteration. Planted recovery tests the machinery, not discovery. |
| Phase 1: holdout orchestrator, L2 (Z3), H2 ledger, scoring, regression fixture | `SOFTWARE_VERIFIED` | `src/holdout_tiers.py`, `src/vendor/experiment_ledger.py` | `src/test_holdout_tiers.py`, `src/test_vendor_ledger.py` | `docs/umsd_holdout_tiers_v1.md` | Used by UMSD-HOLDOUT-001 below. Witnesses count only once Lean has checked their certificates (CI). An independent review on 22 December found eight faults that would have spoiled a study (reusable holdouts, size 3 skipped, and others); fixed, see the specification's amendment 1. |
| Phase 1: C generator, levels L1 and L3 | `SOFTWARE_VERIFIED` locally (CI blocked) | `src/adversary_gen/` | its `make test`: 1,024 checks pass under gcc and clang, end-to-end runs re-checked by an independent checker in the same folder; `src/test_holdout_tiers.py` runs it through the orchestrator | `docs/umsd_adversary_generator_interface_v1.md`; `src/adversary_gen/README.md` | Written by a fresh AI agent from the two specifications alone. L1's class counts follow Burnside's lemma (3,330 binary operations at n = 3). L3 rarely reaches groups: in 10,000 restarts at sizes 5 and 6 it found 7 groups, all abelian, so the smallest non-abelian group is out of its reach. The umsd-lean job certifies its L1 witness for the regression fixture with Lean. |
| Phase 2: definition discovery by compression and the Lean definition path | `SOFTWARE_VERIFIED` on a development corpus | `src/definition_mdl.py`, `src/definition_transfer.py`, `src/umsd/lean_import.py` (definition path), `formal/umsd-lean/scripts/check_definition_axioms.py` | `src/test_definition_mdl.py`; the umsd-lean CI job builds the definitions and audits `#print axioms` | `docs/umsd_definition_discovery_v0.1.md` | Used by UMSD-DEFINITIONS-001 below. Reviewed and corrected on 22 December (amendment 1). Finite-model consequence counts stand in for derivability. |
| Proposer version 0.3: version 0.2 with the adversary in its loop; reader for the Equational Theories Project's laws | `SOFTWARE_VERIFIED` | `src/umsd/axiom_proposer_v3.py`, `src/etp_laws.py` | `src/test_axiom_proposer_v3.py` | `docs/umsd_holdout_tiers_v1.md` | An admission is a survival at a stated budget, never a proof, and level 2's budget is wall-clock time, so a busy machine can admit more. The project's data are not in this repository. |
| UMSD-HOLDOUT-001 (Phase 1 study) | `CONFIRMATORY_PASS` (P1 to P3) | `scripts/umsd_holdout/` | `src/test_umsd_studies.py` | [results](results_umsd_holdout_001.md), [registration](prereg_umsd_holdout_001.md); `results/umsd_holdout_001/` | 0 of 60 true implications and 200 of 200 random false ones refuted, 50 of 60 hard false ones (95% interval 71.5% to 91.7%), every witness certified by Lean. P2 and P3 are close to machinery checks. Public truth: a benchmark, not a discovery. Nothing above size 6 is searched, and level 2 missed one countermodel of size 4; 80% of what version 0.3 admits is outside the table and unscored. |
| UMSD-DEFINITIONS-001 (Phase 2 study) | `FAILED` (Q2, Q3); Q1 passed | `scripts/umsd_definitions/` | `src/test_umsd_studies.py` | [results](results_umsd_definitions_001.md), [registration](prereg_umsd_definitions_001.md); `results/umsd_definitions_001/` | Compression finds mostly bracketings, and its saving on real laws is within what random laws of the same shape give (52/201 = 0.259). All 200 random sets pass Q1, so passing it says nothing. |
| Finite-model finder beyond size 6: one-hot Z3 search, C search with an assumed automorphism, compact Lean certificate | `SOFTWARE_VERIFIED` | `src/magma_finder.py`, `src/symsearch/` | `src/test_magma_finder.py` (both searches against brute force) | [description](magma_finder.md); `results/magma_finder_dev/` | Exploratory development results only: 40 of 40 fresh hard pairs against 36 for the old levels. Not yet wired into the holdout tiers. |
| MAGMA-FINDER-001: five known hard models, no size given | `FAILED` (4 of 5; all 5 needed) | `scripts/magma_finder/blind_001.py` | `src/test_umsd_studies.py` | [results](results_magma_finder_001.md), [registration](prereg_magma_finder_001.md); `results/magma_finder_001/` | Found the models of size 7, 17, 17 and 17, each accepted by Lean; missed E12820 (26 on record). Public models: parity at best. One redesign and one second attempt remain under the stop rule. |
| MAGMA-COMPARE-001: the finder against Mace4 and Vampire on 80 development laws, 45 s each | `CONFIRMATORY_PASS` (go on with the finder) | `scripts/magma_finder/compare_001.py` | `src/test_umsd_studies.py` | [results](results_magma_compare_001.md), [registration](prereg_magma_compare_001.md); `results/magma_compare_001/` | 71 laws against Vampire's 69 and Mace4's 61; neither rival solved one that ours missed. The lead over Vampire (2 to 0) is not evidence of a difference. Rivals at default settings. No sign in this sample that weak symmetry is the finder's gap. |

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

## RDTE V / RME active research register

See [progress and validation register](rdte_rme_progress.md) and [ordered TODO and acceptance gates](rdte_rme_todo.md) for the PR #41 research track. These documents distinguish bounded software validation from scientific claims and do not alter the repository-wide phase specification.

## Consolidated project handover

See [project status and remaining work](project_status_and_remaining_work.md) for the dated cross-project inventory of validated, candidate, outstanding and deferred work, original phases, research gate IDs and immediate sequence. The detailed registers and independent acceptance criteria remain authoritative.
