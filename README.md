# NNPS: non-neural program search and cross-science discovery

Question: can a non-neural "intuition" guide program search as well as a neural network, and does a
self-improvement loop built on it compound?

Status: a research platform with a measured program-search foundation and nine experimental scientific model adapters: scalar polynomial equations, general polynomial dynamics, mass-action reaction networks, generalized Lotka–Volterra population dynamics, graph-derived molecular reaction hypotheses, spectrum-first fragment/neutral-loss discovery, bounded single-step reactant-only product-graph generation constrained by MS/MS, multi-step reactant-only reaction-pathway discovery, and periodic-structure materials property discovery.
The long-term mission is scientific discovery across mathematics, physics, chemistry, materials,
biology, earth science, engineering, and other fields—not quantum computing alone. Domain-specific
scientific claims require their own data, independent validation, forward tests, and replication.

**SCIENTIA-X (independent package):** competing hypotheses, Bayesian updates, expected-information-gain experiment selection, a hash-chained evidence ledger, and independent non-neural symbolic/random/evolutionary proposers, an exact rational-polynomial equivalence checker, and context-scoped validation-driven adaptive compute allocation with append-only, configuration-bound decision logging and restart/replay, plus problem-bound evolutionary search checkpoints that preserve RNG, population, evaluated candidates and pending tranche work, and continuous/censored Gaussian likelihood inference with correlated mean/noise particles and exact ledger replay. Its initial continuous/censored software benchmark passed in CI; see [docs/results_scientia_x_continuous_001.md](docs/results_scientia_x_continuous_001.md) for the numerical results and limits. Its actual-proposer allocation protocol is specified in [docs/prereg_scientia_x_real_allocation_001.md](docs/prereg_scientia_x_real_allocation_001.md). Its first measured comparison is reported in [docs/results_scientia_x_real_allocation_001.md](docs/results_scientia_x_real_allocation_001.md); the result is inconclusive on superiority and fixed equal allocation remains the default. Its matched static-work proposer protocol is specified in [docs/prereg_scientia_x_proposers_001.md](docs/prereg_scientia_x_proposers_001.md) and reported in [docs/results_scientia_x_proposers_001.md](docs/results_scientia_x_proposers_001.md); it is a synthetic benchmark, not a real-world discovery claim. The adaptive-allocation protocol is specified in [docs/prereg_scientia_x_allocation_001.md](docs/prereg_scientia_x_allocation_001.md) and its refreshed results are in [docs/results_scientia_x_allocation_001.md](docs/results_scientia_x_allocation_001.md); its synthetic policy benchmark does not establish real-world scientific benefit.

The thirty-five pre-registered studies below remain the empirical research record; they are not
evidence that every intended scientific domain is already implemented or validated. Every study
fixed its pass/fail criteria before running on fresh seeds, except that study 33 reused study 24's
benchmark tasks (with fresh training seeds) and study 35 reused study 30's (new to the language model,
not to the engine), as their registrations state; every reported program solution was re-executed. The last of these studies ran on 19 December 2026.

**Licence:** none. The repository is public to read, but no licence is granted, so all rights are
reserved: beyond what GitHub's terms allow for public repositories (viewing and forking on GitHub), its
code, documents and results may not be used, copied, modified or redistributed without the owner's
permission.

**Extended chemistry and materials interfaces:** NNPS includes RDKit-backed molecular I/O, isotope-aware MS/MS, bounded multi-step pathway search, a held-out-calibrated harmonic-RRKM CID model with competing/sequential fragmentation kinetics, and an ASE NEB → dimer refinement → finite-difference Hessian transition-state workflow. Materials support includes CIF/POSCAR parsing, expanded physical descriptors and a provenance-preserving ASE calculator bridge. These are experimental capabilities; real instrument calibrations, blind MS/MS datasets and configured quantum-chemistry engines are still required for empirical validation.

**Cross-science architecture:** [Scientific discovery platform](docs/scientific-platform.md) describes
the shared proposal, resource-governance, independent-adjudication, stability, frozen-forward-test,
and replication contract. The QPhase backend is one domain-specific user of that architecture. Its resource-constrained ensemble defaults to at most 61 allocated qubits, supports multiple gate/depth objectives and optional coupling-map routing estimates, and explicitly distinguishes equivalence proofs from optimality claims.

**Start here**

- [Implementation and validation specification](docs/implementation_and_validation_spec.md): the plan the work now follows, in eleven phases, each with a gate. [Implementation status](docs/implementation_status.md) says what each component has and has not shown.
- [SCIENTIA-X](docs/scientia-x.md): an independent hypothesis archive, information-gain experiment selection, and durable evidence ledger. Initial implementation only; this is not yet a complete scientific discovery platform.
- [Check of pull request head 242bc30](docs/check_242bc30.md): why reopening a continuous-inference ledger failed, the repair, and what it costs (Phase 0 of the specification).
- [Scientific discovery platform](docs/scientific-platform.md): cross-science mission, adapter architecture, evidence rules, and implementation boundaries.
- [UMSD skeleton miner, Phase 0 (22 December 2026)](docs/results_umsd_skeleton_miner_001.md): an exact skeleton miner (canonical form under variable permutation and one global scale, with dimension, non-triviality, provenance and diversity gates). Registered study UMSD-SKEL-MINER-001: bit-stability, planted recovery and both controls pass; the null margin fails (2 of 48 drawn fixtures share a skeleton against 86 of 480 random systems), so the registered stop rule ended Phase 0's iteration. Specifications: [canonical form v1.1](docs/umsd_skeleton_canonical_form_v1.1.md), [miner v0.1](docs/umsd_skeleton_miner_v0.1.md); [registration](docs/prereg_umsd_skeleton_miner_001.md) and [amendment 1](docs/prereg_umsd_skeleton_miner_001_amendment.md); the owner's original texts in [docs/umsd_phase012_original_specs_2026-12-22.md](docs/umsd_phase012_original_specs_2026-12-22.md). The canonical form has an independent Rust implementation in psalmprax/axiom-gtc (`rust/skeleton_canon`), written by a fresh AI agent from the specification alone and checked against the Python reference on 1,002,000 generated systems with no divergence.
- [UMSD standing adversarial holdout v1](docs/umsd_holdout_tiers_v1.md) (Phase 1) and the [C generator's interface](docs/umsd_adversary_generator_interface_v1.md): the holdout tiers, the three-level countermodel generator (L2 in `src/holdout_tiers.py` with Z3), load-bearing antecedents, Lean certification, the H2 burn ledger (science's experiment ledger vendored in `src/vendor/`) and the scoring rule. Registered study [UMSD-HOLDOUT-001](docs/results_umsd_holdout_001.md) (22 December 2026): no true implication refuted (0 of 60), 200 of 200 random false ones and 50 of 60 hard false ones refuted, every countermodel certified by Lean; a benchmark on public truth, with nothing searched above size 6.
- [Finite models beyond size 6](docs/magma_finder.md) (22 December 2026): a new countermodel search with budgets in steps and compact Lean certificates. On development laws it refutes 40 of 40 hard false implications where the older levels refute 36. Registered test [MAGMA-FINDER-001](docs/results_magma_finder_001.md) **failed**: four of five known hard models found without being told a size (7, 17, 17 and 17 elements), the fifth (26) missed. On 80 development laws it solves 71, against 69 for Vampire and 61 for Mace4 at default settings ([MAGMA-COMPARE-001](docs/results_magma_compare_001.md)).
- [UMSD definition discovery by compression v0.1](docs/umsd_definition_discovery_v0.1.md) (Phase 2): anti-unification, two frozen cost models, gates G1 to G7, transfer to disjoint corpora (`src/definition_mdl.py`, `src/definition_transfer.py`) and a Lean definition path with a `#print axioms` audit. Registered study [UMSD-DEFINITIONS-001](docs/results_umsd_definitions_001.md) (22 December 2026) **failed**: compression finds mostly bracketings, and its saving on real laws is within what random laws of the same shape give (p = 0.26).
- [UMSD research charter](docs/umsd_research_charter.md): the cross-domain mathematical-structure objective, proposed architecture, evidence ladder, falsification rules and staged roadmap.
- [UMSD generative structure discovery](docs/umsd_generative_structure_discovery.md): definition-first discovery research programme; its bounded candidate-representation v1.1, Lean reference controls and finite-model counterexample search are implemented on this branch, while automated definition discovery, independent proposer benchmarks, prior-art and replication remain future work.
- [UMSD-GEN-HIDDEN-001 design draft](docs/umsd_gen_hidden_definition_001_draft.md): proposed hidden-definition and held-out-consequence pilot for recovering a known group structure from neutral finite operation tables. The strict multi-symbol observation format, separate development training/evaluation artifacts and bounded typed term grammar are implemented; identity proposers, candidate-package discovery and formal equivalence remain future work.
- [UMSD-GEN candidate schema v1.1](docs/umsd_gen_candidate_schema_v1.md): one-sorted algebra candidates with logical negation, strict provenance-aware validation, and semigroup/monoid/group/nontrivial-group reference controls; representation validation, not discovery.
- [UMSD-GEN JSON-to-Lean importer v1](docs/umsd_gen_lean_importer_v1.md): imports the bounded signature and axiom language as Lean structures and consequence propositions; never promotes external proof metadata into a Lean theorem.
- [UMSD-GEN reference verifier controls](docs/umsd_gen_reference_verifier_v1.md): explicit natural-number monoid and integer group models, checked identity-uniqueness and cancellation consequences, and an associative semigroup countermodel without a right identity; reference verification, not discovery.
- [UMSD-GEN direct field-dependency audit](docs/umsd_gen_field_dependency_audit_v1.md): checks direct candidate axiom-field references in the elaborated monoid and group proof terms; not a full transitive dependency or logical-independence proof.
- [UMSD-GEN transitive field-dependency audit v2](docs/umsd_gen_field_dependency_audit_v2.md): expands nested local helper declarations, checks the candidate fields in the proof-dependency closure, and runs fail-closed negative controls; not a proof of logical independence.
- [UMSD-GEN bounded symbolic axiom proposers v0.1](docs/umsd_gen_axiom_proposers_v0.1.md): two algorithmically distinct, bounded identity proposers over finite one-operation algebras, plus a fixed lookup baseline; outputs conjectures only.
- [UMSD-GEN-AXIOM-PROP-002 preregistration](docs/prereg_umsd_gen_axiom_proposer_002.md): a new, separately frozen semigroup-diversity control with noncommuting idempotents and a transformation-monoid holdout; distinct from the original v0.1 run.
- [UMSD-GEN bounded symbolic axiom proposers v0.2](docs/umsd_gen_axiom_proposers_v0.2.md): expanded neutral-ID training/held-out finite algebra corpus for adversarial calibration; same v0.1 algorithms and budgets, conjectures only.
- [UMSD-GEN-AXIOM-PROP-002 results](docs/results_umsd_gen_axiom_proposer_002.md): measured v0.2 outputs, held-out counterexamples, budgets and assurance limits; all current-head CI gates passed.
- [UMSD-GEN-AXIOM-PROP-001 post-hoc adversarial follow-up](docs/umsd_gen_axiom_proposer_followup_001.md): documents a false identity that survived the original finite hold-out set and a separate two-element semigroup countermodel; not part of the preregistered primary analysis.
- [UMSD-GEN-AXIOM-PROP-001 preregistration](docs/prereg_umsd_gen_axiom_proposer_001.md): frozen training/held-out finite algebra controls, search grammar, budgets, outcome rules and limits.
- [UMSD-GEN bounded finite-model search v1.1](docs/umsd_gen_finite_models_v1.md): exhaustive finite operation-table search with negation, nontrivial-group controls, explicit budgets and bounded countermodel verdicts; not a general consistency checker.
- [UMSD-GEN Lean finite countermodel certificates](docs/umsd_gen_finite_certificates_v1.md): returned finite witnesses are instantiated and checked by Lean against every candidate axiom and the falsified consequence; checks a supplied witness, not search exhaustiveness.
- [UMSD v0.1](docs/umsd_v0.1.md): the first exact, degree-bounded polynomial-invariant discovery primitive and its cross-domain validation gates.
- [UMSD structural equivalence](docs/umsd_structural_equivalence_v0.1.md): exact comparison of polynomial invariants under variable permutation and nonzero rational global scaling.
- [UMSD invariant-family comparison](docs/umsd_invariant_families_v0.1.md): exact rational row-space comparison that recognizes equivalent invariant families even when their supplied bases differ.
- [UMSD revised research direction](docs/umsd_revised_research_direction_2026-12-10.md): why the project distinguishes expression, invariant-family, dynamical and scientific-model equivalence before attempting transfer.
- [UMSD system equivalence](docs/umsd_system_equivalence_v0.1.md): exact polynomial-vector-field conjugacy verification under a supplied invertible rational linear map.
- [UMSD transformation search](docs/umsd_transformation_search_v0.1.md): exhaustive bounded search over monomial rational coordinate maps, with every candidate checked by the independent exact verifier.
- [UMSD semantic envelope](docs/umsd_semantic_envelope_v0.1.md): typed SI dimensions, quantity-kind and model-context checks layered on exact dynamical equivalence; it deliberately does not claim physical equivalence.
- [UMSD constraint preservation](docs/umsd_constraint_preservation_v0.1.md): exact, bounded verification that a supplied linear coordinate map preserves explicit affine state constraints.
- [UMSD Farkas domain equivalence](docs/umsd_farkas_preservation_v0.1.md): exact bidirectional rational Farkas-certificate verification for polyhedral domain equivalence under a supplied dynamical map.
- [UMSD bounded Farkas proposer](docs/umsd_farkas_search_v0.1.md): bounded exact support search for Farkas multipliers, with a precomputed Carathéodory search budget and independent verification.
- [UMSD polyhedral equivalence](docs/umsd_polyhedral_equivalence_v0.1.md): exact Fourier–Motzkin set comparison with rational counterexample states and explicit elimination budgets.
- [UMSD frozen cross-domain controls v1](docs/umsd_frozen_cross_domain_fixtures_v1.md): synthetic positive and negative regression controls for dynamics, semantic metadata and state-domain verification; explicitly not empirical transfer evidence.
- [UMSD PDE foundation](docs/umsd_pde_foundation.md): exact differential-polynomial algebra, advection–diffusion and reaction–diffusion representations, and formal/numerical validation gates.
- [UMSD PDE discovery](docs/umsd_pde_discovery_v0.1.md): bounded sparse PDE-RHS proposals using precomputed field jets, train-only fitting, held-out validation and fail-closed identifiability checks.
- [What goes into the final system](docs/final_system.md): every tested component in one of five categories.
- [Project log](docs/project_log.md): the path from the opening question to thirty-five studies.
- [Architecture](docs/architecture.md): the system drawn as a layered network, and where each part
  lives in the code.
- [Prior work](docs/prior_work.md): what was published before, with links.
- [Open questions](docs/open_questions.md): what has not been tested.
- [Study 19 as registered before the data](docs/prereg_study19.md): the context mixer on a public
  benchmark (enwik8); the results are in the write-up below.
- [Study 20 as registered before the data](docs/prereg_study20.md): a state model inside the search.
- [Study 21 as registered before the data](docs/prereg_study21.md): the state model's relations
  generated by the system instead of written by hand.
- [Study 22 as registered before the data](docs/prereg_study22.md): the generated relations in
  compiled code, at the hand-written relations' speed.
- [Study 23 as registered before the data](docs/prereg_study23.md): steps that combine two computed
  results (relations between two variables and the target, a partner look-up, a bundle of fixes).
- [Study 24 as registered before any search on the benchmark](docs/prereg_study24.md): another
  group's tasks (the DeepCoder test problems of the ExeDec repository).
- [Study 25 as registered before any test task existed](docs/prereg_study25.md): a plain enumerator
  that keeps each value once, against the learned search.
- [Study 26 as registered before any test task existed](docs/prereg_study26.md): the same fast search
  with learned guidance and without.
- [Study 27 as registered before any test task existed](docs/prereg_study27.md): the value scorer on
  relations the system makes from the language, and the guide's cost scale.
- [Study 28 as registered before any test task existed](docs/prereg_study28.md): the method in three new
  vocabularies (integer lists with large values, strings, bit-vectors), and one scorer for all of them.
- [Study 29 as registered before any test task existed](docs/prereg_study29.md): the scorer against
  simple learned priors, alternation, pooled scorers on equal terms, and engine fixes.
- [Study 30 as registered before the task files were opened](docs/prereg_study30.md): the scorer on tasks people
  wrote (BUSTLE's 38 and SyGuS's 89 string tasks), and [its amendment](docs/prereg_study30_amendment.md).
- [Outside code reviews, checked claim by claim](docs/review_check.md): what held, what did not,
  the corrections they led to in studies 2, 3, 15, 16 and 17, and what their proposed fixes gave.

![The system drawn as a layered network](docs/architecture.svg)

## Using the integrated system (`src/nnps/`)

Every component that passed its tests is in one package, with one configuration and automatic
switching for the situational parts (docs/final_system.md says why each part is there).

```
cd src
python3 -m nnps plan chain                 # what the system would use here, and why
python3 -m nnps chain --pool 10            # self-improvement loop on pool 10 of the chain language
python3 -m nnps chain --pool 10 --neural   # with the small neural net allowed (trees & neural net)
python3 -m nnps deepcoder --seed 3         # DeepCoder-style language
python3 -m nnps manyops --seed 3 --K 200   # 200 operations, a fifth without training data
python3 -m nnps seq --train DIR --test DIR # learn the text files of one folder, predict those of another (study 18)
python3 test_codec.py                      # the predictor as a compressor: decoded text identical (study 19)
python3 test_nnps.py                       # fast tests
python3 -m nnps.regress chain-trees chain-nn deepcoder manyops seq   # must reproduce the studies exactly
```

Programming by example with the engine of studies 28-29 (`src/xe.c`), from any folder after
`pip install -e .` (a C compiler is needed; the engine is built once into `~/.cache/nnps` or `NNPS_BUILD`):

```python
from nnps import synthesize
r = synthesize("st", [(["john.smith@acme.com"], "JOHN"), (["ann.lee@globex.org"], "ANN")], time_limit=1.0)
print(r["text"])                 # y0 = BEFORE_DOT(x0) / y1 = UPPER(y0)
r["run"](["cy.wu@hooli.io"])     # "CY"; a program that fits the examples can still be wrong elsewhere
```

The engine keeps all its state in groups of fields: static in the default build, or in contexts reached through
thread-local pointers in the reentrant build (`xe.Engine(V, reentrant=True)`, `new_context`, `use_context`), where
searches run in several threads at once (`test_xe.py: test_reentrant`; 0.94-1.17 times the default build's CPU
time on the same work, `results/speed_engine.json`). Bad arguments, running out of memory and an optional cap on
stored values (`xe_set_max_values`) come back as errors in the result instead of ending the process. Cells are
aligned (the type tag is padded). Every change since study 29's test is checked to run the same candidates and
find the same programs (`src/check_engine.py`: 360 of 360 searches identical).

```python
from nnps import System, Config, Situation
s = System(Config(neural_allowed=False))   # defaults = the core of docs/final_system.md
print(s.plan(Situation("manyops", unseen_ops=40, n_ops=200)).explain())
result = s.self_improve(pool_seed=10)      # {"curve": [...], "progs": [...], ...}
model = s.sequence_model("text").fit(list_of_files)   # long-context predictor (study 18)
bits = model.bits(new_file)                # bits per character, everything learned frozen
```

| situation | what the plan picks |
|---|---|
| no neural part allowed (default) | boosted trees on generated features |
| neural part allowed | trees & small neural net, geometric mean |
| `non_neural_ensemble=True` | trees & tensor train |
| DeepCoder-style language | per-line trees (study 16), with the network if allowed |
| DeepCoder-style language, `state_model="hand"` or `"generated"` | the same guide, and a state model trained on the search's own traces (studies 20 and 22), with study 20's engine; +19.8 points right at equal CPU time in study 32; on another group's tasks (study 33) +8.6 points overall but -5.1 on 2-line tasks, so it is off by default |
| operations without training data | description-based guide x matching (tensor train, or neural net if allowed) |
| no training data | matching only; the chain loop always starts this way |
| a stream of text that repeats itself inside documents (code, logs) | context mixer (study 18) |
| a stream of composite tokens (e.g. payments) | context mixer with side contexts; a small recurrent net if a neural part is allowed (it won there) |

Searches on the DeepCoder-style language go through one contract, `nnps.search` (`SearchBudget`, `SearchResult`,
`StateGuide`, `SearchEngine`): limits on candidates, work, CPU or wall time and memory are exact, the state model's
scoring counts in the cost, and every result says why the search stopped ([docs/nnps_search.md](docs/nnps_search.md)):

```python
from nnps import System, Config, SearchBudget
out = System(Config(state_model="hand")).solve_deepcoder(seed=3, budget=SearchBudget(10_000, max_cpu_seconds=1.0))
```

The regression run reproduced, task by task, study 13's loop and study 15's trees & neural net loop
on pool 10, the trees and trees & neural net scale-test runs for seed 3, and study 9's two
200-operation hybrids for seed 3 (see
`logs/regress_*.log`), and after study 16 the default per-line guides on the DeepCoder-style language as
well (`logs/regress16_*.log`). The study scripts (`run*.py`) stay unchanged as the record of each study.

## The thirty-five studies in brief

- **Study 1 (failed).** A Born-machine tensor network in chain form captured 86% / 45% of the neural
  proposer's gain over blind search (pass mark 90%).
- **Study 2 (all hypotheses passed).** The failure was specific to that design. A tensor train that
  reads all the evidence at every step ties the neural net; so do boosted trees and a log-linear
  model. Letting the interpreter carry the program state, and generating features from a small
  grammar, lifts every learner. A non-neural self-improvement loop matches the neural loop.
- **Study 3 (five further directions, fresh seeds).** A language with a loop, variables and
  conditionals does not change the picture. Look-ahead through the interpreter is the largest single
  gain per candidate checked. A neural architecture designed for raw examples learns from raw numbers
  what the hand-made and grammar features provide, which boosted trees cannot do from raw numbers.
  Backward search (in the one design tried) and an SMT solver do not help.
- **Study 4 (the system writes its own features, fresh seeds).** Features generated as tiny programs
  in the system's own language and selected from training data replace the hand-written feature set:
  +0.6, +1.9 and -0.6 points against it in three settings. The formal test came out inconclusive,
  because the third interval (-2.0 to +0.8) touches the -2 margin; nothing failed. Boosted trees on
  these features are level with the raw-number network (+1.0, +1.1, +0.8 points).
- **Study 5 (the loop on features it builds itself; its library as feature programs; fresh pools).**
  The self-improvement loop ends with more tasks solved on features the system builds from its own
  solutions than on my hand-written ones: +38, +18 and +36 of 1,000, in all 15 pools (passed).
  Adding the system's own mined library as feature programs makes the loop compound faster in the
  early rounds (passed), but random 2-3 step compositions give most of that and end level with it.
- **Study 6 (hundreds of operations).** A language of 24, 100 and 200 operations. With training data
  for every operation, all guides stay within about 2 points of each other at 200 operations
  (80-82%), so per-operation trees do not collapse as feared. For operations held out of training,
  scoring operations by a description of their behaviour is what matters: tensor train 75.4%
  against 52.9% for per-operation trees (passed); the neural net with descriptions is 2.9 points
  ahead of the tensor train (failed the like-for-like test).
- **Study 7 (the learned library as actions).** With a learned guide, the library flips from harmful
  (blind search: -77 tasks of 1,000) to helpful on tasks with recurring structure: +32 with the
  tensor train and +23 with trees at the end of the loop, in all five pools (passed). On tasks
  without recurring structure it hurts slightly. Trees beat the tensor train inside the loop (failed).
- **Study 8 (a guide with no training).** Describe the transformation still needed and what each
  operation does in the same features, and rank operations by agreement. With no training at all
  it solves 70% at 200 operations (blind 21%, trained guides 80-82%) and beats trained
  per-operation trees on new operations (+16.6, passed). Started from it, the loop solves 2.7 times
  as many tasks in round 0; the head start is +32 tasks averaged over rounds and fades to +4 by
  round 5 (inconclusive: four of five pools).
- **Study 9 (hybrid guides).** A tensor train trained with id dropout, multiplied by the
  training-free matching guide, is level with the neural net with descriptions at 200 operations:
  +0.7 points with all operations trained and +1.0 on unseen operations (T1 passed). Given the same
  hybrid treatment, the neural net is level again (-0.1, -1.0; intervals include zero). Matching on
  generated features instead of hand-written ones falls 2.8 points short (T2 failed), though it
  still needs neither training nor hand-written features (66.7% against 23.2% blind).
- **Study 10 (everything in one loop).** Built features, the library as actions and as feature
  programs, and matching in round 0. It gets there faster (+24.4 tasks averaged over rounds, all
  five pools) but ends level with the best earlier loop (-1.4 at round 5; T3 failed).
- **Study 11 (scale test: a standard benchmark language).** A DeepCoder-style language with 38
  functions and programs of 3-5 lines. Boosted trees on features the system generates from the
  language itself solve 70.8% of 900 test tasks within 10,000 candidates, against 68.6% for
  DeepCoder's neural architecture trained on the same 30,000 programs (+2.2, -0.2 to +4.7; S11
  passed), and are ahead at 1,000 candidates (+4.3, +1.6 to +7.0). A Tsetlin machine (rules in
  propositional logic, written for this project) solves 55.7%: it learns, but is 15 points behind
  the trees.
- **Study 12 (practice tasks in the loop).** Adding random practice programs sampled from the
  system's own action distribution (DreamCoder-style dreams) to the combined loop lifts its end from
  about 907 to 942 of 1,000, ahead of the best earlier loop in all five pools (+33.8; T3b passed).
  Most of that is compute: the same loop without practice tasks given 600 candidates per task, so
  at least the same executions, ends at 936 (+5.8 for practice tasks, ahead in 3 of 5 pools; T3d
  inconclusive). The ceiling of about 910 in studies 5 and 10 was the search budget, not the method.
- **Study 13 (hybrids of the best parts).** An ensemble of boosted trees and the neural net
  (geometric mean of their predictions) solves 74.4% of the scale test, +3.7 over trees alone
  (+2.0 to +5.3; H1a passed). The all-non-neural ensemble of trees and Tsetlin machine is level with
  the neural net (+1.1; H1b passed) but no better than trees alone. Every winning loop part together
  (library as actions, matching round 0, practice tasks, 600 candidates) ends at 961.8 of 1,000,
  ahead of every other loop in all five pools (H2 passed), including the loop without practice
  tasks given the same executions (942.8, +19.0; H2c passed).
- **Study 14 (quantum-inspired sequence models over programs).** The models of a proposed
  quantum-inspired language model (Kraus/HQMM models with real or complex operators, a mixed-state
  version, a DMRG-trained matrix product state) against Kneser-Ney n-grams, an HMM, a spectral
  automaton and a small recurrent net, scored on held-out solved programs. The 4-gram predicts best
  (3.16 bits per token); the best Kraus model is 0.13-0.19 bits behind; complex beats real only at
  the smallest size; the DMRG-trained MPS is worse than the Kraus model at ten times the
  parameters. Used in the loop, neither as practice-task sampler nor as prior does any model beat
  study 13's loop (mean -3.4 to +1.0).
- **Study 15 (hybrids of the tested solutions).** The trees & neural net ensemble inside the loop
  ends at 965.4 against 961.8 (+3.6, ahead in 2 of 5 pools; inconclusive), trees & tensor train at
  963.4 (+1.6; inconclusive). Combining the 4-gram with a quantum-inspired model (four operators per
  symbol, D=12) predicts programs better than the 4-gram alone (+0.054 bits per token; passed),
  though that model alone loses to the 4-gram (failed), and practice tasks drawn from the
  combination do not help the loop (-2.0; failed). The categorised result is in
  [docs/final_system.md](docs/final_system.md).
- **Study 16 (depth-specific guides, from a Microsoft patent).** On the DeepCoder-style language a
  guide per program line (which function fills line k) solves 73.0% against 70.8% for the guide
  that predicts functions anywhere in the program (+2.2, +0.9 to +3.7; D2 passed), and with the
  network 75.4%, the best result so far; it is now the default there. In the loop, separate guides
  per depth band change nothing (961.8 against 961.8; D1 inconclusive).
- **Study 17 (one real dataset: BankSim card payments).** Rules found by the system's search are
  readable (three rules, e.g. "amount >= 244.54") but reach F1 0.725 against 0.891 for boosted
  trees (R1 failed) and 0.736 for a depth-3 tree (R1b failed). Scoring each payment by how
  surprising it is in the customer's history, the purified-state model beats the 4-gram and the
  HMM (S1, S2 passed), though not by much over plain category rarity. Exploratory: that surprise
  score as an extra feature lifts boosted trees from F1 0.891 to 0.907 (AP 0.956 to 0.966); the
  pre-registered choice picked the rarity score instead, which did not help.
- **Study 18 (why the system falls behind; long-context prediction).** Measured causes: the sequence
  models use almost no context, accuracy falls from 86% at three program lines to 41% at five, the
  readable rules are a smaller model than a 13-leaf tree, and everything runs at small scale. One fix
  built and tested: a context-mixing predictor with no hidden layer (count tables, counts inside the
  current document, match models, one logistic regression). On unseen program text it needs 1.08
  bits per character against 1.62 for the best n-gram and 1.61 for a small recurrent net, and gets
  80% of next characters right against 69% (L1-L3 passed). On payment tokens it gains only 0.02 bits
  on the n-gram and loses to a small recurrent net by 0.08 (L2 failed); hand-made side contexts
  close half of that gap. As a fraud feature it helps boosted trees a little (0.895-0.904 against
  0.891).
- **Study 19 (the context mixer on a public benchmark).** enwik8, 100 MB of Wikipedia text,
  registered before the file was read. As a real compressor, checked by decompression, the mixer
  writes 18,707,732 bytes: 12.5% smaller than ppmd (C1 passed), 4.1% larger than lpaq9m, the
  published design closest to it (C2 failed), and 18-28% behind the heavy context mixers and the
  Transformer-based compressor. On the split of the neural language-modelling papers it needs
  1.444 bits per character frozen and 1.406 while it keeps learning, against 1.24 and 1.08 for a
  recurrent net with 46 million weights (L1 and L2 failed, as expected).
- **Study 20 (a state model inside the search).** The guides never look at what a line of a program
  produced. A second model does: boosted trees on relations between the state after a line and the
  target, trained on the search's own traces. On 900 fresh tasks of 4 and 5 lines the best guide
  solves 37.6% within 10,000 candidates and 69.1% with the state model (D1 passed, +31.6 points); at
  equal CPU time 37.9% against 63.2% (D2 passed). A model trained only on programs of at most 3 lines
  keeps most of the gain (D3 passed), the network adds nothing once the state model is there (D4
  passed), and the gain holds when a solution must also be right on 20 fresh inputs (D5 passed). 41%
  of the 5-line tasks stay unsolved. The relations are hand-written for this language, which is the
  main limit. An outside code review arrived during development; its valid points went into the
  test design and into corrections of earlier studies.
- **Study 21 (the system builds the state model's relations itself).** The feature generator of
  studies 4 and 11, unchanged, pointed at (variable, target) pairs, with the language's own one-list
  functions as transforms and an automatic selection on the search's traces. On 900 fresh tasks of 4
  and 5 lines: no state model 34.3%, hand-written relations 64.8%, generated 61.6%, and 61.0% for a
  variant that never runs a function on a state's variable (G1, G2, G4, G5 passed). Against the
  hand-written relations the generated ones are 3.2 points behind (-5.6 to -0.9; G3 inconclusive
  against a 3-point margin). With graded pooling, added during development, they are level (65.3%).
  The price is time: 52 to 92 µs per candidate against 26, so at equal CPU time the hand-written
  relations stay well ahead (58.7% against 41.6 to 45.1%).
- **Study 22 (the generated relations at the hand-written relations' speed).** Graded relations that
  transform only the target, computed in compiled code: the same time per candidate as the
  hand-written relations (24.8 against 24.7 µs). On 900 fresh tasks of 4 and 5 lines at equal CPU time
  they solve 57.2% against 35.4% with no state model (F3 passed) and 46.0% for study 21's graded
  relations in Python (F4 passed), and 61.7% for the hand-written relations: 4.4 points behind (-6.8 to
  -2.1; F1 inconclusive against the 3-point margin, and clearly below zero). Per candidate 64.2%
  against 67.2% (F2 inconclusive). The gap is on 5-line tasks (49.1% against 54.7%). The speed problem
  of study 21 is solved; the hand-written relations are still a few points better.
- **Study 23 (steps that combine two computed results).** The state model read one variable at a time
  and was weakest when a program's last line combines two computed lists. Forty relations between two
  variables and the target, read off six stored numbers per variable with no function run, were added
  on top of a bundle of small engine and guide fixes. On 900 fresh tasks of 4 and 5 lines: study 20's
  system 65.1%, with the fixes 68.1% (P4 passed), with the pair relations **75.3%** (+7.2, +4.9 to
  +9.6; P1 passed); at equal CPU time 63.8% against 60.1% (P2 passed) and against 57.4% for study 20's
  system (P5 passed). On the 172 tasks that end in ZIPWITH with +, - or \*: 66.3% against 41.3% (P3
  passed). An explicit look-up of the missing partner finds programs and costs more than it finds
  (-1.1 at equal CPU time; P7 inconclusive). Pair relations the system chose itself from a pool of 725
  are 1.7 points behind the hand-chosen ones (P8 inconclusive). With no hand-written relation at all
  the system is 4.9 points behind the hand-written arm (P9 inconclusive) and 3.9 ahead of study 20's
  hand-written system at equal CPU time (P10 passed).
- **Study 24 (another group's tasks).** The system of study 23, unchanged, on a public benchmark with
  the same 38 functions and another format (6,000 tasks of the ExeDec repository; 3 examples, short
  lists). Measured by programs that are right on fresh inputs, not merely fitting the examples. On
  the 2,000 registered tasks the state model with pair relations brings **+13.8 points** over the
  guide alone after retraining on the format (36.7% against 22.9%; B1 passed) and +12.0 with study
  23's models unchanged (B2 passed); retraining adds 2.4 (B3 passed); at equal CPU time +6.9 (B5
  passed); generated relations are 3.0 behind hand-written ones (B4 inconclusive). By length of the
  benchmark's programs: 91% right at 2 lines, 79% at 3, 45% at 4, **10% at 5**; the guide alone gets
  1% at 4 lines and nothing at 5. The benchmark's programs are shortest programs for their
  examples, this project's are not: **in studies 20 to 23 most solutions to "5-line tasks" have
  fewer than 5 lines** (73% in study 23).
- **Study 25 (a plain enumerator).** A bottom-up search in C that learns nothing and keeps each
  value once, against study 24's system on 800 new tasks certified to need 4 or 5 lines. Per executed
  line the learned search is far ahead (5-line tasks within 100,000 lines: 30.0% right against 0%;
  C3, C4, C5, C7 passed). Per CPU second as built the plain search is far ahead (5-line tasks within
  0.31 s: 44.0% against 10.0%; C1, C2, C6 passed), and even a learned search 10 times faster would
  fall 14 points short (C8). **The 5-line wall of study 24 was mostly search speed:** in 1 s the plain
  search gets 46% of fresh 5-line tasks and 45% of the benchmark's 5-line file right. About half of
  the 5-line programs that fit three examples are wrong, for every arm.
- **Study 26 (learning inside the fast search).** The bottom-up search of study 25, ordered by cost,
  with and without learned guidance, all in C. On 450 new 5-example tasks, a value scorer (64 small
  trees, trained on programs of at most 5 lines) gets 14.0% of 6-line tasks right within 1 CPU
  second against 0.2% for the same search without it (G1, +13.8), and 25.3% against 11.6% within 3 s.
  It costs 12% of the speed. Where the plain search finishes (5-line tasks, 1 s) it adds nothing. The
  guide's function costs help alone but hurt on top of the scorer (G9, −6.7).
- **Study 27 (relations made from the language).** The same search and scorer, but the scorer's 50
  relations are chosen by the system from 292 it makes from the language (the target passed through
  each one-argument function, compared with a value by 16 generic comparisons). On 450 new tasks it
  beats the plain search per CPU second on 6-line tasks (+10.7 at 1 s, H1; +14.4 with the
  benchmark's habits) and is 5 points behind the hand-written relations (H5, H6), about half of it
  speed. With the guide's costs scaled by 0.25, guide and scorer together are 4.0 points ahead of the
  scorer alone (H9), where study 26 had them 6.7 behind.
- **Study 28 (three new vocabularies).** The same search and method, rebuilt as one engine for any
  vocabulary, on integer lists with values up to ±10,000, strings, and 32-bit bit-vectors (600 new tasks). On
  the hardest cell the scorer on relations generated from each vocabulary beats the plain search per CPU
  second on strings (**31.7% against 0% right within 1 s**, 46.3% against 11.0% within 3 s) and integer lists
  (+6.3 at 1 s, +20.0 at 3 s). On bit-vectors it does not (−0.7 and +2.7), although it is ahead per executed
  line. One scorer for all three vocabularies is worse than each one's own (−12.0 strings, −5.7 integer
  lists), so no hybrid is needed. Trained only on the other two vocabularies it still beats the plain search
  on integer lists (+7.7) and strings (+6.7) at 3 s.
- **Study 29 (simple learned priors, alternation, engine fixes).** On 600 new tasks the scorer beats a fixed
  prior from function frequencies by 15.3 (6-line integer lists) and 27.3 points (6-line strings) at 3 s, and a
  per-task prior predicted from the examples (the DeepCoder idea) by 26.0 on strings; against that prior on
  integer lists (+7.7) and on bit-vectors (+6.0, +2.0) the tests are inconclusive after correction. The priors
  alone barely beat the plain search. Alternating the plain and scored orders loses to the scorer by about 8
  points. Pooling vocabularies still costs with equal own data. The search kept each value's first derivation and
  so missed some programs; a restart recovers 2-4 points on the easier cells.
- **Study 30 (tasks people wrote).** On BUSTLE's 38 and SyGuS's 89 string tasks, in BUSTLE's language and
  CrossBeam's search order, a scorer trained only on synthetic tasks is ahead of the plain search at 1 s (+14.9
  and +7.9 points solved). At 30 s none of the four primary tests passes after correction (BUSTLE solved +12.3,
  p = 0.0128 against a threshold of 0.0125). On BUSTLE's held-out examples the scorer's extra fits are mostly
  wrong (+3.5 points right at 30 s): giving up lightest-first gives up an Occam prior. SyGuS's packaged test
  examples turned out to be its training examples, so there right equals solved.
- **Study 31 (text transformations, PROSE).** Splitting the output into pieces and date/number views raise
  the share of PROSE tasks right on every held-out example from 25.1% to 43.7% at 10 s (+18.7 points, +14.4 to
  +22.9), and from 11.6% to 36.7% on dates, times and numbers. A 550-billion-parameter language model
  (nemotron-3-ultra) gets 76.1%: the engine is 32 points behind it. It fits the training examples on 81% of
  tasks, so choosing among fits is its bottleneck. (Corrected on 5 December, exploratory: among the 8 lightest fits
  that differ on the held-out rows, a perfect choice is right on 51.7% of tasks. The bottleneck is which programs the
  search reaches; see "After study 31".)
- **After study 31 (one large unregistered commit, checked and repaired; exploratory).** A commit added a pipeline
  over the 8 lightest fits (a hand-set ranker, "clicks", a small language model), superoptimizer modules, context
  mixer extensions, a tabular demo and rules with exceptions. Checked: registered behaviour unchanged; the ranker
  scores 32.4% on PROSE against 43.7% for the engine it sits on; a click is worth about an extra example; three
  generated benchmarks lose their gain against a fair baseline or on real data. What holds: rules with exceptions
  reach F1 0.816 on BankSim against 0.725 for study 17's rules (a tree of the same size 0.832), and after a
  repair all eight superoptimizer results carry Z3 proofs, five of them beyond what clang -O2 does to the same
  programs. Details: [docs/check_28761d7.md](docs/check_28761d7.md).
- **After the cross-science and QEC-X commits (169 unregistered commits, checked and repaired; exploratory,
  7 December).** A quantum-circuit search (QPhase), a "scientific search" runner with nine adapters, and a
  quantum error-correction module (QEC-X) were added in a day. Checked: the base maths holds (all proposed code
  parameters match a brute-force count; the circuit referee agrees with exact matrices on 600 of 600 pairs).
  What did not hold: the repeated-round error-correction circuit did not measure its checks (a noiseless round
  returned coin flips) and reported 11.7% failures where a bare qubit has 2.0%; a decoder turned a single error
  into a logical error; the equation adapter validated every candidate on pure noise; every adapter test used
  exact planted answers; CI ran none of the older tests. After the repair the loop tolerates every single fault
  and fails 1.25% of the time at a 0.1% fault rate against 3.34% for a bare qubit, the adapter validates a
  noisy true law alone and nothing on noise, and CI runs the older tests. A second round the same day ran the
  four other fitting adapters on noisy data for the first time. None validated anything on a target that
  depends on nothing, but each validated a planted model together with candidates that add a term to it, and
  the reaction-network adapter validated nothing once its data had any noise. After the change the planted
  model is the only one validated in 100 of 100 runs at 1% noise for three of the four; for materials one
  stand-in remains beside it. Nothing in these areas is a registered result or has seen real data. Details:
  [docs/check_6bbdc0d.md](docs/check_6bbdc0d.md).
- **Study 32 (the state-aware search through the package; the gate of Phase 1).** The state model of studies 20
  to 22 is now a package setting (`Config(state_model="hand")` or `"generated"`) behind one search contract
  (`nnps.search`, [docs/nnps_search.md](docs/nnps_search.md)). On 1,350 fresh tasks at 1 s of CPU per task, the
  model's scoring included, it is right on 77.0% against 57.2% for the package's earlier search: +2.2 points on
  3-line tasks (+0.2 to +4.2), +32.2 on 4-line (+27.6 to +36.9), +25.1 on 5-line (+20.9 to +29.3); all four
  registered tests passed. Relations the system selects itself reach 74.4%; the engine changes alone add 1.7
  points; blind enumeration gets 36.4%. A candidate costs twice the CPU time, and training the model takes about
  500 s per seed. Inside the Python search only: the C enumerator of study 25 could not run on this generator's
  value range. Details: [docs/results_study32.md](docs/results_study32.md).
- **Study 33 (the state model on another group's tasks; it does not become the default).** Before making the state
  model the default, the same comparison ran on the ExeDec benchmark's 6,000 DeepCoder tasks (another group's
  generator, 3 examples per task), with the package trained as it ships. At 1 s of CPU per task the state model
  is right on 51.9% against 43.4% (+8.6 points, +7.6 to +9.6), ahead on 3-, 4- and 5-line tasks (+6.6, +23.8,
  +7.0) and in all six files. On 2-line tasks it is 5.1 points behind (-6.5 to -3.7): it finds a program that
  fits the 3 examples as often as the default search but picks a wrong one more often (22.9% of its fitting
  programs are wrong, against 10.9%). The registered rule counts that loss as a failure, so the default stays
  `state_model="off"`. The tasks were not fresh: study 24 had searched them with study 23's system. Details:
  [docs/results_study33.md](docs/results_study33.md).
- **Study 34 (answers that come with proofs; cost and a hybrid with a language model, exploratory).** On 60 fresh
  tasks that hide a 1- to 3-line 64-bit program behind mixed boolean-arithmetic rewrites, superopt.py's loop
  answered only with programs Z3 proved correct for every input, and recovered a program no longer than the hidden
  one on all 60 (registered bar: 54); every proof reproduced, and its programs were smaller than clang -O2's output
  on 26 and larger on none. The tasks are synthetic and were easy for the search (at most 5 s each). Exploratory, on
  study 31's tasks: the engine costs 6 to 25 times less per right answer than Nemotron 3 Ultra but is right on 143
  against 249, and none of three fixed rules for routing tasks between them beats the model alone (best 72.5%
  against 76.1%). Details: [docs/results_study34.md](docs/results_study34.md).
- **Study 35 (a language model writes programs, the engine checks and repairs them).** On BUSTLE's 38 and
  SyGuS's 89 string tasks, Nemotron 3 Ultra's first Python program was right on the held-out examples of 123
  tasks, and with each program checked against the training examples and a second try allowed, on all 127.
  The engine's repair was never needed, so the hybrid equalled the model with the check, and both registered
  tests are inconclusive (hybrid against the first program 4 tasks to 0, p = 0.125; against the model with
  the check 0 to 0). The engine alone was right on 96. Every answer that passed the check was right.
  Exploratory: letting the engine answer first when it finds a checked program within 1 to 10 CPU seconds kept
  all 127 right with 34% to 47% of the model's tokens. The tasks are public and the model may have seen them.
  Details: [docs/results_study35.md](docs/results_study35.md).
- Nothing here is a new principle (see [prior work](docs/prior_work.md)), and nothing here says
  anything about superintelligence. It is a controlled toy-scale measurement. At this scale a plain
  enumerator written in C beats the learned search of studies 20-24 on CPU time (study 25), and a
  small learned scorer inside that enumerator beats the enumerator (study 26), also when its
  relations are made from the language rather than written for it (study 27), and in two of three other
  vocabularies (study 28: strings and integer lists, not bit-vectors), also against simple learned priors
  (study 29), and at small budgets on tasks people wrote (study 30), where at 30 s it is not ahead after
  correction.

## Repository layout

| Folder | Contents |
|---|---|
| `src/` | All code. Run every command from this folder. Scripts read and write their result files in `results/` (see `src/paths.py`). |
| `results/` | Raw per-task results (`results*.json`, including every program found), `summary*.json`, the analysis outputs `analysis*_output.txt`, and the development records `lab_dev*.jsonl`. |
| `logs/` | Console logs of every run, development runs included. |
| `scripts/` | The run queues of the studies. |
| `docs/` | Project log, architecture, prior work, open questions. |

The full write-up of each study follows, newest first.

# After the cross-science and QEC-X commits: 169 commits, checked and repaired (exploratory, 7 December)

Between 6 and 7 December, 169 commits added 65 files and 15,571 lines: a quantum-circuit search over X, CNOT, T
and T-dagger with Z3 proofs (QPhase); a shared "scientific search" runner with nine adapters and
chemistry/materials helpers; and a quantum error-correction module in three layers (QEC-X). No engine file was
touched, and none of this is a registered study. The record of the check as found, with scripts and outputs, is
[docs/check_6bbdc0d.md](docs/check_6bbdc0d.md); its last two parts have the repairs. Everything below is
exploratory.

## What the check found

| part | as found |
|---|---|
| code parameters and exact decoders (QEC-X) | hold: 14 codes and four Bacon-Shor sizes match a brute-force count; exact failure rates match to 14 digits |
| circuit proofs (QPhase) | hold: the Z3 referee equals exact matrix multiplication on 600 of 600 circuit pairs |
| circuit search (QPhase) | finds the minimum up to about 7 gates; at 40 gates it returns a tidied copy of its input |
| repeated-round error-correction loop | the 3x3 circuit did not measure its checks: each noiseless outcome was a coin flip |
| its "logical failure rate" | 11.7% at a 0.1% fault rate; a bare qubit idling as long fails 2.0% |
| BP+OSD decoder | 1 of the 7 single-qubit errors on the Steane code became a logical error |
| equation adapter | pure noise around 100 validated all 16 candidates; wrong forms passed in 19 of 30 runs when no data extrapolated |
| adapter tests | all 96 use exact planted answers; no noise, no real data |
| CI | green, on the new tests only; none of the 108 older tests ran |

## What was changed

1. **The repeated-round loop** (`src/qec_x_temporal.py`, version 0.2.0). X-type and Z-type checks are extracted in
   separate blocks and every circuit is verified by pulling each measured operator back through it; each check
   visits its qubits in an order that keeps a helper-qubit fault light; scoring uses an ideal final readout and
   the bare logical operators; the detector model is merged and audited for single faults no decoder can fix;
   BP+OSD ranks by the fault priors and searches two-fault explanations exactly; small models get an exact
   maximum-likelihood table; every result carries a bare-qubit reference.
2. **The CSS decoder** (`decode_css_bp_osd`). Candidates are ranked by the channel, not by the decoder's own
   beliefs; corrections of at most two flips are searched exactly.
3. **The equation adapter** (`src/equation_discovery.py`). Error is measured against the spread of the
   observations (also in the four sibling adapters); a term must help or the support is rejected; the forward
   test must leave the training range or stays unresolved.
4. **CI.** A second workflow runs the 14 older test files. Its first run on GitHub found three failures that do
   not occur on the machine the studies ran on: two C files that newer compilers refuse, and one test that
   depended on the Python version. All three are fixed; the engines' object code is unchanged.
5. **Numbers that are not numbers** (second round). The runner refuses limits that are not finite numbers,
   counts a reported usage of NaN as a violation, and gives the unique decision only on the value `True`. The
   equation adapter's gates, which the first round had left open to NaN, refuse it again.
6. **The four other fitting adapters on noisy data** (second round): dynamics, reaction network, population,
   materials. Every term must now help on the adjudication split and on every stability split, in all five
   fitting adapters. The reaction-network adapter no longer demands that measured derivatives conserve the
   elements to 1e-9; that check has its own limit on the scale of the residual.

## After the changes

| | as found | after |
|---|---|---|
| noiseless round, probability each check of the 3x3 code reads +1 | 0.5 | 1.0 |
| single faults no decoder can fix (two rounds) | 78 of 1,196 | 0 of 1,550 |
| the same 600-shot run at a 0.1% fault rate | 70 failures, 11.7% | 10 failures, 1.7% |
| exact failure probability at 0.1% and 0.05% (two rounds) | - | 1.25% and 0.333% (bare qubit 3.34% and 1.69%) |
| single-qubit errors corrected on the Steane code | 6 of 7 | 7 of 7 |
| pure noise around 100, candidates validated | 16 of 16 | 0 |
| noisy polynomial law, candidates validated | 8 to 172, the true one among them | the true one alone, 30 of 30 runs |
| older tests in CI | 0 | 108 (104 run and 4 skip on GitHub's runner) |
| target that depends on nothing, or data from outside the family: runs with anything validated (four adapters) | 0 of 450 | 0 of 470 |
| planted model the only one validated, 1% noise: dynamics, population, reaction network | 0, 0 and 0 of 100 | 100, 100 and 100 of 100 |
| reaction network with 1% noise and default tolerances | nothing validated in 100 runs | the planted network, 100 of 100 |
| materials, 1% noise, candidates validated per run | 21 | 2 or 3: the planted relation and one or two stand-ins |

- Halving the fault rate divides the loop's failure probability by 3.4 to 3.9, as a distance-3 scheme should.
  The encoded qubit beats a bare one below a fault rate of 0.35%.
- BP+OSD and the exact table fail on 263 and 264 of the same 20,000 shots.
- The adapters' tolerance is a fixed share of the spread of the data (3%, and 5% for materials). With noise
  at or above it they validate little or nothing: the planted model in 0, 1 and 2 of 5 runs at 3% noise, and
  in none at 5% and 10%.
- One held-out split of 30 samples lets a term that does nothing through about once in a hundred cases, which
  is why the rule now runs on three splits.

## What this shows and what it does not

- The algebra underneath the new areas is right, and the write-ups say plainly what is not validated.
- The failures were all of one kind: code whose tests could not have caught them. The loop's simulator cannot see
  an invalid circuit; the decoder was never run on every single error; the adapters were never given noise.
  The second round found the same again in the four adapters the first had not run, and one fault that the
  first round's own rewrite had introduced.
- The repaired loop is one small code under an independent Pauli fault model with an ideal final readout. It is
  not a threshold, not compared with an established simulator or decoder, and not a hardware result.
- No adapter has been run on real data, and none of the three areas has been compared with an existing tool.
  The title "cross-science discovery" describes an intention; the evidence in this repository is still the
  thirty-five program-search studies below.
- Left as found: the QPhase search is unchanged; the molecular, spectral, mechanism and pathway adapters are
  still tested on exact inputs only.

# After study 31: one large commit, checked and repaired (exploratory, 5 December)

On 5 December one commit (`28761d7`) added about 10,000 lines with no registration and no write-up: a pipeline that
collects the 8 lightest fits of study 31's string engine and chooses among them (a hand-set ranker, "clicks", a small
language model), two superoptimizer modules, extensions of the context mixer, a tabular demo, and rules with
exceptions. It was checked as found, then repaired. **Nothing in this section is registered**: PROSE was study 31's
test set and BankSim's test period was used by studies 17 and 18.

- The check, with every number: [docs/check_28761d7.md](docs/check_28761d7.md) (scripts `scripts/check_28761d7/`,
  outputs `results/check_28761d7/`).
- Tests after the repair: 61 pass (the 25 that existed and 36 for the new parts), with Z3 installed. Of the
  commit's own 30, 2 failed as found.

## What the check found

| part of the commit | what the commit showed | what the check found |
|---|---|---|
| registered engine and tests | "defaults unchanged" | true: 904 searches identical, 25 tests pass, the BankSim figure of the mixer identical |
| ranker over the 8 lightest fits | 48.4% against 26.6% on tasks written with it | on PROSE 32.4% against 43.7% for study 31's engine |
| "clicks" (the true output of 1 or 2 held-out rows) | 80% to 100% right | about what study 31's engine gets with the same rows as extra examples |
| anomaly cascade on generated streams | F1 0.81 | a set lookup scores F1 1.00 on the same streams |
| a base model mixed into the context mixer | better than both parts, on generated streams | no gain on BankSim |
| tabular demo | +0.18 AP over a "strong baseline" | the baseline had no customer history; with it the baseline is ahead |
| rules with exceptions | unit tests only | on BankSim F1 0.816 against 0.725 for study 17's rules; a tree of the same size 0.832 |
| superoptimizer | 8 programs shrunk | made without Z3; with Z3 six held with proofs, two fell one line short |
| model-written Python "sandbox" | - | `calendar.sys.modules['os']` passed the filter and reached `os` |

## What was changed

- **The lightest fit is the default; the ranker is opt-in** (`order="ast"`). Its bonus for `Find` fired on any
  `Find`; it now needs a literal looked up in an input, as its description says, so `Left(in1, 3)` no longer loses to
  a program of weight 11 once the pool grows.
- **Budgets that do not depend on the machine.** `max_exec` caps executed operations beside the time limit
  (`synthesize_strings`, the hybrid functions, the benchmark, the tests). With a time limit, 6 of 64 answers of the
  commit's benchmark changed between two machines.
- **Every click arm has its control**: study 31's engine with the clicked rows as extra examples, and with as many
  random rows (`bench_hybrid31.py`, `validate_prose31.py --controls`). The 64 tasks written with the ranker are
  called "constructed", not "realistic".
- **Proofs for every superoptimizer result.** A window rewrite is proved at the window's output first (short
  formulas, no suffix) and for the whole program only if needed: population count 14 -> 12
  and Hamming distance 17 -> 13 are now proved (with whole-program proofs alone Z3 stopped at 13 and 14),
  and all five arithmetic programs are proved equal to their specifications.
- **The superoptimizer against a compiler** (`superopt_vs_clang.py`, added after the check): clang 18.1.3 at `-O2`
  brings 3 of the 8 hand-written programs down as far as the superoptimizer does (the three pure-bitwise ones) and
  not the five arithmetic ones: average 6 instructions against 4, half-adder sum 4 against 1; the
  hand-written population count stays at 14 instructions, while clang turns the superoptimizer's 12-line form into one
  `ctpop`. Eight programs chosen by hand, one compiler, one flag: a sign that the pass is not redundant, not a
  benchmark.
- **Model-written Python is off unless asked for** (`allow_model_code=True`, `--run-model-code`), behind allow-lists
  for imports and attribute names, copies of the modules, an empty environment and limits of the operating system
  (no new file or socket). It is still not a security boundary and says so. API keys from the environment go only to
  their own hosts.
- **The missing baselines are inside the benchmarks**: customer history (`offline_tabular.py`), a set lookup
  (`cmx_cascade.py`), a tree with as many conditions as the rule list (`validate_banksim.py`).

## PROSE after the changes (`validate_prose31.py --controls`, `analyze_hybrid31.py`; 10 s; 327 tasks)

| | fits the 3 examples | right on every held-out row |
|---|---|---|
| plain search (study 31, registered) | 38.8% | 25.1% |
| study 31's engine (registered) | 81.0% | 43.7% |
| the lightest of the 8 fits (default) | 77.7% | 44.6% |
| the ranker over the 8 fits (opt-in, repaired) | 77.7% | 33.6% |
| the best possible choice among the 8 fits | 77.7% | 51.7% |
| language model (study 31) | | 76.1% |

- **The limit is which programs the search reaches, not how one is chosen.** A perfect choice among the 8 fits is
  right on 51.7% of tasks: +8.0 points (+4.9 to +11.3; 28 against 2 tasks) over study 31's engine, and
  -24.5 points (-30.3 to -18.7; 18 against 98 tasks) against the language model. Study 31 read "fits 81%, right
  43.7%" as "choosing among fits is the bottleneck"; with the 8 lightest fits that differ on the held-out rows, choice
  can add at most 8.0 points. In most tasks no fit is right.
- **Lightest of 8 against study 31's engine**: +0.9 points (-1.8 to +3.4; 11 against 8 tasks). The 8-fit search with
  the unlabeled rows is where the engine was, at 10.0 s a task instead of 0.357 s (median;
  0.68 against 0.4 CPU-hours).
- **The ranker, repaired**: -11.0 points (-15.0 to -7.3; 4 against 40 tasks) against the lightest fit (as found: -12.2 points).
- **Clicks, judged on the rows not asked about, against study 31's engine with the same rows**:
  one click 50.8% against 51.4% (-0.6; -2.9 to +1.6; 313 tasks;
  as found, with the ranker's order, 45.5% against 50.8% on 301 tasks);
  two clicks 49.0% against 50.3% (-1.4; -3.7 to +1.0; 296 tasks).
  The language model, with three examples and no click, is right on 75.4% and 74.7% of the same tasks.
- By kind of task (right): text only (128) engine 54.7, lightest 59.4, best choice 64.1, model 84.4;
  dates, times, numbers (199) engine 36.7, lightest 35.2, best choice 43.7, model 70.9.

## The string benchmark with its controls (`bench_hybrid31.py`; 3,000,000 executions a search; percent of tasks right)

| set | study 31's engine | lightest of 8 | ranker | best choice | 1 click | engine + same row | engine + random row | 2 clicks | engine + same rows | engine + random rows |
|---|---|---|---|---|---|---|---|---|---|---|
| constructed (64, written with the ranker) | 26.6 | 51.6 | 54.7 | 95.3 | 81.2 | 76.6 | 68.8 | 95.3 | 92.2 | 76.6 |
| study 31's development dates and numbers (60) | 85.0 | 85.0 | 81.7 | 100.0 | 98.3 | 98.3 | 90.0 | 100.0 | 100.0 | 95.0 |

- A click is an extra example: click against engine + same row +4.7 points
  (-1.6 to +10.9) and +3.1 (+0.0 to +7.8) on the constructed tasks,
  +0.0 and +0.0 on the development tasks.
- Which row is asked about seems to matter: engine + picked rows against engine + random rows
  +7.8 (p = 0.3018) and +15.6 (p = 0.0129) on the constructed tasks,
  +8.3 (p = 0.0625) and +5.0 (p = 0.25) on the development tasks.
- On the constructed tasks the 8-fit search with the unlabeled rows is far ahead of study 31's engine
  (+25.0; +12.5 to +37.5); on the development tasks (+0.0) and on
  PROSE (+0.9) it is not. Tasks written for a mechanism show that it works, not that it helps.

## What holds on real data (BankSim, `validate_banksim.py`, `results/validate_banksim.json`)

| method | conditions | precision | recall | F1 |
|---|---|---|---|---|
| rules of study 17 | 4 | 0.763 | 0.690 | 0.725 |
| decision tree, depth 3 | 6 splits | 0.823 | 0.665 | 0.736 |
| **rules with exceptions** (`banksim.learn_decision_list`) | 29 | 0.826 | 0.807 | **0.816** |
| decision tree of the same size | 29 splits | 0.927 | 0.754 | 0.832 |
| boosted trees | | 0.882 | 0.901 | 0.891 |
| boosted trees + the mixer's surprise | | 0.914 | 0.890 | 0.902 |

- **Rules with exceptions are a real gain over study 17's rules**: +0.091 F1 (+0.076 to +0.108), and
  +0.081 over the depth-3 tree. Study 17 had noted that its rules "can only add cases". **Not a gain over
  trees**: a tree with as many conditions is ahead (-0.015; -0.029 to -0.003).
- **The mixer's surprise as one more feature** lifts boosted trees by +0.010 F1 (+0.003 to +0.018).
  That is the mixer as it was; the new variants (gated, with a base model) score slightly lower as a signal
  (test AP 0.113 plain, 0.111, 0.103, 0.101).
- **A base model mixed into the mixer adds nothing here**: 2.8802 against 2.8792 bits per token
  (-0.0009; -0.0022 to +0.0004); the LightGBM next-token model alone 3.0428.

## The generated benchmarks, with the baseline each lacked

- **Tabular** (`offline_tabular.py`, five seeds, mean test AP): baseline of the commit 0.570, string engine + mixer
  0.762, baseline + three customer-history features 0.791. The mixer arm is ahead of that baseline on
  0 of 5 seeds. What the demo does show: extractors synthesized from three examples a column are right on every row.
- **Anomaly cascade** (`cmx_cascade.py`): the mixer F1 0.81 (0.44 with the aux mapper), flagging a symbol the entity never
  produced F1 1.00. The streams separate anomalies by symbol value; they test that the code runs.

## What this shows and what it does not

- **Shown**: on PROSE the engine's limit is reach; a click is worth an example, and the choice of the row seems to be
  worth something beyond it; rules with exceptions repair the weakness study 17 named; a window-level proof makes
  the peephole pass both faster and complete on its eight programs, five of which clang -O2 does not reduce as
  far; benchmarks written together with a method
  flatter it (ranker, cascade, tabular, base mixing: each lost its gain on real data or against a fair baseline).
- **Not shown**: anything with a language model in the loop (multiple choice among fits, model-written Python,
  constants proposed by a model): none was run. The best possible choice among the fits, 51.7%, is the ceiling
  for any chooser, a model included; a model would have to add programs, not choose among these.
- **Not registered**: every number above is after the fact, on used data. The next registered test needs new tasks.

# Study 31: splitting the output and date/number views, on 354 PROSE text-transformation tasks (`sx.c`, `views.py`, `explore31.py`)

Registered before any task was opened: [docs/prereg_study31.md](docs/prereg_study31.md) (commit `b05ba5b`), with
one amendment before any task went to a language model ([docs/prereg_study31_amendment.md](docs/prereg_study31_amendment.md),
commit `1d797a0`). Searches run 3 December 2026, each alone on the machine; the language model 3-4 December.

After study 30 the question changed from "does a learned scorer help?" to "can this search do what people use
language models for here, transforming text from a few examples?". The test set is Microsoft's PROSE benchmarks,
`Transformation.Text`: 354 tasks (names, addresses, dates, times, numbers; 346 marked synthetic by their authors).
The first 3 examples of each task are for training and the rest are held out (327 tasks have some, 7,343 examples).
The task text stays out of this repository, as the benchmark's README asks; committed results name tasks only.

**The new engine (`etl`)** is study 30's search with two additions chosen on development data (BUSTLE, SyGuS,
synthetic tasks, and date/number tasks written here; no PROSE task):

- **Splitting the output.** After each weight bucket, the stored values that occur inside the target on every
  training example are pieces, and the lightest sequence of pieces that tiles every target is found by Dijkstra
  over the vector of positions. This is the concatenation step of FlashFill and Duet over a bottom-up store. A fit
  found this way, or any fit, is held until no lighter program can come or two more buckets pass, so lightest-first
  still decides.
- **Views.** Inputs that parse as dates, times or numbers on every training row get extra columns: year, month
  name, weekday, quarter, times rounded to 5-60 minutes, numbers rounded or floored to 0.5-1000, with commas, ranges.
  Only views whose value appears in a training output are kept.

![Share of PROSE tasks right and solved by CPU budget, new engine and study 30's search](docs/study31.png)

## Result

| | right at 0.1 s | 1 s | 10 s | fits training at 10 s | held-out examples right at 10 s |
|---|---|---|---|---|---|
| study 30's search | 20.2% | 23.2% | 25.1% | 38.8% | 30.0% |
| new engine | 36.7% | 41.0% | **43.7%** | 81.0% | 54.5% |
| language model (nemotron-3-ultra-550b, no time limit) | | | **76.1%** | | 80.0% |
| text-only tasks (128): study 30 / new / model | | | 46.1 / 54.7 / 84.4% | | |
| date, time or number tasks (199): study 30 / new / model | | | 11.6 / 36.7 / 70.9% | | |

| test | comparison | new − plain (points) | 95% interval | verdict | forecast |
|---|---|---|---|---|---|
| **P1** | right at 10 s, all | +18.7 | +14.4 to +22.9 | new engine ahead (p = 0.0002) | ✓ |
| **P2** | right, new engine − language model | −32.4 | −38.2 to −26.6 | **language model ahead** (p = 0.0002) | ✓ |
| S1 | right at 1 s | +17.7 | +13.5 to +22.0 | new engine ahead | ✓ |
| S2 | fits training at 10 s | +42.2 | +36.7 to +47.7 | new engine ahead | ✓ |
| S3 | right at 10 s, text only | +8.6 | +3.9 to +13.3 | new engine ahead | ✓ |
| S4 | right at 10 s, dates, times, numbers | +25.1 | +19.1 to +31.7 | new engine ahead | ✓ |
| S5 | right, text only, new engine − model | −29.7 | −39.1 to −20.3 | language model ahead | ✗ (forecast inconclusive) |
| S6 | right, dates, times, numbers | −34.2 | −41.7 to −26.6 | language model ahead | ✓ |
| S7 | share of held-out examples right | −25.5 | −31.0 to −20.0 | language model ahead | ✓ |

Eight of nine forecasts were right. No search reached a memory cap.

**The language model** (amendment 1): `gpt-oss-120b` through Hugging Face could not run (no billing), so the arm
became the strongest model the owner's NVIDIA key reaches, chosen on 30 development tasks before any PROSE task was
sent: `nvidia/nemotron-3-ultra-550b-a55b` (26 of 30 right, tied with GLM-5.3 Flash on count, higher on share; the
new engine got 23). It ran from a run branch of `psalmprax/science` (the key lives in that repository's CI), in 8
shards; the runner scored each answer and the public logs carry only scores. It answered the held-out inputs
directly (no program), with the registered prompt; 55 of 327 replies could not be parsed as a list of the right
length and count as wrong. 1.42 million tokens; median 31 s of wall time a task (mean 134 s), 12.2 hours in all.
The new engine used 0.4 CPU-hours on one core (median 0.36 s a task).

## What it shows and what it does not

- **The engine more than doubles on dates and numbers and is ahead on plain text**, at every budget, and most of
  the gain is there at 0.1 s.
- **Its main weakness is choosing among fits.** At 10 s it fits the 3 training examples on 81% of tasks but is right
  on all held-out examples on only 43.7%: 122 tasks get a fitting program that is wrong elsewhere, against 62 with no
  fit at all. Of the 119 split programs returned, 37 were right. Three examples rarely pin down a rounding step,
  a date order or which part of a name to take, and lightest-first does not choose well enough. Inside the search,
  inputs without outputs and output-shape penalties did not help on development data (`results/dev31/`).
- **A large language model is far ahead on correctness: 76.1% against 43.7%** (−32.4 points, −38.2 to −26.6), on
  text-only tasks too (84.4% against 54.7%). The engine is right on 13 tasks the model misses; the model on 119 the
  engine misses; 65 tasks defeat both. What the engine has is cost and form: about 30 times less time than the
  model's median and no service, the same output on every run, and a program that can be read and run on the
  next million rows, where the model gives answers for the rows it was shown.
- The cvc5 baseline was planned and not run: installing it was refused by the session's permission check.
- 346 of the 354 tasks are synthetic data made by the PROSE team; the views were designed by the same person who
  wrote the development date tasks.

# After study 30: three builds from the roadmap (engineering and exploratory checks, 2 December)

None of these is a registered study. Each was built, checked by its own tests, and run once on a benchmark; the
numbers below are what those runs gave, with no pass mark.

## 1. A 64-bit superoptimizer with Z3 proofs (`src/superopt.py`, `src/voc_b64.py`, `src/dom_b64.h`)

The study 29 engine (`xe.c`) with a new vocabulary: 64-bit machine words, 34 operations of the kind an x86-64 or
AArch64 core has (bitwise, add, subtract, multiply, shifts by a constant and by a register, comparisons giving 0 or
1, four masks and the population-count multiplier as constants), and no population count, leading-zero count or
division. A task is a specification written as a formula (in Python and over Z3 bit-vectors). The loop is
counterexample-guided inductive synthesis ([Solar-Lezama et al., ASPLOS 2006](https://people.eecs.berkeley.edu/~sseshia/pubs/b2hd-solar-asplos06.html)):
search the shortest program that fits the examples, ask Z3 for inputs where it differs from the specification, add
up to two, and repeat until Z3 proves it equal on all 2^64 (or 2^128) inputs. The tasks are the bit tricks of
[Gulwani et al. (PLDI 2011)](https://www.microsoft.com/en-us/research/publication/synthesis-loop-free-programs/)
(from Warren's *Hacker's Delight*) moved to 64 bits, P1-P18, plus five of the same kind (Q1-Q5) and three longer ones
(parity, population count, round up to a power of two: H1-H3). Every operation has three meanings, C, Python and Z3,
which a test keeps equal; each task's Python and Z3 specifications are checked against each other; each task gets
its own Z3 context, so a run repeats exactly whatever ran before it (`src/test_superopt.py`, 5 tests).

Results (`results/superopt.json`; 60 s a task, one core, 3 GB):

| | proved | of 26 | median time of the proved | notes |
|---|---|---|---|---|
| plain search | P1-P18, Q1-Q3, Q5 | 22 | 0.07 s | Q4 and H1-H3 stopped by the memory bound |
| partner lookup, then shrinking | P1-P18, Q1-Q5 | 23 | 0.05 s | H1: counterexamples ran out (24 examples); H2, H3: memory |

- Partner lookup (a value a and a stored b with XOR, ADD or SUB(a, b) equal to the target finish at once) is faster on
  the four-line two-input tasks (P14 0.11 s against 4.16 s, P15 0.25 against 7.73, Q3 0.70 against 6.67) and finds Q4
  (absolute difference, five lines) in 8.5 s, where the plain search ran out of memory. Its first programs can be
  longer; a second CEGIS pass with the plain search limited to fewer lines shrinks them until that search runs
  through every candidate without a fit.
- That pass found a 3-line sign function (P13: `t0 = SAR63(x); t1 = ULT(t0, x); t2 = OR(t1, t0)`) where the plain
  search had returned 4 lines. The plain search keeps one derivation per value, so "shortest in its order" is not
  "shortest": this is a concrete case of the incompleteness study 29 found.
- Parity, population count and rounding up need 9-13 lines; the engine allows 8 variables (7 lines for one input).
  Brahma, the tool of the paper the tasks come from, synthesizes 10-20 line programs; this prototype is far from that,
  and nothing here compares with it, STOKE or Souper on equal terms.

## 2. Integer context mixing with a shared model and per-entity state (`src/cmx.c`, `src/cmx.py`)

A successor of study 18's mixer (`ctxmix.c`) for streams of many accounts: one shared model (six hashed context
tables, an integer logistic mixer with weight sets by bit depth and the entity's age, and a probability map) and,
per entity, a fixed-size state in bytes (its last four symbols and its own small table: 1,044 bytes at the setting
below) that the caller keeps with the account and passes back with its next events. Every step of prediction,
learning and arithmetic coding is integer arithmetic, and every shift of a value that may be negative is a floor
division, so results do not depend on the compiler or CPU; files are little-endian. Mode 4 scores with the shared
model frozen: then an entity's costs depend only on the model, its own state and its own events.

Checks (`src/test_cmx.py`, 8 tests): coding is lossless; scoring a stream in pieces with the state passed along as
bytes equals scoring it at once; save and load, to a file or to bytes, give the same model; with the model frozen,
the order in which entities are scored does not change any cost; builds with `-O0`, `-O2` and
`-O3 -march=native -ffast-math` give the same bits; **a WebAssembly build (32-bit pointers, no C library, run by
node) gives the same costs, model and compressed bytes as the native x86-64 build**; on streams with habits it beats
an online order-0 code of each stream. Only x86 hardware was available; WebAssembly is the second architecture.

On study 18's payment tokens (BankSim, 4,112 customers; exploratory, study 18's numbers were known; settings fixed
before scoring, no side contexts; `src/cmx_banksim.py`, `results/cmx_banksim.json`): trained on the 374,914 tokens
of the training period, then frozen, it gives **2.879 bits per token on the test period** (147,874 tokens), against
2.864 for study 18's float mixer, 2.883 for the Kneser-Ney 3-gram and 2.780 for the GRU. So it is 0.015 bits behind
the float mixer it replaces, in return for fixed per-customer state, bit-exact results and 0.4 s of training and
0.3 s of scoring on one core. The shared model is 25 MB.

## 3. Hooks for an outside proposer, and string pieces (`src/sx.c`, `src/sx.py`, `src/nnps/strings.py`)

`synthesize_strings(examples, ...)` runs study 30's search with hooks that a language model, a rule set or a person
can drive: operation weights (1 is CrossBeam's; larger later; 0 leaves an operation out), extra constants with
weights, seeded expressions (their values become leaves of a given weight, so the search can finish or reuse them),
a longer small-value filter (strings up to 2,048 characters; BUSTLE's 100 by default), If built from stored values
that fit parts of the examples, a search for a lighter fit after the scorer's fit, and a ranking function over the
fits found. With no hook set the search is study 30's, program for program (a test re-finds the stored development
programs); the code changed after study 30's registration, so to rerun the registered code exactly, check out
commit `1c1ab3b`. `sx.c` also builds for WebAssembly without a C library, and a test checks that it searches exactly like
the native build (counts, programs and If, with and without the hooks); `src/test_strings.py`, 8 tests.

Two of the hooks were run after study 30 (`src/explore30_hooks.py`, `results/explore30_hooks.json`; exploratory: on
BUSTLE post hoc, one scorer run with seed 32, and with other work on the machine's second core part of the time):

| set | search | solved | right |
|---|---|---|---|
| development (60, 10 s) | plain (study 30) | 42 | 34 |
| | scorer (study 30) | 54 | 41 |
| | scorer, then a lighter fit | 54 | 40 |
| | the same, and If from partial fits | 58 | 41 |
| BUSTLE (38, 30 s) | plain (study 30) | 30 | 28 |
| | scorer run 1 (study 30) | 34 | 28 |
| | scorer, then a lighter fit | 34 | **30** |
| | the same, and If from partial fits | 37 | 30 |

- The lighter-fit search replaced 10 of the scorer's BUSTLE fits and turned 2 wrong ones right
  (`stringEqualIgnoreCase`, `pathDepth`, the cases in the study 30 write-up); on development it turned one right fit
  wrong. This is the Occam fix the study suggested; it needs a registered test on fresh tasks.
- If from partial fits added 3 fits on each set, all 6 wrong on held-out examples. Without a way to choose among
  fits it makes the solved count look better and nothing else.
- No language model was reachable here, so the proposer hooks were tested with hand-written seeds and weights only.
  An attempt to install the Zig toolchain from PyPI for WebAssembly was refused by the session's permission check;
  the clang and node already on the machine were enough for both WebAssembly builds.

# Study 30: the method on tasks people wrote, BUSTLE's 38 and SyGuS's 89 string tasks (`sx.c`, `bustle.py`, `run30.py`, `analyze_study30.py`)

Registered before any task file was opened: [docs/prereg_study30.md](docs/prereg_study30.md) (commit `dc71cf1`),
with one amendment after the first test run was killed by the memory limit
([docs/prereg_study30_amendment.md](docs/prereg_study30_amendment.md), commit `1c1ab3b`). Run 2 December 2026.

Studies 25-29 tested the value scorer only on random programs in vocabularies written for this project. Here it
meets string tasks that people wrote: the 38 that BUSTLE's authors wrote and the 89 SyGuS tasks BUSTLE used, as
packaged with CrossBeam ([Odena et al., ICLR 2021](https://arxiv.org/abs/2007.14381);
[Shi et al., ICLR 2022](https://arxiv.org/abs/2203.10452); files from github.com/google-research/crossbeam, commit
`c43cb52`, Apache-2.0). The language is BUSTLE's: 22 operations on strings, integers and booleans, including If,
up to four arguments, one to three inputs, BUSTLE's constant extractor and small-value filter. The search
(`src/sx.c`) is written again from CrossBeam's baseline enumeration: values by weight, in the same order; no
downloaded code was run. The scorer (64 boosted trees on 53 features of a value against the target) was trained
only on synthetic tasks made the way BUSTLE makes its training data (6,000 per seed, BUSTLE's input generator, three
seeds); nothing from the benchmark files was used in training or development.

![Share of tasks solved and right by CPU budget, BUSTLE's 38 and SyGuS's 89 tasks](docs/study30.png)

## Result (percent of tasks; the scorer is the mean of three runs, the plain search one run, since its order is fixed)

**Solved**: a program that fits every training example within the budget, confirmed in Python (BUSTLE's and
CrossBeam's measure). **Right**: solved, and the program gives the expected output on every test example.

| set | measure | arm | 0.1 s | 0.3 s | 1 s | 3 s | 10 s | 30 s |
|---|---|---|---|---|---|---|---|---|
| BUSTLE 38 | solved | plain | 44.7 | 52.6 | 55.3 | 65.8 | 65.8 | 78.9 |
| | | scorer | 51.8 | 62.3 | 70.2 | 79.8 | 85.1 | **91.2** |
| | right | plain | 44.7 | 52.6 | 55.3 | 65.8 | 65.8 | 73.7 |
| | | scorer | 51.8 | 60.5 | 64.9 | 71.9 | 75.4 | 77.2 |
| SyGuS 89 | solved (= right) | plain | 49.4 | 56.2 | 62.9 | 67.4 | 74.2 | 76.4 |
| | | scorer | 55.4 | 64.4 | 70.8 | 72.3 | 77.9 | 80.9 |

No task was skipped, and every program the C search returned fitted in Python.

| test | set, measure, budget | scorer − plain (points) | 95% interval | p | McNemar, scorer run 1 (only scorer / only plain, p) | verdict | forecast |
|---|---|---|---|---|---|---|---|
| **P1** | BUSTLE, solved, 30 s | +12.3 | +2.6 to +23.7 | 0.0128 | 5 / 1, 0.22 | inconclusive after Holm | scorer ahead ✗ |
| **P2** | SyGuS, solved, 30 s | +4.5 | −1.5 to +11.2 | 0.18 | 8 / 4, 0.39 | inconclusive | scorer ahead ✗ |
| **P3** | BUSTLE, right, 30 s | +3.5 | −7.0 to +14.9 | 0.59 | 3 / 3, 1.0 | inconclusive | inconclusive ✓ |
| **P4** | SyGuS, right, 30 s | +4.5 | −1.5 to +10.9 | 0.17 | 8 / 4, 0.39 | inconclusive | inconclusive ✓ |
| S1 | BUSTLE, solved, 1 s | +14.9 | +1.8 to +28.1 | 0.036 | 7 / 1, 0.07 | scorer ahead | scorer ahead ✓ |
| S2 | SyGuS, solved, 1 s | +7.9 | +1.9 to +14.2 | 0.009 | 8 / 1, 0.04 | scorer ahead | scorer ahead ✓ |
| S3 | BUSTLE, right, 3 s | +6.1 | −7.0 to +19.3 | 0.39 | 4 / 3, 1.0 | inconclusive | inconclusive ✓ |
| S4 | SyGuS, right, 3 s | +4.9 | 0.0 to +10.5 | 0.07 | 6 / 1, 0.13 | inconclusive | inconclusive ✓ |

None of the four primary tests passes. P1's p (0.0128) misses Holm's first threshold (0.05 / 4 = 0.0125) by a
hair; by the registered rule it is inconclusive, and the McNemar test on the first scorer run alone does not
separate the arms either. The scorer is ahead at 1 s on both sets (S1, S2, as forecast). Six of the eight forecasts
were right; the two wrong ones are the 30 s solved tests, where development (random programs) promised more.

## What else the data shows (no pass mark; `results/diag30.json`)

- **SyGuS's test examples are its training examples.** In the packaged file every one of the 89 SyGuS tasks has
  test examples identical to its training examples (BUSTLE's 38 have separate ones). So on SyGuS "right" is
  "solved" by construction, and P4 and S4 measure nothing that P2 and S2 do not. The registration did not foresee
  this; it was found by counting after the test.
- **The scorer's extra fits on BUSTLE are mostly wrong.** It fits 6 tasks with a program that is wrong on the test
  examples (5 of them in all three runs); the plain search fits 2 wrongly. 85% of the scorer's fits are right
  against 93% of the plain search's, which is why its lead of 12.3 points in solved shrinks to 3.5 in right at
  30 s. The plain search returns the lightest program that fits; the scorer, by moving values ahead of their
  weight, often returns a heavier one that copies the examples. On `stringEqualIgnoreCase` the plain search finds
  `If(Exact(Lower(in1), Lower(in2)), 'yes', 'no')`, right; the scorer finds, in 0.4 s,
  `Substitute(Substitute(Lower(in1), Lower(in2), 'yes'), in1, 'no')`, which fits the four examples and fails the
  test ones. Lightest-first acts as an Occam prior, and the scorer gives it up. Ranking fits, or searching on after
  a fit for a lighter one, would address this; neither is tested.
- **Memory.** The plain search stores about 690,000 values per CPU second, the scorer about 320,000-380,000. The
  plain search reached the 3 GB cap (one search the 20-million-value cap) on 7 BUSTLE and 17 SyGuS tasks, between
  13 and 29 s; the scorer on 9 of its 267 SyGuS searches and none on BUSTLE. Budgets of 10 s and less are
  unaffected for the plain search. Of the tasks where it stopped, the scorer solved 4 of 7 and 5 of 17 in all
  three runs, most of them well before the plain search's stop (for example 1.5-1.8 s against 21 s). With more
  memory the plain search might have solved some of these, so part of the 30 s lead in solved may come from
  memory, not order.
- **Where the scorer loses.** One BUSTLE task (`extractUrl2`) and four SyGuS tasks were solved by the plain
  search and missed by some scorer runs; on three of them a scorer run hit the memory cap.

**Published numbers, as context only.** CrossBeam's paper reports, at 30 s of wall-clock time on its own machines,
26 of 38 and 65 of 89 for BUSTLE's baseline enumeration in Java, and 32 of 38 and 80 of 89 for BUSTLE with its
learned model; CrossBeam itself (Python) 26.6 and 65.2. Here, in 30 CPU seconds on one core with 3 GB, the plain
search solves 30 and 68, and the scorer 34.7 and 72.0 (mean of three runs). The machines, clocks, memory and
implementations differ, so this is no ranking: it says only that the C port of the baseline order is in the same
range as the published baseline, and that on SyGuS the BUSTLE model's published result is about 8 tasks above the
scorer's here.

## What this does and does not show

- The scorer, trained only on synthetic tasks, transfers to tasks people wrote in a language it was not designed
  for: ahead per CPU second at small budgets on both sets (S1, S2). At the registered primary budget, 30 s, no test
  passes after correction.
- "Solved", the measure BUSTLE and CrossBeam report, overstates the gain: on the one set with held-out examples
  the scorer's lead in right programs at 30 s is +3.5 points with an interval from −7 to +15.
- The sets are small (38 and 89 tasks); intervals are about ±10 points wide.
- BUSTLE's and CrossBeam's own models were not run. The registered ablation with the SyGuS files' grammar
  constants, If built from partial fits, and curried projections were not done.
- Deviations: the memory cap of amendment 1 (counts of solved tasks of the killed run were seen before it, no
  programs); the development runs stopped at 10 s, so the 30 s forecasts used 10 s numbers.

# After study 29: two kill-tests from an outside review (exploratory, 2 December)

An outside review proposed two cheap tests, each with a kill criterion fixed before running it. Both were run on
development data only (seed 100) and both missed their bar, so neither part goes into the system.

- **Partner look-up on bit-vectors** (`src/killtest2.py`, `results/killtest2.json`). Each new value a looks up
  the value b with XOR(a, b), ADD(a, b) or SUB = the target on every example; if b is stored and the lines fit,
  the program is found at once (`xe_set_partner`, off by default; the bit-vector vocabulary supplies the
  inverses). On 40 five-line development tasks, three runs each, it found the program in 48 of 120 runs, but the
  plain search with it was only +4.2 points ahead at 1 s and at 3 s (−2.5 to +11.7); the bar was more than +10.
  With the scorer: −1.7 and +2.5. **Dropped.**
- **Information-type value features** (`src/killtest1.py`, `results/killtest1.json`): whether no function of the
  value alone can give the target (two examples with equal value and different target), which target bits are a
  function of value bits, a consistent element map, shared elements and runs, and length relations, added to the
  69 universal features. Held-out AUC on the vocabulary's own traces: integer lists 0.832 → 0.839, strings 0.931
  → 0.933, bit-vectors 0.790 → 0.818 (+0.029; the bar was +0.05). Trained on the two other vocabularies: 0.787 →
  0.790, 0.889 → 0.874, 0.666 → 0.705 (not up in all three, the other bar). **Dropped**, though the bit-vector
  gain is the largest any feature change has given there.

# Study 29: the scorer against simple learned baselines, alternation, pooled scorers on equal terms, and engine fixes (`xe.c`, `run29.py`, `analyze_study29.py`)

Registered before any test task existed: [docs/prereg_study29.md](docs/prereg_study29.md) (commit `a31d735`).
Raw results: `results/results29_*_test29*.json`; analysis: `results/analysis29_test29.json` and `.txt`;
overlap check: `results/overlap29_test29.json`. Checks of the code: `src/test_xe.py`.

![Share right per CPU second on the three hard cells](docs/study29.png)

*Share of the 100 test tasks of each hard cell right within the CPU budget, mean of three runs (three function
orders, each with its own training seed). The scorer (blue) against the plain search, the two learned priors and
alternation. a: 6-line integer lists; b: 6-line strings; c: 5-line bit-vectors.*

Study 28's scorer (`gen`) beat the plain search on strings and integer lists. Outside reviews asked whether it
beats anything that learns something simpler, whether the plain and scored orders can be combined, whether the
pooled scorer lost only for lack of its own data, and pointed at faults in the engine. Same vocabularies, cells
and scorers as study 28, on 600 new tasks (seed 35), every timed run alone on the machine.

**New arms.** `static`: function costs and order from how often each function occurs in the training programs
(a fixed prior). `t0`: the same from per-task probabilities that each function is in the program, predicted from
the examples before the search starts by boosted trees (the DeepCoder idea; its prediction time, 1-9 ms, is
charged). `gen_static`: the scorer with `static`'s costs. `alt`: the plain and the scored order in two threads
taking turns over one value store. `uni_m`, `pool`, `pool3`, `pool3_id`, `loo3`: universal scorers on the
vocabulary's own rows only, matched to what it gives the pool; on all three vocabularies; with three times the
trees; with the vocabulary as a feature; and on the two other vocabularies only. Computed from the runs:
`portfolio` (plain and scorer with separate stores sharing the CPU equally) and `plain_nr`, `gen_nr` (the runs
without the restart below).

**Engine changes, made before the registration.** Exact pair filters: argument pairs the candidate test would
reject unrun are not looked at; candidates, values and programs are unchanged (checked), and the same work takes
0.99-1.03 times the CPU in the hard cells, 1.09-1.45 in the 5-line integer-list and string cells, 1.8 and 19.6 in
the 4-line bit-vector cells (`results/audit29b_*.json`). A restart: the value store keeps each value's first
derivation, and development showed that this makes the search incomplete (it went through every candidate
without a fit on 5 of 30 five-line integer-list tasks that have five-line programs): a value first found from
other lines cannot share lines with the rest of the program. Keeping a copy of a value found again with as many
or fewer, but other, lines fixes most of it but slows the hard cells badly, so it is used only when a search runs
out. Alternation was first written as whole-bucket turns in one thread; a review showed, and the code confirms,
that the scored half then only met candidates the plain half had already run, so it was rewritten in threads
before registering.

## Result (share right, percent; 100 tasks per row; mean of three runs)

| tasks | budget | `plain` | `static` | `t0` | `gen` | `gen_static` | `alt` | `portfolio` |
|---|---|---|---|---|---|---|---|---|
| integer lists, 6 lines | 1 CPU s | 0.0 | 0.0 | **5.3** | 4.3 | 4.7 | 3.3 | 2.3 |
| integer lists, 6 lines | 3 CPU s | 0.7 | 3.0 | 10.7 | 18.3 | **20.0** | 9.7 | 6.7 |
| strings, 6 lines | 1 CPU s | 1.7 | 4.0 | 3.7 | **33.0** | 24.3 | 19.7 | 23.7 |
| strings, 6 lines | 3 CPU s | 17.0 | 16.3 | 17.7 | **43.7** | 36.3 | 35.3 | 38.7 |
| bit-vectors, 5 lines | 1 CPU s | 18.0 | 19.0 | **20.0** | 17.7 | 15.0 | 8.0 | 10.7 |
| bit-vectors, 5 lines | 3 CPU s | 31.0 | 30.3 | 34.3 | **36.3** | 33.7 | 28.0 | 31.3 |
| integer lists, 5 lines | 3 CPU s | 83.3 | 73.3 | 80.7 | 85.3 | 83.0 | 81.7 | **85.7** |
| strings, 5 lines | 3 CPU s | 68.0 | 63.7 | 62.7 | 69.7 | 64.0 | 66.3 | **70.0** |
| bit-vectors, 4 lines | 3 CPU s | 81.3 | 79.3 | 77.3 | 81.0 | 79.0 | 81.3 | **85.0** |

Pooled scorers on the hard cells, 3 CPU s: integer lists `uni_m` 9.3, `pool` 6.3, `pool3` 7.0, `pool3_id` 6.7,
`loo3` 8.3; strings 33.7, 26.3, 31.7, 31.7, 26.3; bit-vectors 29.7, 32.0, 30.7, 31.3, 31.7.

**Primary tests** (the scorer against each learned prior at 3 s on the hard cells, Holm over the six):

| test | cell | difference | 95% interval | p | verdict | forecast |
|---|---|---|---|---|---|---|
| P1 `gen` − `static` | integer lists 6 | +15.3 | +9.0 to +22.0 | 0.0002 | **`gen` ahead** | inconclusive |
| P2 `gen` − `static` | strings 6 | +27.3 | +18.3 to +36.7 | 0.0002 | **`gen` ahead** | inconclusive |
| P3 `gen` − `static` | bit-vectors 5 | +6.0 | +1.0 to +11.3 | 0.024 | inconclusive (Holm) | inconclusive |
| P4 `gen` − `t0` | integer lists 6 | +7.7 | +0.0 to +15.3 | 0.048 | inconclusive (Holm) | `gen` ahead |
| P5 `gen` − `t0` | strings 6 | +26.0 | +17.0 to +35.0 | 0.0002 | **`gen` ahead** | inconclusive |
| P6 `gen` − `t0` | bit-vectors 5 | +2.0 | −6.0 to +9.7 | 0.60 | inconclusive | inconclusive |

31 of the 51 registered tests came out as forecast; 2 of the 6 primary ones. Development had 30 tasks per cell,
so most forecasts were "inconclusive" and 100 tasks resolved several of them.

## What else the data shows (registered tests other than the primary ones)

- **Replication of study 28.** `gen` − `plain` at 3 s: +17.7 (integer lists), +26.7 (strings), **+5.3 on
  bit-vectors (+0.7 to +10.0)**, the first time the scorer is ahead on bit-vectors at 3 s; at 1 s it is not
  (−0.3).
- **The learned priors alone barely help.** `static` − `plain` at 3 s is +2.3, −0.7 and −0.7 (all inconclusive).
  `t0` − `plain` is +10.0 on integer lists (ahead) and +0.7, +3.3 elsewhere. On 6-line integer lists `t0` is the
  best arm at 1 s (5.3 against `gen`'s 4.3) but well behind at 3 s.
- **The prior adds nothing to the scorer.** `gen_static` − `gen`: +1.7, −7.3 (strings, interval touching 0),
  −2.7.
- **Alternation does not pay, in either form.** `alt` − `gen`: −8.7, −8.3, −8.3 (all `gen` ahead). The
  computed portfolio is behind `gen` on every hard cell (−11.7, −5.0, −5.0) but ahead of `plain` on integer
  lists (+6.0) and strings (+21.7), and the best arm on the three easier cells at 3 s, by 0.3-3.7 points.
- **The restart recovers what the store lost.** `plain` − `plain_nr` at 3 s on the easier cells: +2.0, +3.3,
  +4.3; `gen` − `gen_nr`: +2.0, +3.0, +3.0 (all ahead). 1-13% of runs there went through every candidate
  without a fit; none in the hard cells, where every run hits the time limit first.
- **Pooling still costs, with equal own data.** `pool` − `uni_m`: −3.0 (integer lists) and −7.3 (strings), both
  `uni_m` ahead, +2.3 on bit-vectors. Three times the trees help on strings (+5.3) only; the vocabulary as a
  feature adds nothing (−0.3, 0.0, +0.7). The scorer trained on the two other vocabularies beats the plain search
  again: +7.7 (integer lists) and +9.3 (strings), 0.7 on bit-vectors. The vocabulary's own generated relations
  (`gen`) remain best: 18.3 and 43.7 against `uni_m`'s 9.3 and 33.7.
- **How much faster.** On the tasks among the first 30 of each hard cell that `gen` (order 1) gets right within
  3 s (7, 13, 13 tasks), the plain search, given up to 30 s, takes a median of at least 7.3 times as long on
  integer lists, 18.6 on strings and 2.8 on bit-vectors (one task each in the first two not right within 30 s).
  On the same 30 tasks (order 1) the plain search with 30 s gets 20, 18 and 25 right, against `gen`'s 7, 13
  and 13 with 3 s: ten times the time more than makes up for the scorer. `gen` was not run at 30 s.
- **Wrong fits.** 10-43% of the programs that fit the five examples are wrong on fresh inputs (strings, 6 lines:
  37-43%). More search finds more programs, not more right ones.
- **No test program is a training program in disguise.** None of the 600 test programs computes the same
  function as any training program of seeds 32-34 (40 inputs, confirmed on 500).

## What this does and does not show

- On 6-line strings and integer lists the scorer beats both priors that a learner could pick up more cheaply,
  by 15-27 points at 3 s, except `t0` on integer lists, where the 7.7-point lead does not survive the correction.
  So the gain is not only "learn which functions are common", nor only "guess the functions from the examples".
- On bit-vectors nothing beats anything by much: the best arm is 5 points above the plain search at 3 s and none
  is ahead at 1 s.
- Combining the plain and scored orders, by turns over one store or by sharing the CPU, does not keep the
  scorer's gains; it is a hedge only where the scorer gains little (the easier cells).
- One scorer for several vocabularies is still worse than each vocabulary's own, now with equal own rows and
  more trees, but trained without the vocabulary it still helps on the two where the method helps at all.
- The first-derivation store was a real flaw of studies 25-28's search (2-4 points on the easier cells); the
  restart fixes it without cost in the hard cells. Study 28's comparisons are unaffected in direction: both arms
  had the flaw.
- These are still random programs from each vocabulary's own generator, not tasks people wrote. Study 30
  (BUSTLE and SyGuS string tasks) is the test on tasks people wrote.

**Deviations.** The machine restarted twice during the test runs (about 01:30 and 03:11); the runs resumed from
their result files, which are saved every ten tasks, so some tasks ran again from the start; the second restart
was noticed only at 05:00. A one-minute clone of the CrossBeam repository ran beside the pooled-scorer runs at
07:37. Nothing else ran beside the timed runs.

# Study 28: the method in three new vocabularies, and one scorer for all (`xe.c`, `run28.py`, `analyze_study28.py`)

Registered before any test task existed: [docs/prereg_study28.md](docs/prereg_study28.md) (commit
`afa2c03`). Raw results: `results/results28_*_test28_*.json`, `results/summary_study28.json`,
`results/analysis_study28_output.txt`; checks after the test: `results/check28.json` (`src/check28.py`).
Checks of the code: `src/test_xe.py`.

![Share right per CPU second on the hardest cell of each vocabulary](docs/study28.svg)

Studies 26 and 27 were one vocabulary, DeepCoder's 38 functions on short integer lists. Here the search of
studies 25-27 is rebuilt as one engine, `xe.c`, into which a vocabulary is plugged at compile time. On the
DeepCoder language it reproduces `oeg.c` and `oe.c` exactly. Three new vocabularies, each with a C
interpreter checked against a Python one:

- **`il`, integer lists** with values up to ±10,000 and a new function set (prefix sums, differences, last
  digit, every other element, argmax, unique, take, add to each, zip, concatenate; 38 functions).
- **`st`, strings** of up to 24 characters (case, words, text before and after a comma, dash, @ or dot,
  digits only, initials, left, right, find, joins; 38 functions).
- **`bv`, 32-bit bit-vectors** (not, negate, shifts, lowest set bit, popcount, and, or, xor, add, multiply,
  unsigned min; 30 functions; nothing crashes).

The method is the same in each, with every choice redone on the vocabulary's own development seed. Relations
come from the target passed through each one-argument function, compared with a new value by one generic
set of 22 comparisons for sequences and numbers. 16 of them come from study 27. Six were added in this study,
after the three vocabularies were chosen: has suffix, part of, contains, and three bit comparisons. On
bit-vectors only six comparisons apply at all, and three of those are the new bit comparisons. Five arms in
one binary:

- **`plain`**: no learning.
- **`gen`**: 64 trees on the 50 generated relations with the most gain, and the function that made the value.
- **`uni`**: 64 trees on 69 vocabulary-free features (each comparison on the target itself, and its maximum
  and mean over the transformed slots), trained on the vocabulary's own traces.
- **`uni_pool`**: the same features, trained on the traces of all three vocabularies: one scorer for all.
- **`uni_loo`**: the same, trained on the other two vocabularies only, so the vocabulary is never seen.

Tasks: 600 new ones (seed 31): random programs of the vocabulary's functions, with 5 examples drawn from its
input sampler, certified to need their length, and judged on 20 fresh inputs each. They are not tasks people
wrote; the string inputs have the shapes of spreadsheet text, the programs do not. Per vocabulary, 100 at the
length where the plain search mostly had not finished within a second in development (`il` and `st`: 6 lines,
`bv`: 5), and 100 one line shorter. Training seeds 32, 33, 34, one per run, three runs. The cells are not
matched in difficulty. Within 3 s the plain search gets 30.7% of the 5-line bit-vector tasks right, against
11.0% on strings and 0.3% on integer lists. A 6-line bit-vector calibration was started twice and never
finished: one was stopped by a machine restart, one by me once 5 lines met the rule.

## Result (share right, percent; 100 tasks per row; mean of three runs)

| tasks | budget | `plain` | `gen` | `uni` | `uni_pool` | `uni_loo` |
|---|---|---|---|---|---|---|
| strings, 6 lines | 1 CPU s | 0.0 | **31.7** | 25.0 | 11.3 | 3.0 |
| strings, 6 lines | 3 CPU s | 11.0 | **46.3** | 38.0 | 26.0 | 17.7 |
| strings, 5 lines | 0.1 CPU s | 4.3 | **38.3** | 26.0 | 16.0 | 4.0 |
| strings, 5 lines | 1 CPU s | 58.3 | **59.7** | 57.7 | 56.7 | 52.0 |
| integer lists, 6 lines | 1 CPU s | 0.0 | **6.3** | 5.3 | 2.0 | 2.3 |
| integer lists, 6 lines | 3 CPU s | 0.3 | **20.3** | 12.7 | 7.0 | 8.0 |
| integer lists, 5 lines | 0.1 CPU s | 1.7 | **21.0** | 10.7 | 8.3 | 9.3 |
| integer lists, 5 lines | 1 CPU s | **68.3** | 62.0 | 61.7 | 62.3 | 58.3 |
| bit-vectors, 5 lines | 1 CPU s | **20.3** | 19.7 | 12.0 | 8.0 | 11.0 |
| bit-vectors, 5 lines | 3 CPU s | 30.7 | **33.3** | 29.7 | 30.3 | 30.3 |
| bit-vectors, 4 lines | 0.1 CPU s | **54.0** | 45.0 | 41.0 | 38.7 | 37.3 |
| bit-vectors, 4 lines | 1 CPU s | 74.0 | **76.0** | **76.0** | 75.7 | 71.3 |

| test | difference | result | forecast |
|---|---|---|---|
| ST1 | strings, 6 lines, 1 s: `gen` − `plain` | +31.7 (+24.3 to +39.3): **`gen` ahead** | ahead |
| ST2 | strings, 6 lines, 3 s: `gen` − `plain` | +35.3 (+27.0 to +43.7): **`gen` ahead** | ahead |
| ST3 | strings, 5 lines, 1 s: `gen` − `plain` | +1.3 (−4.3 to +7.0): inconclusive | ahead (missed) |
| ST4 | strings, 6 lines, 3 s: `uni_loo` − `plain` | +6.7 (+1.7 to +11.7): **`uni_loo` ahead** | inconclusive (missed) |
| ST5 | strings, 6 lines, 3 s: `uni_pool` − `uni` | −12.0 (−18.0 to −6.3): **`uni` ahead** | inconclusive (missed) |
| ST6 | strings, 6 lines, 3 s: `gen` − `uni` | +8.3 (+2.0 to +14.7): **`gen` ahead** | inconclusive (missed) |
| IL1 | integer lists, 6 lines, 1 s: `gen` − `plain` | +6.3 (+2.7 to +10.3): **`gen` ahead** | ahead |
| IL2 | integer lists, 6 lines, 3 s: `gen` − `plain` | +20.0 (+13.3 to +27.0): **`gen` ahead** | ahead |
| IL3 | integer lists, 5 lines, 1 s: `gen` − `plain` | −6.3 (−11.3 to −2.0): **`plain` ahead** | inconclusive (missed) |
| IL4 | integer lists, 6 lines, 3 s: `uni_loo` − `plain` | +7.7 (+3.7 to +12.0): **`uni_loo` ahead** | ahead |
| IL5 | integer lists, 6 lines, 3 s: `uni_pool` − `uni` | −5.7 (−9.7 to −2.0): **`uni` ahead** | `uni` ahead |
| IL6 | integer lists, 6 lines, 3 s: `gen` − `uni` | +7.7 (+3.7 to +12.0): **`gen` ahead** | inconclusive (missed) |
| BV1 | bit-vectors, 5 lines, 1 s: `gen` − `plain` | −0.7 (−6.3 to +5.3): inconclusive | inconclusive |
| BV2 | bit-vectors, 5 lines, 3 s: `gen` − `plain` | +2.7 (−2.0 to +7.3): inconclusive | `plain` ahead (missed) |
| BV3 | bit-vectors, 4 lines, 1 s: `gen` − `plain` | +2.0 (−2.7 to +7.0): inconclusive | inconclusive |
| BV4 | bit-vectors, 5 lines, 3 s: `uni_loo` − `plain` | −0.3 (−4.0 to +3.3): inconclusive | inconclusive |
| BV5 | bit-vectors, 5 lines, 3 s: `uni_pool` − `uni` | +0.7 (−3.3 to +4.7): inconclusive | inconclusive |
| BV6 | bit-vectors, 5 lines, 3 s: `gen` − `uni` | +3.7 (−1.3 to +8.7): inconclusive | inconclusive |

Eleven of the eighteen went as forecast. Development (60 tasks per cell, one run) was too small to see
differences of 6-12 points: five of the seven misses are differences it had called inconclusive and the
test found, three of them in the direction development had pointed.

## What else the data shows (no pass mark; `results/check28.json`)

- **Each run on its own.** ST1, ST2, IL2 and IL4 hold in each of the three runs. IL1 holds in two (the first
  run's interval touches zero), IL5, IL6 and ST5 in two, ST4 and ST6 in one. No bit-vector test moves away
  from zero in any run.
- **Bit-vectors: ahead per line, level per second.** Within 10 million executed lines `gen` is 11.3 points
  ahead of `plain` on 5-line tasks (+6.0 to +17.0), and within a million lines 15.7 ahead on 4-line tasks.
  Per CPU second that disappears. A bit-vector line is so cheap that the plain search runs 8.2 million of them
  a second, against 5.3 million with the scorer. On integer lists a line costs about three times as much
  (2.7 million a second), and on strings the plain search runs 5.5 million.
- **On the shorter cells the scorer is far ahead early and level or behind later.** At 0.1 s it is ahead on
  strings (+34.0) and integer lists (+19.3). From 1 s it is level on strings and bit-vectors, and behind on
  integer lists: 6.3 points at 1 s, 7.3 at 3 s. Over the 300 task-runs of 5-line integer lists at 1 s, the
  scorer lost 22 that the plain search got right and won 3. In 17 of the 22 it had found nothing yet: its
  penalties pushed the needed values back. In 5 it stopped on a program that fits but is wrong, in 4 of those
  before the plain search found its right one. So the loss is mostly misranking, not overfitting.
- **Speed.** Executed lines per CPU second: strings `plain` 5.5 million, `gen` 1.8, the universal arms
  1.2-1.4; integer lists 2.7, 2.2, 1.3-1.4; bit-vectors 8.2, 5.3, 4.7-5.1.
- **Scorers.** Held-out AUC on the training traces: `gen` 0.856-0.878 (integer lists), 0.946-0.954
  (strings), 0.864-0.895 (bit-vectors); `uni` 0.841-0.858, 0.943-0.950, 0.815-0.854. Trained without the
  vocabulary, on its traces: 0.772-0.797, 0.852-0.883, 0.667-0.699. Of the 50 relations, 30 (integer lists),
  23 (strings) and 38 (bit-vectors) were chosen on all three training seeds.
- **Fits that are wrong on fresh inputs, within 3 s, per cell** (`plain` / `gen`). Strings: 6 lines 45% / 32%,
  5 lines 34% / 33%. Integer lists: 6 lines — (one fit) / 33%, 5 lines 21% / 25%. Bit-vectors: 5 lines
  38% / 38%, 4 lines 21% / 19%. So a fifth to almost half of the programs that fit are wrong, depending on
  the vocabulary and length. The scorer's share is not higher than the plain search's, except on 5-line integer
  lists (+4 points). Every cell, budget and arm is in `results/analysis_study28_output.txt` (fits in brackets).
  Five examples do not pin down many of these programs.

## What this does and does not show

- **Which vocabulary gains most: strings.** On 6-line string tasks the scorer on generated relations gets
  31.7% right within one CPU second where the plain search gets none, and 46.3% against 11.0% within three, in
  every run. That is larger than any gain measured on DeepCoder (at most +16.0 at 1 s, study 27's H13). The
  plain search does about equally badly on both: 0, 0, 0 and 11.0% right at 0.1, 0.31, 1 and 3 s on strings,
  against 0, 0, 0 and 10.0% on DeepCoder's 6-line tasks. Averaged over those four budgets, the scorer adds
  21.2 points on strings against 6.8 (generated relations) and 10.4 (hand-written) on DeepCoder. Integer lists with
  large values gain on 6-line tasks (+6.3 at 1 s, +20.0 at 3 s). Bit-vectors do not gain per CPU second.
- **Where it does not pay, and why.** The scorer pays when a line is expensive compared with scoring a value
  and the plain search has not finished. On 5-line bit-vector tasks a line is cheap, so the plain search
  out-runs the scorer, although per executed line the scorer is ahead there too. Development had forecast a
  loss there (BV2); the test shows a draw. This is shown for 5 lines only. On longer bit-vector tasks, where
  the plain search would not finish, the advantage per line could turn into one per second; that is
  untested.
- **No hybrid is needed, in the form tested.** One scorer trained on all three vocabularies is worse than
  each vocabulary's own scorer on the same features: by 12.0 points on strings and 5.7 on integer lists, level
  on bit-vectors. Both arms use the same features, so this is the cost of pooling, not of the features. One
  caveat: the pooled scorer took the same number of rows from each vocabulary, as many as bit-vectors had.
  That is 53% of the integer-list rows and 86-92% of the string rows the vocabulary's own scorer used, so
  on integer lists part of the gap may be less data. A hybrid of shared features plus the vocabulary's own
  relations was not tested.
- **But the vocabulary-free features carry to a vocabulary never seen.** Trained only on the other two
  vocabularies, the scorer still beats the plain search on 6-line tasks at 3 s on integer lists (+7.7, every
  run) and strings (+6.7, one run of three on its own), and draws on bit-vectors. A new vocabulary therefore
  gets something from a scorer trained elsewhere, before it has any traces of its own. Trained on its own
  traces it gets much more.
- **The vocabulary's own relations beat the vocabulary-free features**, by 7.7 (integer lists) and 8.3 points
  (strings), and are faster.
- **Scope.** Three vocabularies built for this study, each with an input sampler of its own design, and
  generated tasks; values and strings are short. The 22 comparisons were chosen by hand once, for sequences
  and numbers in general. Nothing is new in principle: BUSTLE learned a value scorer for bottom-up search
  over string programs with a neural model ([prior work](docs/prior_work.md)); here it is 64 small trees in C,
  measured per CPU second against the same search without it.
- **One deviation from the registration.** In the test, two bit-vector runs hung on 4-line tasks. The search
  rejected candidates with too many lines without ever reading the clock, so the 3-second limit never fired
  (one run had already gone 60 s, the two hung ones about 40 minutes). The clock is now read every 4,096
  rejections too (`xe.c`, commit `f8a2b2f`). That changes only when a search stops, and only after its limit,
  so no registered measure of a finished run changes. Rerun with the fix, 92 of 92 finished runs came out
  identical. The runs already in the result files were kept, and the two hung tasks were run again. The same
  flaw in `oeg.c` let runs in studies 26 and 27 overrun by at most 1.7 s; no test run of studies 26-28 found
  a program after its 3 seconds, so no reported figure changes. The machine restarted twice during development (not during the test); every step resumes
  from its files.

## Audit after the test (1 December, afternoon)

Three outside reviews of the write-up asked ten questions; the answers, with numbers, are in
[docs/review_check.md](docs/review_check.md). What changed above: the 22 comparisons and the cells
(not matched in difficulty, 6-line bit-vectors never calibrated), the per-cell fits that are wrong, the
cause of the loss on 5-line integer lists, the pooled scorer's smaller share of integer-list rows, the
DeepCoder comparison on equal footing. A new measurement (`src/audit28.py`, `src/audit28b.py`,
`results/audit28_*.json`, `results/audit28b_*.json`) covers argument pairs that are skipped or rejected
without running a line. The engine's pools are indexed by priority, not by line count, so the search
looks at such pairs. On the hard cells they take at most 1.1% of the CPU time in either arm, so the main
results are not distorted by them. On the shorter cells they take a lot: 5-line integer lists 16%
(`plain`) against 29% (`gen`), 5-line strings 38% against 41%, 4-line bit-vectors 59% against 60%. On
5-line integer lists this waste is part of the scorer's loss. The hang of the test came from that loop, on
4-line bit-vectors. Rerun with a fixed order, 219 of 221 runs that
fit before 2.5 s reproduced the test's line count at the fit exactly. The other 2 ended near the time
limit, where the machine's load can decide whether a fit comes in time; a second rerun reproduced
those as well.

Reproduce: `scripts/run_study28.sh`, then `python3 src/check28.py` and `python3 src/chart_study28.py`.

# Study 27: relations made from the language, inside the fast search (`oeg.c`, `run27.py`, `analyze_study27.py`)

Registered before any test task existed: [docs/prereg_study27.md](docs/prereg_study27.md) (commit
`40b199d`). Raw results: `results/results27_test27_*.json`, `results/summary_study27.json`,
`results/analysis_study27_output.txt`; checks after the test: `results/check27.json`
(`src/check27.py`). Checks of the code: `src/test_oeg.py`.

![Share right per CPU second for the plain search and the two value scorers, on three kinds of task](docs/study27.svg)

Study 26's value scorer read 50 relations written by hand for this language. Here the system makes
its relations from the language. The target is passed through each of the language's 30
one-argument functions on lists (and kept as it is). A new value is then compared with each result by
16 generic comparisons of lists and numbers: equal, same length, same multiset, set within, prefix,
suffix, share of equal positions, occurs in, is the length of, smaller, larger, and so on. That gives
292 relations, computed in C on the same 8-bit cells. For each training seed the 50 with the most
gain in boosted trees fitted on the search's traces are kept, and the scorer is again 64 trees of
depth 4. The comparisons were chosen by hand once, so "no relation written for this language" is
accurate and "nothing hand-written" is not. All five arms run in the same binary:

- **`plain`**: no learning.
- **`val_hand`**: study 26's scorer (hand-written relations and the function that made the value).
- **`val_gen`**: the 50 generated relations and the function that made the value.
- **`val_genx`**: the 50 generated relations alone.
- **`guide+val_hand@g025`**: study 26's guide on top of `val_hand`, with its function costs scaled by
  0.25 (in study 26 they ran from 1 to 7 a line; now a function costs 1 unless the guide gives it
  less than 1.8%, and at most 4). Its time per task counts against the budget.

Tasks: 450 new ones (seed 30), with 5 examples and certified to need their length: 150 that need 6
lines, 150 that need 5, and 150 that need 6 with the benchmark's habits. Training seeds 27, 28, 29,
one per run, three runs.

## Result (share right, percent; 150 tasks per row; mean of three runs)

| tasks | budget | `plain` | `val_hand` | `val_gen` | `val_genx` | `guide+val_hand@g025` |
|---|---|---|---|---|---|---|
| 6 lines | 0.31 CPU s | 0.0 | 6.2 | 4.0 | 2.4 | **8.9** |
| 6 lines | 1 CPU s | 0.0 | 16.0 | 10.7 | 5.1 | **20.0** |
| 6 lines | 3 CPU s | 10.0 | 28.4 | 21.6 | 16.4 | **30.0** |
| 6 lines, benchmark's habits | 1 CPU s | 1.1 | **20.7** | 15.6 | 6.7 | 20.0 |
| 6 lines, benchmark's habits | 3 CPU s | 18.7 | **33.8** | 28.0 | 21.6 | 32.2 |
| 5 lines | 0.1 CPU s | 18.2 | **36.9** | 27.6 | 18.9 | 33.1 |
| 5 lines | 1 CPU s | **62.2** | 60.9 | 60.4 | 57.6 | 57.6 |

| test | difference | result | forecast |
|---|---|---|---|
| H1 | 6 lines, 1 s: `val_gen` − `plain` | +10.7 (+6.9 to +14.9): **`val_gen` ahead** | ahead |
| H2 | 6 lines, 1 s, programs that fit: `val_gen` − `plain` | +31.1 (+25.1 to +37.3): **`val_gen` ahead** | ahead |
| H3 | 6 lines, 3 s: `val_gen` − `plain` | +11.6 (+5.8 to +17.6): **`val_gen` ahead** | ahead |
| H4 | 6 lines with the benchmark's habits, 1 s: `val_gen` − `plain` | +14.4 (+9.8 to +19.6): **`val_gen` ahead** | ahead |
| H5 | 6 lines, 1 s: `val_gen` − `val_hand` | −5.3 (−9.1 to −1.8): **`val_hand` ahead** | inconclusive (missed) |
| H6 | 6 lines with habits, 1 s: `val_gen` − `val_hand` | −5.1 (−8.2 to −2.0): **`val_hand` ahead** | `val_hand` ahead |
| H7 | 6 lines, 1 s: `val_gen` − `val_genx` | +5.6 (+2.7 to +8.9): **`val_gen` ahead** | ahead |
| H8 | 6 lines with habits, 3 s: `val_gen` − `val_genx` | +6.4 (+2.7 to +10.4): **`val_gen` ahead** | ahead |
| H9 | 6 lines, 1 s: `guide+val_hand@g025` − `val_hand` | +4.0 (+0.7 to +7.6): **guide + scorer ahead** | inconclusive (missed) |
| H10 | 6 lines with habits, 1 s: the same | −0.7 (−4.0 to +2.7): inconclusive | inconclusive |
| H11 | 6 lines, 3 s: the same | +1.6 (−1.8 to +4.9): inconclusive | ahead (missed) |
| H12 | 5 lines, 1 s: `val_gen` − `plain` | −1.8 (−6.9 to +3.3): inconclusive | `plain` ahead (missed) |
| H13 | 6 lines, 1 s: `val_hand` − `plain` (study 26's G1 again) | +16.0 (+11.1 to +21.3): **`val_hand` ahead** | ahead |

Nine of the thirteen went as forecast. Of the four misses, the generated scorer did worse than
forecast against the hand-written one (H5) and better than forecast against the plain search on
5-line tasks (H12); the scaled guide helped on top of the scorer at 1 s (H9) and not at 3 s (H11),
the reverse of what development showed.

## What else the data shows (no pass mark; `results/check27.json`)

- **Each run on its own.** H1, H2, H3, H4 and H13 hold in each of the three runs. H5 and H6 hold in
  two of three (the third run's interval touches zero), H9 in one of three (all three positive).
- **Speed.** Executed lines per CPU second: `plain` 5.8 million, `val_hand` 4.9, `val_gen` 3.5,
  `val_genx` 4.4. The generated scorer costs about as much per scored value as the hand-written one
  (396,000 against 432,000 values per second) but leads the search to lines that make more new
  values (11.3% of lines against 8.8%), so it runs fewer lines.
- **About half of the gap to the hand-written relations is speed.** At equal executed lines the
  generated scorer is 3.1 points behind on 6-line tasks within 3 million lines (−7.3 to +0.7) and 3.3
  with the benchmark's habits (−6.7 to 0.0), against 5.3 and 5.1 at 1 CPU second. In programs that
  fit it is 7.8 and 6.7 points behind at 3 million lines, so the rest is in what it ranks first.
- **Scorers.** Held-out AUC on the training traces: hand-written 0.908-0.912, generated with the
  function 0.894-0.908, without it 0.863-0.884, all 292 without the function 0.876-0.889. 30 of the
  50 relations were chosen on all three training seeds; 23 of those compare with the target passed
  through a function (for example the share of positions where the value equals the target halved),
  the other 7 with the target itself. Some are the same relation under two names (same length as the
  target and as the reversed target).
- **Shapes, 6-line tasks, 3 s.** Programs that reuse a result: `plain` 5.5, `val_hand` 27.0,
  `val_gen` 18.6; tree-shaped ones: 15.0, 30.0, 24.9.
- **Fits that are right, within 3 s, per cell.** 6 lines: `plain` 34.1%, learned arms 37.9-42.2%;
  with habits: 54.5% against 44.1-48.1%; 5 lines: 66.1% against 63.4-66.0%.

## What this does and does not show

- **Relations made from the language are enough to beat the plain search per CPU second.** On
  6-line tasks the generated scorer is 10.7 points ahead at 1 s, 11.6 at 3 s and 14.4 with the
  benchmark's habits, in every run, with no relation written for this language. This is the
  condition an outside review set before a second vocabulary is worth testing.
- **They are not as good as the hand-written ones.** 5 points behind at 1 s on both kinds of 6-line
  task, about half of it speed and half ranking. Studies 21 to 24 found the same direction (about 3
  points) in the earlier search.
- **Knowing which function made the value matters** for the generated scorer (+5.6 and +6.4).
- **The guide's loss in study 26 was its cost scale.** In development (first set, 40 tasks per
  cell), scaling the guide's costs removed the loss; trying every one-line value first, counting
  shared lines once in the base cost, and a presence-style guide made no difference or made it
  worse. In the test the scaled guide is 4.0 points ahead of the scorer alone on 6-line tasks at 1 s
  (study 26: −6.7), and level at 3 s and with the benchmark's habits.
- **Where the plain search finishes, nothing learned helps.** 5-line tasks at 1 s: `plain` 62.2, the
  learned arms 57.6-60.9 (H12 inconclusive). Development had forecast a clear loss there (−10.8); its
  two sets disagreed (−17.5 and −7.5), and 40 to 80 tasks per cell were too few to forecast this.
- **Scope.** One language, values within ±50, the comparisons chosen by hand, generated tasks.
  Generated relations were also tested in studies 21-24 in the earlier search; what is new here is
  only that they pay inside the fast one. Nothing is new in principle (relations between a value and
  the target computed from the language are what BUSTLE's property signatures do, there with a
  neural model; see [prior work](docs/prior_work.md)).
- **No deviation from the registration.** The registered script made the tasks, guides, traces and
  scorers and ran the test; the code is the registered code (SHA-256 checked after the test). The
  development forecasts came from one run per task, the test has three.

Reproduce: `scripts/run_study27.sh`, then `python3 src/check27.py` and `python3 src/chart_study27.py`.

# Study 26: learned guidance inside the fast search (`oeg.c`, `run26.py`, `analyze_study26.py`)

Registered before any test task existed: [docs/prereg_study26.md](docs/prereg_study26.md) (commit
`f3365b2`). Raw results: `results/results26_test_*.json`, `results/summary_study26.json`,
`results/analysis_study26_output.txt`. Checks: `src/test_oeg.py`.

![Share right per CPU second, with and without learned guidance, on 6-line and 5-line tasks](docs/study26.svg)

Study 25 set a learned search in Python against a plain search in C. This study holds both the language
and the search fixed. `oeg.c` is the bottom-up search of study 25 working through cost buckets, so
that learning can change its order without changing anything else. All four arms run in the same
binary:

- **`plain`**: every function costs 1, no learning.
- **`guide`**: function costs from the per-line guide of studies 16-24. Its time per task (14-21 ms)
  counts against the budget.
- **`val`**: a value scorer, 64 boosted trees of depth 4 on 50 inputs, evaluated in C: relations
  between a new value and the target, and the number of the function that made the value. It
  delays values that look unlike a step towards the target. (Corrected after an outside review: the
  registration says a value's penalty is not passed on to the values built from it. It is, because a
  line is tried in the bucket `cost + prio(arguments)` and a new value's bucket is never below that.
  So a penalty carries down a chain of one-argument lines, and the penalties of two separate
  arguments add up.)
- **`guide+val`**: both.

Tasks: 450 new ones (seed 26), each with 5 examples and certified by the exact search to need its
length. There are 150 that need 6 lines, 150 that need 5, and 150 that need 6 with the benchmark's
habits. The guide and the scorer were trained on generated tasks of at most 5 lines, so the 6-line
tasks also test whether they carry over to longer programs. Each run uses one of three orders of the
functions, and the learned arms use the training seed that goes with it.

## Result (share right, percent; 150 tasks per row; mean of three runs)

| tasks | budget | `plain` | `guide` | `val` | `guide+val` |
|---|---|---|---|---|---|
| 6 lines | 0.31 CPU s | 0.0 | 2.4 | **4.9** | 3.6 |
| 6 lines | 1 CPU s | 0.2 | 8.7 | **14.0** | 7.3 |
| 6 lines | 3 CPU s | 11.6 | 17.1 | **25.3** | 20.9 |
| 6 lines, benchmark's habits | 1 CPU s | 0.9 | 8.2 | **14.0** | 10.0 |
| 6 lines, benchmark's habits | 3 CPU s | 11.6 | 20.2 | **26.7** | 23.6 |
| 5 lines | 0.1 CPU s | 22.2 | 34.9 | **34.9** | 31.6 |
| 5 lines | 1 CPU s | 63.8 | 62.7 | 63.3 | **66.4** |

| test | difference | result |
|---|---|---|
| G1 | 6 lines, 1 s: `val` − `plain` | +13.8 (+9.3 to +18.7): **`val` ahead** |
| G2 | 6 lines, 1 s: `guide+val` − `plain` | +7.1 (+3.8 to +10.7): **`guide+val` ahead** |
| G3 | 6 lines, 1 s: `guide` − `plain` | +8.4 (+4.9 to +12.4): **`guide` ahead** |
| G4 | 6 lines, 3 s: `val` − `plain` | +13.8 (+7.1 to +20.7): **`val` ahead** |
| G5 | 6 lines with the benchmark's habits, 1 s: `val` − `plain` | +13.1 (+8.9 to +17.8): **`val` ahead** |
| G6 | 5 lines, 0.1 s: `val` − `plain` | +12.7 (+6.4 to +18.9): **`val` ahead** |
| G7 | 5 lines, 1 s: `val` − `plain` | −0.4 (−5.1 to +4.4): inconclusive |
| G8 | 6 lines, 1 s, programs that fit: `val` − `plain` | +36.9 (+30.2 to +43.6): **`val` ahead** |
| G9 | 6 lines, 1 s: `guide+val` − `val` | −6.7 (−11.3 to −2.2): **`val` ahead** |

Eight tests went as forecast from development. G9 had been forecast inconclusive: adding the guide to
the scorer makes it worse.

## What else the data shows (no pass mark)

- **Cost of the scorer.** The plain search runs 5.5 million lines per CPU second, `val` 4.8 million,
  and `val` scores 436,000 new values per second. Learning costs 12% of the speed here, against a
  factor of 700 in study 25.
- **The same holds per executed line.** Within 10 million lines, 6-line tasks: `plain` 4.9%, `guide`
  10.7%, `val` 23.3%.
- **Shapes.** On 6-line tasks the scorer helps programs that reuse a result (7.9% → 20.8% within 3 s)
  and tree-shaped ones (15.7% → 30.5%).
- **Fits that are right.** Pooled over the three cells, 57.8% for `plain` and 53.4-53.6% for the
  learned arms (within 3 s). Within each cell the scorer is not less precise: 41.1% against 38.2% on
  6-line tasks, 43.8% against 42.5% with the benchmark's habits, 67.6% against 68.6% on 5-line tasks.
  The pooled gap comes from where the fits are: most of `plain`'s are on the easier 5-line tasks (a
  Simpson's paradox, pointed out by an outside review).

## What this does and does not show

- **Inside the same fast search, learning pays per CPU second** where the plain search has not yet
  finished: on tasks that need six lines the value scorer is 13.8 points ahead at 1 s and at 3 s,
  and 13.1 with the benchmark's habits. It never saw a 6-line task in training. Study 25's verdict
  (a plain enumerator beats the learned search on CPU time) was a verdict on putting learning in the
  wrong place: per line, in Python, with 600 trees.
- **Where the plain search finishes, learning buys only speed.** On 5-line tasks the scorer is 12.7
  points ahead at 0.1 s and level from 1 s.
- **The two kinds of guidance do not add up on 6-line tasks.** The guide alone helps (+8.4), but on
  top of the scorer it costs 6.7 points. Its time is not the reason: the gap is the same without the
  guide's time (−6.4) and at equal executed lines (−6.6). On 5-line tasks the two together are 3.1 to
  4.8 points ahead of the scorer alone. The likely causes are in the search (an outside review): the
  function costs (1 to 7 a line) outweigh the scorer's penalty (0 to 8 a value), a value keeps the
  line count of its first derivation, so a cheap chain can shadow an expensive single line, and
  the guide never saw a line beyond the fifth. Study 27 tests them. (Study 27: only the
  cost scale mattered; scaled by 0.25 the guide adds 4.0 points on top of the scorer.)
- **The levels are still low.** One in four 6-line tasks is right within 3 s, and about half the
  programs that fit five examples are wrong. Choosing among fits is still open.
- **Scope.** One language, generated tasks, values within ±50. The arm with generated relations and
  the regime with larger values, both proposed in the review, were not built. A value scorer guiding
  a bottom-up search is what BUSTLE does with a neural model
  ([prior work](docs/prior_work.md)); here it is 64 trees, and nothing is new in principle.
- **Two deviations from the registration.** (1) One line was added to `oeg.c` after the registration.
  The first test run stopped at its own check: the `guide` arm had returned a 6-line program ending
  in LAST for a task whose outputs were one-element lists, because a number and a one-element list
  have the same cells. A last line must now have the output's type, as in `oe.c`. Every test run was
  restarted with the fix, nothing from before it was kept, and `test_oeg.py` checks it. (2) The runs
  were started by `scripts/run_study26b.sh`, because the registered script started a run as soon as a
  guide's predictions existed, before its timing file (two runs failed on the missing file). Tasks,
  guides, traces and scorers come from the registered script. The development figures in the
  registration were made before the fix. That bug could only produce a wrong program, which the
  check would have stopped, so they differ at most in the count of executed lines.

Reproduce: `scripts/run_study26.sh` (tasks, guides, traces, scorers), then `scripts/run_study26b.sh`,
`python3 src/analyze_study26.py` and `python3 src/chart_study26.py`.

# Study 25: a plain enumerator against the learned search (`oe.c`, `run25.py`, `analyze_study25.py`)

Registered before any test task existed: [docs/prereg_study25.md](docs/prereg_study25.md) (commit
`e2a0a56`). Raw results: `results/results25_test_*.json`, `results/summary_study25.json`,
`results/analysis_study25_output.txt`; the benchmark, described only: `results/exedec25_summary.json`.
Checks: `src/test_oe.py`.

![Share right on tasks that need five lines, per CPU second and per executed line](docs/study25.svg)

Studies 11 to 24 compared learned searches with each other. This study compares the system of study
24 with the standard search that learns nothing: an enumerator that keeps each distinct value once.
It is written in C (`oe.c`); its interpreter agrees with `deepcoder.py` on 152,000 random calls.

- **`bu`** (the baseline): bottom-up, level by level, each value kept once.
- **`exact`**: every program of 1, 2, ... lines, program states kept once. It finds a shortest
  program by construction and certifies the tasks.
- **`none`, `pairs`**: study 24's matched system (guide alone; guide and state model), unchanged.

Tasks: 800 new ones (seed 22) from this project's generator in the benchmark's format, each certified
by the exact search to need its length: 200 each of 4 and 5 lines, as generated in study 24
("bench") and with the benchmark's habits (an input may go unread, an output may equal an input).
Right = solved within the budget by a program that gives the reference program's output on 20 fresh
inputs; mean over three training seeds or three orders of the functions.

## Result (share right, percent; 200 tasks per row)

| tasks | budget | `bu` | `exact` | `none` | `pairs` |
|---|---|---|---|---|---|
| 5 lines | 10,000 executed lines | 0.0 | 0.0 | 0.0 | **11.0** |
| 5 lines | 100,000 executed lines | 0.0 | 0.0 | 0.0 | **30.0** |
| 5 lines | 0.077 CPU s | **23.8** | 1.8 | 0.0 | 3.2 |
| 5 lines | 0.31 CPU s | **44.0** | 12.2 | 0.0 | 10.0 |
| 5 lines | 1 CPU s | **46.3** | 35.0 | 0.0 | 19.0 |
| 4 lines | 10,000 executed lines | 0.0 | 0.0 | 1.5 | **50.2** |
| 4 lines | 0.31 CPU s | 64.5 | **67.5** | 9.8 | 48.7 |
| 5 lines, benchmark's habits | 0.31 CPU s | **53.3** | 13.7 | 0.0 | 10.2 |

CPU time is end to end: the learned arms include the guide's time for one task (7 to 11 ms).

| test | difference | result |
|---|---|---|
| C1 | 5 lines, 0.31 s: `bu` − `pairs` | +34.0 (+27.7 to +40.3): **`bu` ahead** |
| C2 | 4 lines, 0.31 s: `bu` − `pairs` | +15.8 (+9.3 to +22.3): **`bu` ahead** |
| C3 | 5 lines, 10,000 lines: `pairs` − `bu` | +11.0 (+7.5 to +14.7): **`pairs` ahead** |
| C4 | 4 lines, 10,000 lines: `pairs` − `bu` | +50.2 (+43.8 to +56.3): **`pairs` ahead** |
| C5 | 5 lines, 100,000 lines: `pairs` − `bu` | +30.0 (+24.5 to +35.7): **`pairs` ahead** |
| C6 | 5 lines with the benchmark's habits, 0.31 s: `bu` − `pairs` | +43.2 (+36.3 to +49.8): **`bu` ahead** |
| C7 | the same tasks, 100,000 lines: `pairs` − `bu` | +34.0 (+28.3 to +39.5): **`pairs` ahead** |
| C8 | 5 lines: `pairs` at 100,000 lines − `bu` at 0.31 s | −14.0 (−19.8 to −8.2): **`bu` ahead** |

Seven tests went as forecast from development. The eighth (C8) had been forecast inconclusive and came
out clearly against the learned search.

## What else the data shows (no pass mark)

- **Speed.** One executed line costs 46 ns in `bu`, 81 ns in `exact`, 9.4 µs with the guide alone and
  32.5 µs with the state model: `bu` tries about 700 lines for each one `pairs` tries.
- **The benchmark (description only; study 24 searched all its tasks).** `bu` gets 77.3% of the 6,000
  tasks right within 1 s, and 45.0% of the 5-line file. Study 24's matched system got 59.3% and
  10.1% within 10,000 candidates. Across the 4,800 benchmark tasks of 1-4 lines, the exact search was
  never longer than the reference program, and on 75 of them it was shorter.
- **Three examples leave several programs.** Mode C of `oe.c` counts the different programs of the
  shortest length that fit, by their values on the 20 fresh inputs. On the 5-line tasks made as in
  study 24 (47 counted to the end) the median is 4, only 28% have one, and a uniform pick among them
  would be right 41% of the time (59% with the benchmark's habits, 60% on 4-line tasks). The arms do
  not choose much better: of the programs they return on those 5-line tasks, 51% (`bu`, 1 s), 49%
  (`exact`, 1 s) and 42% (`pairs`, 100,000 lines) are right. The reference program was among the counted fits on every
  one of the 493 tasks counted to the end.
- **The bottom-up search's shortcut.** It counts shared results only when one argument contains the
  other, so on 1-6% of runs it returns a longer program than the exact search, or none.

## What this does and does not show

- **Per executed line, learning wins by far.** Within 100,000 lines the learned search gets 30% of
  the 5-line tasks right and the plain searches get none.
- **Per CPU second, as built, the plain search wins by far.** It is 700 times faster per line, and
  C8 shows that a learned search 10 times faster than this one (100,000 candidates in 0.31 s instead
  of about 9,500) would still fall 14 points short on 5-line tasks. To beat it, the learned search would have to be written in C as well, and its
  state model would have to cost much less than it does now.
- **The 5-line wall of study 24 was mostly a wall of search speed.** In 1 CPU second a plain
  enumerator gets 46% of fresh 5-line tasks right and 45% of the benchmark's 5-line file.
- **Choosing among fits is the next limit.** About half of the 5-line programs that fit are wrong,
  about as many as a uniform pick would give. No arm, learned or not, chooses better than chance.
- **Scope.** One language, three examples per task, CPU only. The comparison per CPU second is between
  implementations: C against Python with C kernels. Bottom-up enumeration that keeps each value once
  is the standard search, and BUSTLE and CrossBeam add learning to it
  ([prior work](docs/prior_work.md)); nothing here is new in principle.
- **No deviation from the registration; one correction to its text.** The test ran with the
  registered code (hashes in `prereg_study25.json`). The registration describes C8 as asking about a
  learned search "100 times faster than this one"; at 32.5 µs a candidate it tries about 9,500
  candidates in 0.31 s, so 100,000 candidates means about 10 times faster. The test is the one
  registered; only that description was wrong. The benchmark summary (`exedec25.py`) was written after
  the registration and only reads results.

Reproduce: `scripts/run_study25.sh`, then `python3 src/analyze_study25.py` and `python3 src/exedec25.py`.

# Study 24: another group's tasks (`exedec_convert.py`, `run24.py`, `analyze_study24.py`)

Registered before any search on the benchmark: [docs/prereg_study24.md](docs/prereg_study24.md)
(commit `47066c4`). Raw results: `results/results24_test_*.json`, `results/summary_study24.json`,
`results/posthoc24_lengths.json`. Checks: `src/test_run24.py`. The benchmark's files are not in this
repository.

**Why.** Every result of studies 20 to 23 is on tasks from this project's own generator. An outside
audit asked for a public benchmark and for five checks before it ([review check](docs/review_check.md)).

**The benchmark.** The DeepCoder-domain test problems of the
[ExeDec](https://github.com/google-deepmind/exedec) repository (ICLR 2024; data under CC-BY 4.0): six
files of 1,000 tasks, written by another group's generator. They use exactly this language's 38
functions, in another format: 3 examples per task instead of 5, lists of 0 to 5 elements instead of 5
to 10, every value between -50 and 50. Five of the files hold something out of the benchmark's own
training set; for a system trained elsewhere they are six test sets.

**Before the registration** the reference programs were re-executed: 5,978 of 6,000 gave the file's
outputs as this project's interpreter was; all 6,000 once Take and Drop treat a negative number as a
Python slice does and every value is held within -50..50 (`run24.bench()`). 620 tasks with (number,
list) inputs were renamed to (list, number). No search ran on any benchmark task before the
registration was pushed.

**Conditions and arms.** `zero`: guide and state models of study 23 for seeds 15 to 17, unchanged.
`matched`: the same pipeline trained with seeds 18 to 20 on this project's own tasks in the
benchmark's format; no task, program or example of the benchmark is used. Arms: `none` (the guide
alone), `pairs` (state model with hand-written relations and pair relations), `gen` (state model
with no hand-written relation). The system is that of study 23; nothing was added.

**Measures.** *Right*: solved within 10,000 candidates by a program that equals the reference
program on 20 fresh inputs. *Fits*: solved on the 3 examples, which is what the benchmark's paper
counts. Per task, the mean over the three training seeds.

## Result (7,000 tasks; share right / share that fits, in percent)

| tasks | `zero none` | `zero pairs` | `zero gen` | `matched none` | `matched pairs` | `matched gen` |
|---|---|---|---|---|---|---|
| `NONE` | 44.6 / 47.9 | 60.4 / 72.7 | 59.2 / 71.2 | 45.8 / 49.7 | **63.3** / 77.2 | 60.3 / 73.0 |
| `LENGTH_GENERALIZATION` | 0.0 / 0.0 | 8.3 / 19.0 | 6.4 / 15.8 | 0.0 / 0.0 | **10.1** / 23.7 | 7.0 / 16.8 |
| `COMPOSE_DIFFERENT_CONCEPTS` | 38.6 / 42.4 | 62.9 / 81.8 | 63.2 / 81.2 | 41.1 / 45.9 | 67.2 / 87.1 | 65.1 / 84.3 |
| `SWITCH_CONCEPT_ORDER` | 39.5 / 44.5 | 64.7 / 82.3 | 66.5 / 82.6 | 42.9 / 48.2 | 69.7 / 88.1 | 68.5 / 85.0 |
| `COMPOSE_NEW_OP` | 36.0 / 39.7 | 64.6 / 78.6 | 62.3 / 76.2 | 40.7 / 44.2 | 70.9 / 88.3 | 66.9 / 82.9 |
| `ADD_OP_FUNCTIONALITY` | 45.6 / 48.4 | 69.4 / 83.0 | 68.6 / 82.6 | 50.3 / 53.5 | 74.7 / 89.6 | 72.8 / 86.4 |
| own tasks, same format (seed 21) | 54.1 / 77.8 | 58.1 / 91.8 | 58.0 / 89.8 | 55.5 / 80.7 | 62.3 / 94.3 | 61.4 / 93.4 |

The benchmark's 6,000 tasks by the length of the reference program:

| lines | tasks | `matched none` | `zero pairs` | `matched pairs` | `matched gen` |
|---|---|---|---|---|---|
| 1 | 380 | 97.5 / 100 | 97.6 / 100 | 97.1 / 100 | 97.2 / 100 |
| 2 | 1,314 | 93.3 / 99.9 | 89.2 / 99.7 | 91.0 / 99.9 | 90.9 / 99.7 |
| 3 | 1,402 | 42.5 / 49.3 | 72.4 / 90.5 | 78.6 / 96.8 | 76.2 / 94.1 |
| 4 | 1,704 | 1.0 / 1.7 | 37.8 / 57.9 | **45.3** / 70.9 | 40.6 / 63.1 |
| 5 | 1,200 | 0.0 / 0.0 | 8.3 / 19.1 | **10.0** / 23.5 | 6.8 / 16.7 |

**Registered tests** (the 2,000 tasks of `NONE` and `LENGTH_GENERALIZATION`; share right; 95%
interval from a paired bootstrap over tasks within file):

- **B1 passed.** The state model with pair relations, trained on the benchmark's format: 36.7%
  against 22.9% for the guide alone, **+13.8 points** (+12.4 to +15.2).
- **B2 passed.** The same with study 23's models unchanged: 34.3% against 22.3%, **+12.0** (+10.7 to
  +13.4).
- **B3 passed.** Training on the benchmark's format against none: 36.7% against 34.3%, +2.4 (+1.3 to
  +3.4).
- **B4 inconclusive.** No hand-written relation against hand-written ones: 33.6% against 36.7%, -3.0
  (-4.0 to -2.1). The interval lies on both sides of the 3-point margin and wholly below zero.
- **B5 passed.** B1 at equal CPU time (0.077 s): 29.9% against 23.0%, +6.9 (+5.8 to +8.0).

Per training seed, registered set, share right: `matched none` 22.8, 23.0, 22.9; `matched pairs`
37.1, 36.4, 36.6; `zero pairs` 34.4, 34.6, 33.9.

## What else the data shows (no pass mark)

- **The guide alone solves none of the benchmark's 4- and 5-line tasks** (1.0% and 0.0% right), and
  nearly all of its 1- and 2-line ones. The state model takes 3-line tasks from 42.5% to 78.6%,
  4-line tasks from 1.0% to 45.3% and 5-line tasks from nothing to 10.0%.
- **A benchmark task of 5 lines needs 5 lines; one of ours usually does not.** The benchmark's
  reference programs are shortest programs for their examples. This project's generator does not
  require that. After the fact (`results/posthoc24_lengths.json`): on own tasks in the benchmark's
  format, 89.5% of the programs that fit a 5-line task have fewer lines than its reference program;
  with the guide alone, all of them. On the benchmark, every program that fits a 5-line task has 5
  lines. **The same holds for studies 20 to 23:** in study 23, 73% of the solutions to 5-line tasks
  and 49% of those to 4-line tasks are shorter than the reference program (79% and 94% of them
  right on fresh inputs). "Tasks of 4 and 5 lines" in those studies means the reference program has
  that many lines, not that the task needs them.
- **The other generator at equal length** (`matched pairs`, share right, benchmark `NONE` against own
  tasks): 1 line 96.0 / 94.5; 2 lines 88.5 / 84.3; 3 lines 75.2 / 62.7; 4 lines 47.2 / 47.0; 5 lines
  9.7 / 22.8. Up to 4 lines another group's tasks are no harder than this project's own; at 5
  lines, where they need all 5, they are much harder.
- **Fitting is not being right.** On the benchmark 77 to 84% of the programs that fit with the state
  model are right, 43% on `LENGTH_GENERALIZATION`, 63 to 66% on own tasks. The system returns the first
  program that fits. Programs longer than the reference are right 30% of the time, programs of the
  reference's length 72 to 88% (3 and 4 lines).
- **No retraining gets most of it.** Study 23's models, trained on 5 examples, longer lists and
  another value range, bring +12.0; retraining on the format adds 2.4 on the registered set and 4.3
  to 6.3 on the four other files.
- **Generated relations are again about 3 points behind hand-written ones** (-3.0 matched, -1.6
  zero-shot), as in studies 21 to 23. Against the guide alone they bring +10.7 (+9.5 to +12.0).
- **Tasks with an input the program never uses are not the problem** (42.7% right against 33.3% for
  the others, registered set, `matched pairs`), although this project's generator never makes one.
- **Time.** 31 µs per candidate with the state model against 7.5 for the guide alone. At equal CPU
  time the gain is +6.9 (B5); zero-shot +5.6 (+4.6 to +6.6).
- **For orientation only:** the benchmark's paper reports, at beam size 10, 46.5% to 64.7% of the
  `NONE` tasks with a program that fits, for four neural systems trained on the benchmark's own
  generator. This system finds a program that fits for 77.2% (`matched pairs`), 72.7% without any
  retraining, 49.7% with the guide alone. The budgets differ (10 programs against 10,000 candidates),
  so this is not a comparison.
- 81,256 solutions in 126,000 runs were re-executed on their examples and compared with the
  reference program on fresh inputs.

## What this does and does not show

- **The state model is not tied to the generator it was built on.** On another group's tasks it
  helps more than on this project's own (+13.8 against +6.7 on own tasks of the same format),
  because those tasks cannot be solved by a shorter program.
- **Five lines is the wall.** 10% right and 23.5% fitting on tasks that need five lines. Studies 20
  to 23 did not show this, because their 5-line tasks mostly had shorter solutions.
- **The system has no rule for choosing among programs that fit.** On five of the six files a sixth
  to a quarter of the programs it returns are wrong on fresh inputs; on `LENGTH_GENERALIZATION` more
  than half. That was known before the test and left unchanged.
- **Same vocabulary.** The benchmark has this language's 38 functions. Another vocabulary is still
  untested.
- **The matched condition used facts about the benchmark's files:** list sizes, the range of the
  number inputs, the value bound, the two Take/Drop rules, and that values must be mostly small. It
  used none of its tasks. The zero-shot condition used nothing.
- **No deviation from the registration.** No code changed between the registration and the results.

Reproduce: fetch the six files, `python3 -I src/exedec_convert.py <folder> <cache>/exedec_tasks.json`,
`scripts/run_study24.sh`, then `python3 src/analyze_study24.py`.

## After the study: three reviews and two development checks (exploratory, 30 November)

No search on the benchmark and no study registered; details in the
[review check](docs/review_check.md#three-reviews-of-study-24-and-of-the-proposed-study-25-30-november).

- **From the stored results** (`src/explore25_stored.py`): every fit to a 5-line task has five
  lines, so preferring shorter programs cannot help there; tasks with an unread input are about 2
  points harder than one-input tasks of the same length; tasks whose output equals an input are 5
  points harder. Study 24 searched all 6,000 tasks,
  so no untouched benchmark task is left for a fresh test.
- **A second round of traces** (`src/explore25.py`, development seed): on 253 development tasks
  that need five lines (no program of four lines found by two searches of 100,000 candidates), the
  state model trained on traces collected with itself switched on gets 15.7% right against 11.3%
  for round one (+4.3, +0.7 to +8.0; three fits each); as many extra traces collected with the guide
  alone give 13.6%. At equal CPU time all variants get 1-4%.
- **Choosing among fits by agreement** on 20 made-up inputs: 12.6% against 12.3% for the first fit,
  while one of the five fits is right on 19.0%.

# Study 23: steps that combine two computed results (`engine3.py`, `relkern.c`, `genrel.py`, `run23.py`, `analyze_study23.py`)

Registered before the test data: [docs/prereg_study23.md](docs/prereg_study23.md) (commit `92520c5`).
Raw results: `results/results23_test_*.json`, `results/summary_study23.json`; what the system chose:
`results/selection23_test.json`. Checks of the new parts: `src/test_study23.py`.

**Why.** The state model of studies 20 to 22 compares one variable at a time with the target. It was
weakest when the reference program's last line combines two computed lists with ZIPWITH and +, - or
\*: 53.8% of such 4-line tasks were solved, against 87.6% when the last line takes one argument. One
step before such a line no single variable looks like the target. The design of this study follows
an outside reviewer's advice ([review check](docs/review_check.md)).

**What was built.**

- **A bundle of small fixes** (arm `fix`), each tried alone on the development seed after study 22:
  the per-line guide trained on 6,000 tasks of each length 1 to 5 instead of the generator's mix
  (65% one-line tasks, 0.5% five-line tasks); no dead ends by construction; one argument order for
  commutative functions; a cost for the root; lines a solution does not need are dropped from it.
- **Pair relations** (arm `pairs`). For a pair of variables (a, b): in what share of the examples
  does `op(r1(a), r2(b)) = r3(target)` hold, with `op` one of the scalar operations of the
  language's five two-list functions and `r` one of six reducers (length, sum, minimum, maximum,
  first, last). 40 relations chosen by hand. They are read off six numbers stored per variable: no
  list is read again and no function is run. `relkern.c` agrees with a Python version on all 725
  relations of the pool.
- **Partner look-up** (arms `partner`, `both`). The program tries every pair of two-list functions on
  random lists and keeps the pairs where one undoes the other: three rules, for ZIPWITH with + and
  with -. For every new list it computes the partner that would give the target and looks it up
  among the state's variables. Every such computation is counted as a function run.
- **The system's own pair relations** (arms `ownpairs`, `gen`): the 40 that boosted trees rank
  highest in a pool of 725. Arm `gen` also swaps the 42 hand-written relations of single variables
  for 240 generated ones, so no hand-written relation is left.

| arm | guide and engine | relations of the state model |
|---|---|---|
| `base` | study 20's system, unchanged | 42 hand-written |
| `fix` | balanced guide, fixed engine | 42 hand-written |
| **`pairs`** | as `fix` | hand-written + 40 hand-chosen pair relations |
| `partner` | as `fix`, with partner look-up | 42 hand-written |
| `both` | as `fix`, with partner look-up | hand-written + 40 hand-chosen pair relations |
| `ownpairs` | as `fix` | hand-written + the system's own 40 pair relations |
| `gen` | as `fix` | 240 generated + the system's own 40 pair relations |

## Result (seeds 15, 16, 17; 1,350 tasks, 450 of each length)

| arm | 3 lines | 4 lines | 5 lines | 4-5 lines | all | within 0.112 s: 4 lines | 5 lines | 4-5 lines | right on fresh inputs, 4-5 | µs per candidate | hidden runs per candidate |
|---|---|---|---|---|---|---|---|---|---|---|---|
| `base` | 97.1 | 77.1 | 53.1 | 65.1 | 75.8 | 69.6 | 45.3 | 57.4 | 58.2 | 27.0 | |
| `fix` | 97.8 | 80.0 | 56.2 | 68.1 | 78.0 | 73.1 | 47.1 | 60.1 | 60.7 | 29.1 | |
| **`pairs`** | 98.9 | 87.8 | 62.9 | **75.3** | 83.2 | 77.8 | 49.8 | **63.8** | 67.6 | 39.9 | |
| `partner` | 98.9 | 83.3 | 59.6 | 71.4 | 80.6 | 71.3 | 46.7 | 59.0 | 63.9 | 41.7 | 1.49 |
| `both` | 98.9 | 88.2 | 63.8 | 76.0 | 83.6 | 76.2 | 47.3 | 61.8 | 68.2 | 52.5 | 1.43 |
| `ownpairs` | 99.3 | 86.4 | 60.9 | 73.7 | 82.2 | 78.2 | 48.9 | 63.6 | 66.0 | 40.1 | |
| `gen` | 96.9 | 83.8 | 57.1 | 70.4 | 79.3 | 76.2 | 46.4 | 61.3 | 64.2 | 35.3 | |

**Registered tests** (900 tasks of 4 and 5 lines; 95% interval from a paired bootstrap over tasks
within seed):

- **P1 passed.** Pair relations, within 10,000 candidates: 75.3% against 68.1%, **+7.2 points**
  (+4.9 to +9.6).
- **P2 passed.** The same at equal CPU time: 63.8% against 60.1%, +3.7 (+1.4 to +6.0).
- **P3 passed.** On the 172 tasks whose reference program ends in ZIPWITH with +, - or \*: 66.3%
  against 41.3%, **+25.0** (+18.0 to +32.0).
- **P4 passed.** The bundle of fixes against study 20's system, within 10,000 candidates: 68.1%
  against 65.1%, +3.0 (+1.2 to +4.8).
- **P5 passed.** Fixes and pair relations against study 20's system at equal CPU time: 63.8% against
  57.4%, +6.3 (+3.9 to +8.8).
- **P6 passed.** The same, counting only solutions right on 20 fresh inputs: 67.6% against 58.2%,
  +9.3 (+6.9 to +11.7).
- **P7 inconclusive.** Partner look-up at equal CPU time: 59.0% against 60.1%, -1.1 (-2.7 to +0.4).
- **P8 inconclusive.** The system's own pair relations against the hand-chosen ones, within 10,000
  candidates: 73.7% against 75.3%, -1.7 (-3.4 to +0.1). The interval reaches past the 3-point margin.
- **P9 inconclusive.** No hand-written relation at all against the hand-written arm: 70.4% against
  75.3%, -4.9 (-7.3 to -2.4). The interval lies on both sides of the margin and wholly below zero.
- **P10 passed.** No hand-written relation, against study 20's hand-written system at equal CPU
  time: 61.3% against 57.4%, +3.9 (+1.3 to +6.4).

Per seed, 4-5 lines, within 10,000 candidates: `fix` 65.3, 71.3, 67.7; `pairs` 75.3, 75.0, 75.7. At
equal CPU time: `fix` 58.7, 60.0, 61.7; `pairs` 64.3, 62.0, 65.0.

## What else the data shows (no pass mark)

Solved within 10,000 candidates / within 0.112 s, by the last line of the reference program (900
tasks of 4 and 5 lines):

| last line of the reference program | tasks | `base` | `fix` | `pairs` | `partner` | `both` | `ownpairs` | `gen` |
|---|---|---|---|---|---|---|---|---|
| ZIPWITH with +, - or \* | 172 | 41.3 / 33.1 | 41.3 / 33.7 | 66.3 / 51.2 | 56.4 / 39.0 | 69.8 / 49.4 | 64.0 / 51.2 | 61.6 / 52.3 |
| ZIPWITH with min or max | 122 | 64.8 / 57.4 | 70.5 / 63.1 | 73.8 / 66.4 | 70.5 / 59.8 | 73.8 / 64.8 | 72.1 / 62.3 | 68.0 / 57.4 |
| anything else | 606 | 71.9 / 64.4 | 75.2 / 67.0 | 78.2 / 66.8 | 75.9 / 64.5 | 78.2 / 64.7 | 76.7 / 67.3 | 73.4 / 64.7 |

- **Two thirds of the gain comes from a fifth of the tasks.** Of the 90 tasks the pair relations
  gain and the 25 they lose (P1), 46 and 3 end in ZIPWITH with +, - or \*. That group is still the
  hardest: 66.3% against 77.5% for the other 728 tasks.
- **By length:** +7.8 at 4 lines (+4.7 to +10.9) and +6.7 at 5 lines (+3.6 to +10.0) per candidate;
  at equal CPU time +4.7 (+1.3 to +8.2) and +2.7 (-0.2 to +5.8). Five-line tasks: 53.1% with study
  20's system, 62.9% with fixes and pair relations.
- **The pair relations cost time:** 39.9 µs per candidate against 29.1 (80 more features, a larger
  tree model, the pair computation). That is why the gain at equal CPU time is half the gain per
  candidate.
- **The fixes pay at equal CPU time too:** +2.7 (+0.8 to +4.6). The development seed had not shown
  that (+0.7).
- **The partner look-up finds programs and costs more than it finds.** Per candidate +3.3 (+2.2 to
  +4.6), with 1.5 function runs per candidate on top; within 10,000 function runs -4.9 (-6.9 to
  -3.0); at equal CPU time -1.1. On top of the pair relations: +0.7 per candidate (+0.2 to +1.2),
  -2.0 at equal CPU time (-3.2 to -0.9). On the tasks it was built for it reaches 56.4% per
  candidate where the pair relations reach 66.3%.
- **What the system chose.** Of its 40 pair relations 15, 11 and 12 are among the hand-chosen 40;
  13 were chosen on all three seeds; 79 different ones over the three seeds. On every seed it chose
  a relation for dropping the first n elements (`length(a) - sum(b) = length(target)`, where the sum
  of a number is the number), which the hand-chosen set lacks. At equal CPU time its choice is level
  with the hand-chosen set: -0.2 (-2.2 to +1.8).
- **Generated relations of single variables are still behind hand-written ones:** `gen` against
  `ownpairs` -3.2 per candidate (-5.3 to -1.1), about the gap of studies 21 and 22.
- **The state model on held-out traces** (area under the curve, three seeds): hand-written 0.878 to
  0.885; with the hand-chosen pair relations 0.911 to 0.915; with the system's own 0.920 to 0.923;
  all generated 0.918 to 0.919. The system's choice separates on-path from off-path states slightly
  better and solves slightly fewer tasks.
- 7,596 solutions re-executed; 92 to 94% hold on 20 fresh inputs in every arm. 18 to 43 solutions
  per arm had lines dropped that their answer does not need.
- Study 20's system on twelve test seeds so far (studies 20 to 23): 64.8 to 69.1% of the tasks of 4
  and 5 lines.

## What this does and does not show

- **Relations between two variables close most of the measured weak spot,** per candidate, at equal
  CPU time and on fresh inputs, with no function run to compute them.
- **A learned hint did better than an exact look-up.** The look-up as built finds only a partner of
  exactly the computed value; a longer list that starts with it is missed. A better look-up was not
  tried.
- **The system can choose its own pair relations** at about the level of the hand-chosen ones. With
  no hand-written relation at all it is 4.9 points behind the hand-written arm of this study and 3.9
  ahead of study 20's hand-written system at equal CPU time.
- **The bundle of fixes was not taken apart.** P4 cannot say which part matters, and `base` differs
  from `fix` in guide, engine and training traces at once.
- **Same language.** The operations in the pair relations are those of this language's two-list
  functions. The next study is a public benchmark.
- **Correction (29 November 2026, from study 24).** The tasks of this study and of studies 20 to 22
  are named by the length of their reference program, and the generator does not make that
  program a shortest one: 73% of this study's solutions to 5-line tasks and 49% of those to 4-line
  tasks have fewer lines than the reference (79% and 94% of them right on fresh inputs). The
  comparisons between arms stand, since all arms saw the same tasks. The open questions had noted
  that half of the solutions are shorter than their reference; what that hides was not measured. The
  levels do not carry over to tasks that need 5 lines: on a benchmark whose programs are shortest
  ones the same system gets 10% of them right ([study 24](#study-24-another-groups-tasks-exedec_convertpy-run24py-analyze_study24py)).
- **Nothing new in principle.** A network that learns which computed values to combine is published
  (CrossBeam), and so are inverses of operators for the last step (FlashMeta, Duet); see
  [prior work](docs/prior_work.md).
- **Against what was expected before the test** (in the registration): P1 to P4, P7 and P9 came out
  as expected. P10 passed where "inconclusive" was expected.
- **Change after the registration:** a reporting step (`run23.py selections`) was added while the
  test ran. No arm uses it.

Reproduce: `scripts/run_study23_test.sh`, then `python3 src/analyze_study23.py` and
`python3 src/run23.py selections`.

## After the study: an audit, and the format of the public benchmark (exploratory)

An outside audit of this study and advice for the next one arrived the same day
([review check](docs/review_check.md)). Its four points about the pair code are right and small (about
1 µs of the 40 µs per candidate); its explanation for the system's unstable choice of pair relations
is not supported: most of the change between seeds is among relations that coincide for numbers.

The public benchmark chosen for study 24 (the DeepCoder-domain test problems of the ExeDec repository)
gives 3 examples per task, lists of at most 5 elements and values from -50 to 50. `src/run24.py` runs
this study's system on tasks of that format from this project's own generator (development seed, 300
tasks of 4 and 5 lines, `results/dev24_summary.json`):

| | fits the 3 examples | right on 20 fresh inputs |
|---|---|---|
| study 23's guide and models unchanged: guide only | 48.7% | 29.3% |
| the same with pair relations | 82.7% | 48.0% |
| guide and models retrained on the new format: guide only | 48.7% | 29.0% |
| the same with pair relations | 84.0% | 50.7% |
| the same with no hand-written relation | 84.7% | 53.3% |

The state model carries over without retraining. A third of the programs that fit three short
examples are wrong on fresh inputs (8% with five examples and longer lists), so study 24 will count
programs that are right, not programs that fit. This check was made before the benchmark's files
were downloaded and with this project's old interpreter; study 24 above is the registered test on
the benchmark itself.

# Study 22: the generated relations at the hand-written relations' speed (`relkern.c`, `genrel.py`, `run22.py`, `analyze_study22.py`)

Registered before the test data: [docs/prereg_study22.md](docs/prereg_study22.md) (commit `91821d4`).
Raw results: `results/results22_test_*.json`, `results/summary_study22.json`; what was selected:
`results/selection22_test.json`.

**Why.** Study 21's generated relations were nearly as good as the hand-written ones per candidate and
far behind at equal CPU time, because they took two to three and a half times as long to compute. Two
of its side results pointed at a cheaper kind: transforming only the target lost nothing, and graded
pooling closed the gap per candidate. Relations of that kind need the transformed targets once per
task and then only comparisons per value.

**What was built.** The graded templates of study 21 between a variable and T(target), T one of the
language's 30 one-list functions or none: 805 relations, of which boosted trees on the training
traces keep 240. No function is ever run on a state's variable. `relkern.c` computes them; it agrees
with the Python version on every relation of the pool (largest difference 2e-16). Everything else is
as in studies 20 and 21.

| arm | relations | computed in |
|---|---|---|
| D | none | |
| E | the 42 hand-written relations | Python |
| **F** | generated: graded, target only, 240 relations | C |
| Gg | generated: graded, either side, 240 relations (study 21) | Python |

## Result (seeds 12, 13, 14; 1,350 tasks, 450 of each length)

| arm | 3 lines | 4 lines | 5 lines | 4-5 lines | all | within 0.112 s: 4 lines | 5 lines | 4-5 lines | right on fresh inputs, 4-5 | µs per candidate |
|---|---|---|---|---|---|---|---|---|---|---|
| D | 89.3 | 44.2 | 26.0 | 35.1 | 53.2 | 44.9 | 26.0 | 35.4 | 31.7 | 10.7 |
| E | 96.4 | 79.8 | 54.7 | 67.2 | 77.0 | 74.7 | 48.7 | 61.7 | 61.0 | 24.7 |
| **F** | 95.8 | 79.3 | 49.1 | **64.2** | 74.7 | 72.2 | 42.2 | **57.2** | 58.7 | 24.8 |
| Gg | 97.8 | 82.4 | 49.3 | 65.9 | 76.5 | 59.8 | 32.2 | 46.0 | 60.0 | 80.9 |

**Registered tests** (900 tasks of 4 and 5 lines; 95% interval from a paired bootstrap over tasks
within seed):

- **F1 inconclusive.** Generated against hand-written at equal CPU time: 57.2% against 61.7%,
  **-4.4 points** (-6.8 to -2.1). The interval lies on both sides of the 3-point margin; it lies
  wholly below zero. The generated relations are behind.
- **F2 inconclusive.** The same within 10,000 candidates: 64.2% against 67.2%, -3.0 (-5.3 to -0.7).
- **F3 passed.** Against no state model at equal CPU time: 57.2% against 35.4%, +21.8 (+18.9 to +24.7).
- **F4 passed.** Against study 21's graded relations at equal CPU time: 57.2% against 46.0%, +11.2
  (+8.9 to +13.7).
- **F5 passed.** Against no state model, counting only solutions right on 20 fresh inputs: 58.7%
  against 31.7%, +27.0 (+23.9 to +30.0).

Per seed, 4-5 lines, at equal CPU time: E 57.0, 63.0, 65.0; F 52.0, 61.0, 58.7.

## What else the data shows (no pass mark)

- **The speed problem is solved.** 24.8 µs per candidate against 24.7 for the hand-written relations
  and 80.9 for study 21's graded relations. The training features for 196,000 states take 7 seconds
  instead of 90.
- **The gap to the hand-written relations is at 5 lines.** F against E: -0.7 at 3 lines, -0.4 at 4
  lines (-3.3 to +2.7), -5.6 at 5 lines (-9.1 to -2.0).
- **Target-only against either side, both graded:** -1.7 per candidate (-3.8 to +0.4). Little or
  nothing is lost by never running a function on a state's variable, as in study 21.
- **With the hand-written arm's Python relation time taken away** (22% of its time; its limit raised
  to 0.144 s): F is 6.4 behind (-8.8 to -4.2). Compiling the hand-written relations too would widen
  the gap, not close it.
- **The state model's gain holds on three more seeds:** hand-written against none +32.1 (+29.0 to
  +35.2). Nine test seeds so far (studies 20 to 22): 34-38% without, 65-69% with.
- **Selection:** of the 240 relations, 151 were chosen on all three seeds; the 240 hold 87 to 88% of the
  trees' gain.
- 3,809 solutions re-executed; 93 to 94% hold on fresh inputs in every arm.

## What this does and does not show

- **Generated relations now cost what hand-written ones cost,** and need no hidden look-ahead.
- **They are still a few points worse,** on 5-line tasks. The forecast that this combination would
  beat the hand-written set on every measure was wrong.
- **A likely cause, found by an outside audit after the registration:** the generated relations treat
  a number as a list of one element and take the best value over all variables, so one integer in
  the state pins some relations (the ratio of lengths, for one) at their maximum and hides what the
  lists say. The hand-written relations keep separate slots per type. Untested here.
- **Same language**, as before.
- **Deviation from the registration:** a failed `git add` let the test queue start before the
  registration was committed. It was stopped within seconds, the two task files it had written were
  deleted, the registration was committed and pushed, and the queue was started again. No search had
  run on a test task.

Reproduce: `scripts/run_study22_test.sh`, then `python3 src/analyze_study22.py`.

# Study 21: the state model's relations, generated by the system (`genrel.py`, `run21.py`, `analyze_study21.py`)

Registered before the test data: [docs/prereg_study21.md](docs/prereg_study21.md) (commit `66807cf`).
Raw results: `results/results21_test_*.json`, `results/summary_study21.json`; what was selected:
`results/selection21_test.json`.

**Why.** Study 20's gain rests on 42 relations between a variable and the target that were written by
hand for this language. Studies 4, 5 and 11 had the system generate its features from the language.
Can it do that here too?

**What was built.** Guides, tasks, traces, engine and cost are those of study 20. Only the relations
change.

- The generator is `featsynth.py` as it has been since study 4: reducers (length, sum, minimum,
  maximum, first, last), list relations (equal, prefix, suffix, subsequence, sub-multiset, subset),
  elementwise order, each pooled over the five examples as all-or-nothing. It names no language.
- Transforms: every function of the language that takes one list, 30 of the 38, by that rule.
- Candidates: for a variable x and the target, compare T(x) with T(target), T(x) with the target, x
  with T(target), x with the target. 1,789 relations, 4,792 yes/no columns.
- Selection on the training traces only: boosted trees on every column over the first 600 trace
  tasks, the 240 columns with the largest gain are kept. A state's features are the same two views as
  in study 20: does any variable have the column, does the newest have it.

| arm | relations |
|---|---|
| D | none |
| E | the 42 hand-written relations (arm E of study 20) |
| **G** | generated, generator unchanged |
| **Gt** | generated, only candidates that transform the target or nothing |
| Gg | generated with graded pooling: in what share of the examples a relation holds, and the ratio of two lengths (added during development) |
| H | hand-written and G together |

**A look-ahead the candidate count does not see.** A relation on T(x) runs the function T on a
variable of the state. Arm G does that 4.2 times per candidate. So the plain candidate claim is made
with Gt, which never does it, and G is also judged by function runs and by CPU time. This was
registered before the test.

## Result (seeds 9, 10, 11; 1,350 tasks, 450 of each length)

Solved, in percent. "Function runs": candidates plus functions run for relations.

| arm | 3 lines | 4 lines | 5 lines | 4-5 lines | all | within 10,000 function runs, 4-5 | within 0.112 s, 4-5 | right on fresh inputs, 4-5 | µs per candidate |
|---|---|---|---|---|---|---|---|---|---|
| D | 88.0 | 42.4 | 26.2 | 34.3 | 52.2 | 34.3 | 34.2 | 30.7 | 11 |
| E | 95.8 | 75.3 | 54.2 | 64.8 | 75.1 | 64.8 | 58.7 | 57.9 | 26 |
| **G** | 96.0 | 72.9 | 50.2 | **61.6** | 73.0 | 46.3 | 43.2 | 55.0 | 77 |
| **Gt** | 93.3 | 72.7 | 49.3 | **61.0** | 71.8 | 61.0 | 45.1 | 54.1 | 52 |
| Gg | 98.0 | 77.3 | 53.3 | 65.3 | 76.2 | 47.9 | 41.6 | 58.4 | 92 |
| H | 97.1 | 76.0 | 55.6 | 65.8 | 76.2 | 50.6 | 47.0 | 59.1 | 85 |

**Registered tests** (900 tasks of 4 and 5 lines; 95% interval from a paired bootstrap over tasks
within seed):

- **G1 passed.** Generated relations without any function run on a state's variable, against no
  state model: 61.0% against 34.3%, **+26.7 points** (+23.7 to +29.7).
- **G2 passed.** Arm G within 10,000 function runs: 46.3% against 34.3%, +12.0 (+9.4 to +14.6).
- **G3 inconclusive.** Generated against hand-written: 61.6% against 64.8%, **-3.2 points** (-5.6 to
  -0.9). The generated relations are behind; the interval lies on both sides of the registered
  3-point margin, so neither "within 3 points" nor "more than 3 behind" can be claimed.
- **G4 passed.** Arm G at equal CPU time, 0.112 s: 43.2% against 34.2%, +9.0 (+6.7 to +11.4).
- **G5 passed.** Counting only solutions right on 20 fresh inputs: 55.0% against 30.7%, +24.3 (+21.3
  to +27.3).

Per seed, 4-5 lines: D 38.7, 29.7, 34.7; E 63.7, 63.3, 67.3; G 63.0, 59.3, 62.3; Gt 64.0, 58.7, 60.3.

## What else the data shows (no pass mark)

- **Study 20 holds on three more seeds.** Hand-written relations against none: 64.8% against 34.3%,
  +30.4 (+27.3 to +33.6).
- **The generator as it was reaches 88 to 89% of the hand-written gain.**
- **Graded pooling closes the rest.** Arm Gg: 65.3%, +0.6 against hand-written (-1.7 to +2.8) and
  +3.8 against arm G (+1.8 to +5.8). This pool is my addition, made after looking at what the
  hand-written model relied on, so it is the weaker kind of evidence.
- **Running functions on the variables adds nothing.** G against Gt: +0.6 (-1.6 to +2.7). Transforming
  the target alone carries the information, at no hidden cost. The look-ahead in arm G was not needed.
- **Generated on top of hand-written:** +1.0 (-1.0 to +3.0). Nothing clear.
- **Time is the price.** A candidate costs 11 µs without a state model, 26 with the hand-written
  relations, 52 to 92 with generated ones (240 columns computed in Python). At equal CPU time:
  hand-written 58.7%, generated 41.6 to 45.1%, none 34.2%. Generated against hand-written at equal
  time: -15.4 (-18.0 to -12.9).
- **What was selected.** Of the 240 columns, 73 were chosen on all three seeds and 275 on one only:
  the information is spread over many near-equivalent columns, and the 240 hold 63% of the trees'
  gain. Chosen on all three seeds, for example: "the target's maximum occurs in x", "the target's
  minimum occurs in x", "the squares of the target's values are among the squares of x's values"
  (equal up to sign), "the target equals the number of negative elements of x". 158 to 167 of
  the 240 transform one side only.
- **Fresh inputs:** 92 to 94% of the solutions hold, the same for every arm.
- 5,735 solutions re-executed.

## What this does and does not show

- **The hand-written part of study 20 can be replaced on this language**: almost fully with the
  generator as it was, fully per candidate with graded pooling.
- **Not at the same cost.** In this implementation the generated relations take two to three and a
  half times as long per candidate as the hand-written ones. A variant that is graded, transforms only
  the target, and is computed in compiled code is the obvious next build; it was not tested.
- **"Builds itself" means selects and composes.** The kit of reducers and list relations is hand-made,
  generic and unchanged since study 4. The system supplies the transforms (its language's functions),
  the combinations and the selection. It invents no template.
- **Same language.** Whether the same procedure gives a working state model on another language is
  untested, and that is what would make the state model a general part.
- **Close relative in the literature:** BUSTLE feeds generated properties of an intermediate value and
  the output to a network that ranks values in a bottom-up search (see
  [prior work](docs/prior_work.md)). Here the properties come from the system's own generator, the
  model is boosted trees, and the search is the top-down one of study 20.
- **Changed during development** (all in the registration): the selection rule of study 4 (mutual
  information first, 120 columns) gave 56.0% on the development seed and was replaced by trees on
  every column with 240 kept (60.7%).
- **Deviation from the registration:** none in the protocol. Exploratory jobs for the second outside
  review ran while seeds 9 and 10 were fitting their guides and traces, not during any timed test run.

Reproduce: `scripts/run_study21_test.sh`, then `python3 src/analyze_study21.py`.

**A second outside review** arrived during this study. Its findings about study 20 were checked on
the stored results and its fixes tried on the development seed
([docs/review_check.md](docs/review_check.md), `src/engine3.py`, `src/explore22.py`): solutions with
unused lines, a sweep of the whole first line, lopsided training rows by depth, and no relation
between two variables and the target. All four are real. The three cheap fixes together moved the
development result from 65.0% to 66.7% of 4-5-line tasks; the missing two-variable relations are the
larger lead (reference programs without a line that combines two computed results: 88.5% solved at 4
lines, with one such line 71.2%).

# Study 20: a state model inside the search (`distsearch.py`, `treeval.c`, `run20.py`, `analyze_study20.py`)

Registered before the test data: [docs/prereg_study20.md](docs/prereg_study20.md) (commit `db7736f`).
Raw results: `results/results20_test_{6,7,8}_0of1.json`, `results/summary_study20.json`.

**Why.** Study 18 measured where the search of the DeepCoder-style language stops: the guides say which
function is likely at which line, and the search never looks at what a line produced. Solved tasks
fall from 86% at 3 lines to 41% at 5, and a perfect guide of that kind still leaves a third of the
5-line tasks unsolved.

**What was built.** A second model reads the state a line produced next to the target.

- 42 relations between one variable and the target, averaged over the five examples: same multiset,
  prefix, suffix, constant difference, how many target elements one arithmetic step reaches, and so
  on. A state has 89 features: the best value of each relation over its variables, the relations of
  its newest variable, five facts about the target. No depth, no program text.
- Boosted trees, on-path against off-path, trained on the search's own traces: 3,000 fresh tasks per
  seed, searched with the non-neural guide. About 196,000 states per seed, 9,500 of them on-path.
  321 to 435 trees; on held-out trace tasks the model ranks an on-path state above an off-path one
  88% to 90% of the time.
- In the search a state with score z adds `4 x (8 - z)` to the cost of its children. One candidate is
  still one executed line.

**An outside review during development.** The user forwarded a code review while the settings were
being chosen. Its valid points went into the registration: two faults of the search engine are fixed
for every arm, the test set has 150 tasks of each length, and every solution is also run on 20 fresh
inputs. [docs/review_check.md](docs/review_check.md) lists every claim with its verdict.

## Result (seeds 6, 7, 8; 1,350 tasks, 450 of each length)

Solved within 10,000 candidates, in percent.

| arm | guide | state model | 3 lines | 4 lines | 5 lines | 4-5 lines | all |
|---|---|---|---|---|---|---|---|
| A0 | per-line trees & network, engine of studies 11-16 | no | 87.8 | 42.4 | 29.3 | 35.9 | 53.2 |
| A | per-line trees & network (best guide of study 16) | no | 90.0 | 44.4 | 30.7 | 37.6 | 55.0 |
| **B** | per-line trees & network | **yes** | **95.3** | **79.3** | **58.9** | **69.1** | **77.9** |
| C | per-line trees & network | trained on short programs only | 94.7 | 75.1 | 55.3 | 65.2 | 75.0 |
| D | per-line trees (no network) | no | 87.6 | 44.7 | 30.0 | 37.3 | 54.1 |
| E | per-line trees (no network) | yes | 95.8 | 79.3 | 58.9 | 69.1 | 78.0 |

| arm | within 0.112 s, 4-5 lines | within 0.112 s, all | solved and right on 20 fresh inputs, 4-5 lines | same, all | µs per candidate |
|---|---|---|---|---|---|
| A0 | 36.3 | 53.6 | 31.8 | 49.6 | 10.9 |
| A | 37.9 | 55.3 | 33.2 | 51.3 | 10.7 |
| **B** | **63.2** | **73.3** | **60.4** | **71.0** | 24.2 |
| C | 59.8 | 71.0 | 57.1 | 68.7 | 21.4 |
| D | 37.4 | 54.1 | 33.1 | 50.4 | 10.7 |
| E | 63.6 | 73.7 | 61.2 | 71.7 | 24.5 |

**Registered tests** (900 tasks of 4 and 5 lines; 95% interval from a paired bootstrap over tasks
within seed):

- **D1 passed.** State model on the best guide: 69.1% against 37.6%, **+31.6 points** (+28.4 to
  +34.8). 294 tasks gained, 10 lost.
- **D2 passed.** The same at equal CPU time, 0.112 s per task: 63.2% against 37.9%, +25.3 (+22.3 to
  +28.4).
- **D3 passed.** A state model that never saw a task longer than 3 lines or a state deeper than 2:
  65.2% against 37.6%, +27.7 (+24.7 to +30.8).
- **D4 passed.** No network anywhere, against the best guide with the network: 69.1% against 37.6%,
  +31.6 (+28.4 to +34.8).
- **D5 passed.** Counting only solutions that also give the reference program's output on 20 fresh
  inputs: 60.4% against 33.2%, +27.2 (+24.1 to +30.4).

Per seed, 4-5 lines: 35.0, 39.7, 38.0 without the state model; 65.3, 71.0, 71.0 with it.

## What else the data shows (no pass mark)

- **By length.** +5.3 points at 3 lines (+2.9 to +8.0), +34.9 at 4 lines (+30.2 to +39.6), +28.2 at
  5 lines (+24.0 to +32.4). Over all 1,350 tasks 77.9% against 55.0%.
- **Candidates.** On 4-5-line tasks the search with the state model solves after 296 candidates what
  the best guide alone solves after 10,000. Solved after 100 / 1,000 / 10,000 candidates: 25.3 / 48.0
  / 69.1% against 16.2 / 25.7 / 37.6%.
- **Time.** A candidate costs 24 µs with the state model and 11 µs without. In 0.112 s the baseline
  executes about 10,000 candidates and the state model about 4,600.
- **The network adds nothing once the state model is there.** With it 69.1%, without it 69.1% (+0.0,
  -1.2 to +1.2, 4-5 lines). Without the state model the network adds nothing on these tasks either
  (-0.2, -1.6 to +1.1).
- **Trained on short programs only:** 3.9 points below the full model (-5.9 to -1.9), 27.7 above no
  model. Most of what the model knows does not depend on program length.
- **The two engine fixes:** +1.9 points over all tasks (+1.2 to +2.6). Real, and small next to the
  state model's +22.8.
- **Fresh inputs.** 97% of the solutions of 3-line tasks hold on 20 fresh inputs, 92-94% at 4 lines,
  81-82% at 5 lines, the same with and without the state model. Five examples leave room for programs
  that fit them and nothing else, more so for long tasks.
- **Solutions are often shorter than the reference.** Of the 1,051 solutions with the state model,
  549 are shorter than the reference program, 430 as long, 72 longer (best guide alone: 491, 252, 0).
  "A 5-line task" means the generator used 5 lines, not that 5 are needed.
- **Passing the cost on is the mistake to avoid** (development seed). Added to a state's children
  only: 63.7% of 4-5-line tasks. Added to all descendants as well: 36.3%, about the same as no model
  (34.7%). The steps-to-go heuristic of study 2 was built the second way.
- A second round of traces, collected under the state model, did not help (62.7% against 65.3% on
  the development seed). A model trained on the other guide's traces works as well (65.0%).
- 5,325 solutions re-executed.

## What this does and does not show

- **It moves the wall study 18 measured, and does not remove it.** 79% of the 4-line tasks solved
  instead of 44%, 59% of the 5-line tasks instead of 31%. 21% and 41% stay unsolved within 10,000
  candidates.
- **The relations are hand-written for this language.** Studies 4 and 5 had the system generate its
  own features; here it does not. Several relations look one arithmetic step ahead. Whether the
  system can build such relations itself for a new language is untested and is the next question.
- **Known idea, non-neural form.** A model over the states of a partial program is what PCCoder and
  the value functions of Ellis et al. do with networks (see [prior work](docs/prior_work.md)). New
  here is only that boosted trees on relations do it for this system, trained on its own traces.
- **One language, 38 functions, at most 5 lines.** No published benchmark was run.
- **Times belong to this implementation:** search loop and relations in Python, tree evaluation in
  C. The candidate counts do not depend on it.
- **The engine is about ten times faster than in studies 11-16 for every arm** (11 µs per candidate
  against about 120): the ordered list of possible lines is built once per type sequence, each state
  carries the set of its variables, and the cyclic garbage collector is off during a search. With
  default settings it executes the same candidates as study 16's search.
- **Not in the package yet.** `nnps` still plans the per-line guide alone for this language.
- **Deviation from the registration:** the test of seed 8 ran while the second core was idle (seeds
  6 and 7 ran side by side). Time per candidate was the same (10.5 against 10.8 µs).

Reproduce: `scripts/queue_study20.sh 6 7 8`, then `python3 src/analyze_study20.py`. Checks of the new search
(same candidates as study 16 with default settings, features and trees in C against Python and
LightGBM, every returned program solves its task): `python3 src/test_distsearch.py`.

# Study 19: the context mixer on a public benchmark, enwik8 (`run19.py`, `test_codec.py`, `analyze_study19.py`)

Study 18 compared the context mixer with references trained here. This study places it against
numbers other people published, on the file they all use: enwik8, the first 10^8 bytes of the
English Wikipedia dump of 3 March 2006. Protocol, the choices allowed on the first 10 MB, the
published reference numbers and the pass marks were committed before the file was read
([docs/prereg_study19.md](docs/prereg_study19.md), commit `43c834d`).

- **The file.** The benchmark's own host is blocked from this workspace, so a copy from GitHub was
  used (`lucidrains/x-transformers`, `data/enwik8.gz`, 36,548,940 bytes). Unpacked it has the
  official size, MD5 and SHA-1. It is not in this repository.
- **A real compressor.** `ctxmix.c` got a binary arithmetic coder. The model starts empty, learns
  while it codes and writes a file; a second empty model decodes it. The result counts only if the
  decoded file is identical.
- **Choices, on the first 10 MB only.** Articles as streams with immediate learning (1.6425 bits per
  character) beat one stream (1.6798) and adding each article to the tables when it ends (1.6599).
  None of ten single changes saved more than the 0.002 bits the rule asked for (the best, a larger
  mixer step, saved 0.0018), so the text setting of study 18 ran unchanged.

## Protocol C: compression of the whole file

100,000,000 bytes became **18,707,732 bytes** (1.497 bits per character). The decoded file is
identical to enwik8 (SHA-1 `57b8363b...9076b2`). 721 s to compress and 729 s to decompress on one
core, 4.4 GB of memory.

| program | kind | bytes | bits per character |
|---|---|---|---|
| gzip -9 | LZ77 | 36,445,248 | 2.916 |
| xz -9e | LZ77 | 24,703,772 | 1.976 |
| ppmd J1 | PPM | 21,388,296 | 1.711 |
| **context mixer (this study)** | context mixing, no hidden layer | **18,707,732** | **1.497** |
| lpaq9m | context mixing, light | 17,964,751 | 1.437 |
| paq8px_v206fix1 | context mixing, heavy | 15,849,084 | 1.268 |
| nncp v3.2 | Transformer trained while compressing | 14,915,298 | 1.193 |
| cmix v21 | context mixing with neural models | 14,623,723 | 1.170 |

Published sizes from the benchmark page, read 27 November 2026. As a check of the file and the
method, xz at preset 9e gives 24,831,648 bytes here and bzip2 -9 gives 29,008,758.

- **C1 passed**: 12.5% smaller than ppmd J1.
- **C2 failed**: 4.1% larger than lpaq9m, the published design closest to this one.
- Behind paq8px by 18%, nncp by 25% and cmix by 28%, as expected.
- The cost falls as it learns: 1.80 bits per character for the first megabyte, 1.64 over the first
  10 MB, 1.53 over the first 50 MB, and 1.41 for the last 5 MB.

## Protocol L: the split of the neural language-modelling papers

The first 90 MB learned (each article predicted before it is added), 5 MB validation, 5 MB test;
the setting of protocol C; validation reported and not used. Test bits per character:

| model | weights | frozen | adapting while it reads |
|---|---|---|---|
| **context mixer (this study)** | no hidden layer | **1.444** | **1.415** (the compression run's last 5 MB: 1.406) |
| multiplicative LSTM | 46M | 1.24 | 1.08 |
| AWD-LSTM | 47M | 1.23 | |
| LSTM, 4 layers | 96M | 1.155 | 1.020 |
| Transformer-XL, 12 layers | 41M | 1.06 | |
| Transformer-XL, 24 layers | 277M | 0.993 | 0.940 |
| Compressive Transformer | 277M | 0.97 | |

- **L1 failed**: the frozen mixer needs 1.444 bits per character against 1.24 for the multiplicative
  LSTM (validation 1.479).
- **L2 failed**: while it keeps learning it needs 1.406 at best (the compression run's last 5 MB;
  1.415 when it learns article by article, validation 1.458) against 1.08 for the same network with
  dynamic evaluation.
- Both were expected to fail; the distance is 0.20 bits frozen and 0.33 while learning. It
  learned the 90 MB in 899 seconds on one CPU core.

## Reading

- On prose the predictor is a sound classical compressor, between PPM and the light context-mixing
  program it was modelled on. It is not at the level of the heavy context mixers, and the neural
  language models are far ahead on their own split.
- Study 18's large margin on program text does not carry over in size: Wikipedia text has far less
  literal repetition inside a document than a source file has.
- The setting came from 6 MB of program text and survived a sweep on 10 MB of this file unchanged.
  lpaq and paq were tuned on this very file for years; closing the 4% was not attempted.
- For the system this changes no category: the mixer stays "situational", for streams that repeat
  themselves, at megabyte scale on a CPU.

## Limits

- One file, one run per protocol; no intervals (the references are single published numbers).
- The decompressor's size is not counted, as in the benchmark's enwik8 column.
- 139 KB per second and 4.4 GB of memory; no attempt at speed.
- Before the file arrived, a 100 MB stand-in of local Python files compressed to 10.46 MB (0.84 bits
  per character) in 682 s; its decoding was cut off when the session paused. The 3 MB stand-ins and
  enwik8 itself decoded identically.

# Study 18: why the system falls behind, and long-context prediction (`diag18.py`, `ctxmix.c`, `ctxmix.py`, `tokctx.py`, `run18.py`, `analyze_study18.py`)

Question put to the project: why is the system behind, and how can it use more tokens or characters
of context and stay accurate? Part 1 measures where it falls behind, from results already on disk.
Part 2 builds and tests one fix, for the "more context" part.

## Part 1: four measured causes (`diag18.py`, `results/diag18.json`)

**The sequence models remember almost nothing.** Bits per payment token by how many earlier payments
of the customer the model has seen (study-17 models and protocol):

| earlier payments | 0 | 1-3 | 4-15 | 16-63 | 64+ |
|---|---|---|---|---|---|
| Kneser-Ney 4-gram | 4.41 | 3.54 | 3.13 | 2.98 | 2.98 |
| purified state (best of study 17) | 4.42 | 3.38 | 2.98 | 2.86 | 2.87 |
| recurrent net, 32 units, trained on 32-token pieces | 4.46 | 3.48 | 3.01 | 5.29 | 6.73 |

Nothing improves after about 16 payments. Part 2 shows that on this stream that is mostly the data,
not the models (see "what the payment stream contains" below).

**Accuracy collapses with program length.** DeepCoder-style language, seeds 3-5, solved within 10,000
candidates: 86.0% of 664 three-line tasks, 46.8% of 190 four-line tasks, 41.3% of 46 five-line tasks
(per-line trees & network, the best guide). The headline 75% is mostly three-line programs. The guide
on this language never sees intermediate results.

**The readable rules are too small a model, and the covering search wastes rules.** BankSim test F1:
one tree with 7 leaves 0.736, 13 leaves 0.767, 44 leaves 0.822, 196 leaves 0.844; boosted trees with
about 9,300 leaves 0.880; the system's 3 rules 0.725, 10 rules 0.735 (below a 13-leaf tree).

**Scale.** About 700 programs for the sequence models, 30,000 for the guides, 10,000 candidates per
task in Python on two CPU cores.

## Part 2: a long-context predictor without hidden layers

Instead of squeezing the past into a small state, look it up. `ctxmix.c` is a context-mixing
predictor in the style of the PAQ compressors, written for this study:

- count tables for the last 0-10 symbols, for the current word, the previous word, the line so far,
  the character above, the indentation;
- the same kind of tables kept only inside the current document or customer ("local"), emptied at
  every stream boundary;
- two match models that find the longest earlier occurrence of the last few symbols (in the training
  text or in the same document) and predict what followed;
- a calibration table per model, and ONE logistic regression that mixes all predictions, with its
  weight vector chosen by (longest context seen, match length, bit position), trained online in one
  pass (Adagrad). A symbol is predicted bit by bit.

There is no hidden layer and no backpropagation. The compression literature nevertheless calls this
mixer a single-layer neural network, and the strictly count-based baseline here is the n-gram.
Everything learned is frozen for the test; inside a test document the local tables and the match
models keep running, the way a recurrent network keeps a state.

**Pre-registered** (before any test data was scored): L1 mixer against the best Kneser-Ney n-gram;
L2 against a small recurrent net trained on this CPU; L3 against the same mixer limited to the last
3 symbols. Pass if fewer bits per symbol with the 95% interval above 0 (resampling files or
customers), fail if more on average. Settings on validation only. Added before they were computed:
F1 and F2 (fraud, below).

### Stream A: characters of program text

The `.py` files of this machine's CPython 3.13.18 standard library, without tests, codec tables and
bundled data (no download; file list and SHA-256 in `results/results18_corpus_A.json`). Split by
file: 305 files / 6.05 MB training, 30 files / 0.50 MB validation, 42 files / 1.00 MB test. The test
files are unseen files of the same code base.

| model | bits per character | next character right |
|---|---|---|
| gzip -9, test files alone | 1.947 | |
| bzip2 -9, test files alone | 1.610 | |
| xz -9e, after reading the training text | 1.417 | |
| Kneser-Ney n-gram (order 16 and discount 0.95 chosen on validation) | 1.625 | |
| recurrent net (GRU, 256 units, 329,000 weights, 40 minutes on one core) | 1.605 | 69.4% |
| context mixer limited to the last 3 characters | 2.097 | 60.7% |
| **context mixer, frozen** | **1.083** | **80.0%** |
| context mixer that keeps learning after each test file (reported separately) | 1.067 | |

- **L1 passed**: 0.542 bits better than the n-gram (0.461 to 0.625), a third fewer bits.
- **L2 passed**: 0.522 bits better than the recurrent net (0.452 to 0.602).
- **L3 passed**: 1.013 bits better than itself with 3 characters of context (0.955 to 1.082).
- The right character gets at least 90% probability at 55.0% of positions (n-gram 42.5%, recurrent
  net 42.4%).
- Cost: the mixer learns the 6 MB in 73 seconds on one core, the recurrent net trained 2,400 seconds;
  the mixer's tables take 2.6 GB (0.8 GB costs 0.005 bits on validation), the net 1.3 MB.

What each part adds (validation, bits per character):

| inputs | bits |
|---|---|
| last 1 / 2 / 3 / 4 / 6 / 8 characters only | 3.63 / 2.77 / 2.17 / 1.95 / 1.81 / 1.76 |
| every table learned from the training text (10 characters, words, lines) | 1.658 |
| + match models, no local tables | 1.270 |
| + local tables, no match models | 1.214 |
| everything | **1.136** |
| everything, trained the usual way (each file added to the tables while it is predicted) | 1.219 |

- **Most of the gain is the document itself.** Without the local tables and the match models the
  mixer (1.66) is level with the n-gram (1.68) and the recurrent net (1.67). Reading its own document
  takes it to 1.14: names and idioms defined earlier in the file.
- **Training must match use.** Predicting each training file before adding it to the tables is worth
  0.08 bits, because that is the situation at test time. The step size of the mixer matters about as
  much: 1.226 at the first setting, 1.165 with the best constant step, 1.158 with Adagrad.
- By position in the file the mixer's lead over the n-gram grows from 0.33 bits (first 1,000
  characters) to 0.57 (after 16,000).
- Exploratory, after the registered test: a second weight vector chosen by the bits of the character
  decided so far (still one linear layer) gives 1.112 on validation and 1.061 on the test files
  (80.2% next-character accuracy).

### Stream B: payment tokens (BankSim, token = category x amount quartile, time split as in study 17)

Test period, 147,874 tokens of 4,099 customers, bits per token:

| model | bits |
|---|---|
| Kneser-Ney n-gram (order 3) | 2.883 |
| context mixer limited to the last 3 tokens | 2.874 |
| context mixer (registered setting) | 2.864 |
| context mixer + side contexts (added arm, see below) | 2.823 |
| **recurrent net (GRU, 64 units, 20,000 weights, 10 minutes on one core)** | **2.780** (second run 2.784) |

- **L1 passed, by little**: 0.019 bits better than the n-gram (0.016 to 0.021), 0.6%.
- **L2 failed**: the recurrent net is 0.084 bits better than the mixer (0.082 to 0.087).
- **L3 passed, by little**: 0.010 bits (0.008 to 0.011). Long context adds almost nothing here.

**What the payment stream contains** (`explore18_decomp.py`, validation). Splitting each model's loss
into three decisions: is the payment transport or not (0.53-0.56 bits), which other category (0.33-0.38),
and the amount quartile (1.93 bits for every model). Two thirds of the bits are the amount, which no
model predicts beyond the category. The recurrent net's lead is entirely on non-transport payments.
Two things explain it:

1. **Views of the past that whole-token contexts cannot express**: which categories occurred among
   the last 8 or 32 payments in any order and whatever the amounts; the last non-transport category
   and how long ago. Added as side contexts (`tokctx.py`), on validation only and before any
   test-period number of this stream was looked at: 2.876 to 2.838 on validation.
2. **Drift**: the share of food payments rises with the position in a customer's stream, from 1.6%
   (first 10 payments) to 5.7% (payments 110-119). The recurrent net tracks it (it predicts 5.1% food
   on validation, truth 5.4%); the mixer, whose tables average the whole training period, predicts
   4.0%. Position as a context or as a numeric input to the mixer recovered only 0.005 bits.

Added arm (**L4a failed, L4b passed**): with the side contexts the mixer is 0.041 bits better than
without (0.039 to 0.043) and still 0.044 behind the recurrent net (0.041 to 0.046). Habit contexts
per category, joint contexts and another binary code moved validation by less than 0.005 bits. The
rest of the gap is features the net learns and the hand-made contexts do not contain.

### The mixer as a fraud signal (protocol of study 17: learn from one half of the customers, score the other)

| model | test bits per token | fraud score AP |
|---|---|---|
| Kneser-Ney 3-gram | 2.951 | 0.100 |
| HMM, 32 states | 2.944 | 0.111 |
| purified state (best of study 17) | 2.894 | 0.128 |
| context mixer | 2.870 | 0.112 |
| context mixer + side contexts | 2.828 | 0.134 |

- The mixer predicts payments better than every sequence model of study 17 (with side contexts 0.065
  bits better than the purified state, 0.064 to 0.067).
- **F1 not confirmed**: as a fraud score the mixer with side contexts is +0.006 AP against the
  purified state (-0.004 to +0.017, inconclusive); without them it is worse (-0.016, failed).
- **F2 mixed**: as one extra feature for boosted trees (F1 0.891 alone), the surprise of the plain
  mixer gives 0.904 (+0.013, +0.005 to +0.021, passed); of the mixer with side contexts 0.895 (+0.004,
  inconclusive). The registered rule picks the setting with the better validation bits, which is the
  second. Study 17's purified-state surprise gave 0.907 (exploratory).
- A better predictor of payments is not a better fraud detector. Three different sequence models
  lift the trees by 0.004 to 0.016.

## Reading

- Where a stream repeats itself inside a document (program text here), looking the past up beats both
  an n-gram and a small recurrent net by a third, at a fraction of the training time. This is the
  answer to "use more characters": 80% of next characters right instead of 61% with 3 characters of
  context.
- Where the structure is in features of the past that nobody wrote down (payment tokens), a small
  recurrent net wins. A count model sees only what its contexts expose; finding those contexts by hand
  closed half of the gap.
- The diagnosis of part 1 needs one correction: on the payment stream the plateau after 16 payments
  is mostly the data. Two thirds of the bits are amounts that nothing predicts.
- Scale: on the public 1 GB text benchmark the top entries all use Transformer networks, with pure
  context mixing behind them (see docs/prior_work.md). Nothing here contradicts that. The claim is
  for megabytes of data and a CPU.

## Changes to the plan, all before the test data was scored

- The recurrent net trained on one core for 40 minutes (stream A) instead of two cores for 20, so the
  other core could run the rest. The first attempt mis-measured its step time (JAX returns before a
  step has finished) and was stopped after two minutes; the budget is now counted in training seconds.
- The n-gram baseline got orders up to 16 and five discounts, because its validation loss was still
  falling at order 10.
- Mixer training (each file predicted before it is added), the step rule and all settings came from
  validation sweeps (`results/results18_dev_*.json`, `logs/run18_dev_*.log`).
- The side-context arm for stream B (L4) and the fraud tests (F1, F2) were added after validation
  analysis and before any test-period number of stream B was computed.

## Limits

- One code base and one simulated payment set. The recurrent nets are small and trained for minutes on
  a CPU; a larger net trained longer would do better on both streams.
- The test files of stream A come from the same library as the training files.
- The mixer needs gigabytes of tables for megabytes of text, and its contexts for text were chosen by
  hand (words, lines, indentation).
- No standard benchmark was run (that needs a download).

# Study 17: one real dataset, BankSim card payments (`banksim.py`, `run17.py`, `explore17_rules.py`)

BankSim (Lopez-Rojas and Axelsson 2014) simulates card payments from real bank data: 594,643 payments
by 4,112 customers at 50 merchants, 7,200 frauds (1.2%). The file is CC BY-NC-SA and is not in this
repository (`BANKSIM_CSV` points to it; here a public GitHub copy of the Kaggle file, SHA-256
ae8a3ec9...a1187daa). Split by time: steps 0-119 training, 120-139 validation (every choice), 140-179
test (147,874 payments, 1,600 frauds). Every feature of a payment uses only its customer's earlier
payments. Intervals resample whole customers.

**Part A, readable rules** (best-first search over rule sets of up to 3 rules of up to 3 conditions,
every candidate checked exactly; 100 conditions; 15,000 candidates in 29 s):

| method | precision | recall | F1 |
|---|---|---|---|
| boosted trees on the same information | 0.882 | 0.901 | **0.891** |
| decision tree, depth 3 | 0.823 | 0.665 | 0.736 |
| rules from the system's search | 0.763 | 0.690 | 0.725 |

- Rules: IF amount >= 244.54; IF merchant = M980657600; IF category = es_leisure AND amount >= 79.65.
- **R1 failed**: rules minus boosted trees -0.167 F1 (-0.185 to -0.149; margin -0.05).
- **R1b failed**: rules minus depth-3 tree -0.011 (-0.019 to -0.004).
- Exploratory, after the test: up to 10 rules reach only 0.735. Rules can only add cases (an OR of
  ANDs); the trees also carve exceptions out of the amount threshold, merchant by merchant.

**Part B, sequence likelihood without labels** (token = category x amount quartile, 60 symbols; models
trained on one half of the customers score the other half; score = surprise of the payment given the
customer's history):

| model | validation AP | test AP | test AUC |
|---|---|---|---|
| purified state (Kraus, 4 operators, D=8) | 0.116 | **0.128** | 0.913 |
| unigram (category x amount rarity, no history) | 0.125 | 0.120 | 0.941 |
| HMM, 32 states | 0.106 | 0.111 | 0.895 |
| 4-gram & purified state | 0.100 | 0.108 | 0.899 |
| Kneser-Ney 4-gram | 0.092 | 0.093 | 0.892 |
| Kraus, complex, D=8 (pure) | 0.090 | 0.093 | 0.929 |
| recurrent net, 32 units | 0.052 | 0.053 | 0.745 |

- **S1 passed**: purified state minus 4-gram +0.034 AP (+0.027 to +0.043), minus HMM +0.016 (+0.011
  to +0.022). **S2 passed**: 4-gram & purified state minus 4-gram +0.014 (+0.011 to +0.018).
- **Correction (28 November 2026, from an outside review, [checked here](docs/review_check.md)).** The
  recurrent net's row is a training artefact, not a measure of the method. It was trained on pieces of
  32 tokens, each ending with the end symbol, and then scored on whole customer streams: it learned to
  expect the end after 32 tokens (study 18 measured 5.3 to 6.7 bits per token beyond 16 payments). A
  recurrent net trained on whole streams was the best model on these tokens in study 18. All other
  models here saw the same pieces; they cannot count to 32, so for them the cost is a slightly inflated
  end probability. S1 and S2 did not involve the recurrent net.
- Without labels every score is far below boosted trees (AP 0.956); history-based models are hurt
  because a third of customers have several frauds, so later frauds look familiar. The planned
  purified state at D=12 would have taken hours per fold on this CPU; D=8 with 1,500 training chunks
  was used (changed before any test score was computed).

**Part C, hybrids.** The pre-registered rule picked the sequence score with the best validation AP,
the unigram: as a rule condition it changed nothing (H-a inconclusive, +0.000) and as a feature it
did not help boosted trees (H-b failed, -0.006 F1, under the study's rule "fail if behind on average"; its interval, -0.014 to +0.001, crosses zero, so under the rule of later studies it is inconclusive). Exploratory, with the purified-state score
instead: boosted trees reach F1 0.907 against 0.891 (+0.016, +0.007 to +0.025) and AP 0.966 against
0.956. The context-aware score adds information the trees lack, but standalone AP was the wrong way
to pick it; this needs confirming on fresh data before it counts.

# Study 16: depth-specific guides (`nnps` with `depth_guides`, `run16_scale.py`, `analyze16d.py`)

From Microsoft's neural-guided deductive search patent (US 11,132,180): the scoring model is chosen by
the level of the decision in the search tree. Built as a switch on the integrated system.

**D2, DeepCoder-style language** (seeds 3-5, 900 test tasks; development seed 100 chose the form: per
line 69.3%, per line x presence 66.7%, presence 62.3%). The per-line guide is 38 boosted-tree models
of "function f at line k" on (task features, k); the search takes each candidate line's probability
from the row of the line it would fill (`nnps.domains.search_lines`, identical to the normal search
when every row is the same).

| guide | solved @1,000 | @10,000 | per seed @10,000 |
|---|---|---|---|
| per-line trees & network | **55.1%** | **75.4%** | 74.7, 73.7, 78.0 |
| trees & network (study 13) | 52.8% | 74.4% | 74.3, 71.7, 77.3 |
| per-line trees | 52.4% | 73.0% | 75.0, 69.7, 74.3 |
| per-line x presence trees | 51.4% | 72.8% | 75.0, 68.7, 74.7 |
| presence trees (study 11) | 49.2% | 70.8% | 72.0, 67.3, 73.0 |
| network (study 11) | 44.9% | 68.6% | 67.0, 66.7, 72.0 |

- **D2 passed**: per-line minus presence trees +2.2 (+0.9 to +3.7); at 1,000 candidates +3.2.
- Per-line trees & network against trees & network +1.0 (-0.2 to +2.2), level; against per-line
  trees alone +2.4 (+0.8 to +4.1).
- Presence trees and trees & network reproduced study 13 exactly on all three seeds.
- The integrated system now uses the per-line guide by default on this language (with the network
  when one is allowed).
- *Notes of 28 November 2026 ([review check](docs/review_check.md)).* (1) The network here and in study
  11 encodes values clipped to +-64, as DeepCoder's encoding does for its own value range, while the
  trees' features see exact values; a third of the tasks have output values beyond the limit. Raising
  the limit to 256 or 1,024 changed the network guide by -1.4 to +2.4 points on development seed 100
  (`explore20_nnclamp.py`, exploratory), so no handicap was measured, but the comparison was not
  like for like. (2) There is no per-line network to match the per-line trees. (3) These 900 test
  tasks are 664 / 190 / 46 tasks of 3 / 4 / 5 lines, so the table is mostly about 3-line programs;
  study 20 uses 150 of each length. (4) The search told apart the same lines in a different order
  and tried functions of the wrong type on the last line; fixing both adds about one point (study 20).

**D1, the loop** (pools 10-14; development pool 100: plain 957, depth bands 947, depth bands &
shared 954). Trees for depths 0, 1-2 and 3 or more, combined with the shared trees by a geometric
mean: 966, 960, 959, 961, 963 against 966, 962, 964, 954, 963; mean 961.8 against 961.8
(**D1 inconclusive**). The loop's guide already has the depth as a feature; splitting the data adds
nothing. 4,809 + 3,915 reported solutions re-executed.

# Study 15: hybrids of the tested solutions (`run10_loop.py` LOOP_GUIDE and SEQ_DREAM ensembles, `run15_seqhyb.py`, `analyze14o.py`, `analyze20.py`)

Hybrid versions of the components that had none, each pre-registered against the best existing
version. Loop results against study 13's all-parts loop (961.8), pools 10-14; development pool 100
chose and gated the variants (plain loop 957, trees & neural net 964, trees & tensor train 959).

| variant | end per pool | mean | against study 13 |
|---|---|---|---|
| guide: trees & neural net (geometric mean) | 974, 962, 962, 967, 962 | 965.4 | +3.6 (H5 inconclusive, ahead in 2 of 5) |
| guide: trees & tensor train (geometric mean) | 969, 964, 964, 959, 961 | 963.4 | +1.6 (H5 inconclusive, ahead in 3 of 5) |
| practice tasks from the 4-gram & Kraus ensemble | 966, 953, 960, 960, 960 | 959.8 | -2.0 (H6c failed) |

Sequence models, offline on study 14's splits (964 held-out programs):

| model | bits per token | against the 4-gram |
|---|---|---|
| 4-gram & recurrent net (neural reference) | 3.053 | +0.109 |
| 4-gram & Kraus, 4 operators per symbol, D=12 (geometric mean) | 3.108 | +0.054 (+0.039 to +0.069; H6a passed) |
| 4-gram | 3.162 | |
| Kraus, 4 operators per symbol, D=12 (locally purified state) | 3.223 | -0.060 (-0.092 to -0.028; H6b failed) |

- Development pool only: Kraus with 4 operators at D=16, 3.329 bits (D=12: 3.322); Kraus started as an
  exact smoothed bigram (D=25), 3.420 real and 3.338 complex; averages instead of geometric means were
  slightly worse for every pair.
- **Correction (28 November 2026, from an outside review, [checked here](docs/review_check.md)).** The
  "bigram start" was not the bigram model. With one operator per symbol a bigram is not a valid
  starting point, and the orthonormalisation step that makes it valid changes it: on a random table
  with 25 symbols the starting predictions are 1.76 bits per symbol away from the bigram's. An exact
  start needs as many operators per symbol as there are states. The two numbers above therefore say
  nothing about starting from a bigram. No registered test used this start.
- The geometric-mean ensemble of guides was the form that won on the scale test (study 13); inside the
  loop its gain is small and uneven across pools.
- 19,252 reported solutions re-executed.

# Study 14: quantum-inspired sequence models over programs (`seqmodels.py`, `run14_offline.py`, `analyze14o.py`, `analyze19.py`)

Tests the models of the quantum-inspired language-model proposal (MMLM-QI-001) and of a second design
(MPS trained by DMRG sweeps), with programs in place of text: 24 primitives plus an end symbol,
programs of at most 7 steps. Corpus per pool: the programs study 13's loop solved, split 72/8/20
(training, validation for early stopping, test). Sizes and settings chosen on development pool 100.

| model (pools 10-14, 964 test programs) | bits per token | parameters |
|---|---|---|
| Kneser-Ney 4-gram | **3.162** | 2,705 |
| small recurrent net (GRU, 32 units) | 3.164 | 5,945 |
| Kneser-Ney 3-gram | 3.173 | 1,380 |
| Kraus, complex, D=8, two operators per symbol (mixed states) | 3.290 | 6,416 |
| HMM, 32 states | 3.310 | 1,856 |
| Kraus, real, D=11 | 3.348 | 3,036 |
| Kraus, complex, D=8 | 3.353 | 3,216 |
| Kraus, complex, D=4 | 3.411 | 808 |
| spectral weighted automaton, rank 16 | 3.445 | 6,201 |
| Kraus, real, D=6 | 3.486 | 906 |
| MPS (Born machine), DMRG-style sweeps, bond dimension 16 | 3.566 | 33,545 |
| unigram | 4.021 | 25 |

- Kraus models: P(s | rho) = Tr(K_s rho K_s^dagger), sum K^dagger K = I kept exactly by a QR
  parametrisation trained with Adam; every next-symbol distribution checked to sum to 1. Cayley
  retraction on the Stiefel manifold (Adhikary et al. 2020) with a fixed step converged worse on the
  development pool (4.23 against 3.48 bits at D=4).
- **Q1 failed** at the main size: complex D=8 minus real D=11, -0.005 bits (-0.034 to +0.025). At
  the small size complex helps: complex D=4 against real D=6, +0.075 (+0.043 to +0.106).
- **Q2 failed**: the 4-gram is 0.191 bits per token better than complex Kraus D=8 (0.152 to 0.228),
  with fewer parameters.
- **Q5 failed**: the DMRG-trained MPS is 0.213 bits worse than complex Kraus D=8 (0.153 to 0.273)
  with ten times the parameters; position-specific tensors overfit about 700 training programs.
  Entanglement entropy across its cuts is highest between the first positions (2.4-3.4 bits) and
  falls towards the end. Each sweep step is a local gradient step on the merged pair of tensors.
- Mixed states help: two operators per symbol beat one by 0.063 bits (0.041 to 0.085), at twice the
  parameters.

**In the loop** (study 13's all-parts loop, pools 10-14, end of loop against 961.8):

| variant | end per pool | mean | against study 13 |
|---|---|---|---|
| practice tasks sampled from complex Kraus D=8 | 973, 955, 966, 958, 962 | 962.8 | +1.0 (Q3 inconclusive, ahead in 3 of 5) |
| practice tasks sampled from the 4-gram | 957, 961, 958, 956, 960 | 958.4 | -3.4 (Q3 failed) |
| 4-gram prior multiplied into the guide (weight 0.25) | 964, 959, 965, 962, 958 | 961.6 | -0.2 (Q4 failed) |

- Practice tasks sampled symbol by symbol start slower (880 against 903 after round 1) and catch up.
  The guide already sees the previous action and the depth, so a prior over the whole prefix adds
  little.
- 19,223 reported solutions re-executed.
- Not tested here: language or equation corpora, tree networks and MERA, pregroup grammars,
  PPMI/SVD initialisation, and the proposals' scaling and hardware claims.

# Study 13: hybrids of the best parts (`run11.py` ensemble arms, `run10_loop.py` ALLd with B_ROUND=600; `analyze16-18.py`)

**Guides on the scale test (H1).** Ensembles combine the guides' presence probabilities, as a
geometric mean (`a&b`) or an average (`a|b`). Development seed 100 chose the form: trees & neural net
70.3%, average 70.0%, with the Tsetlin machine added 70.0%, trees & Tsetlin 62.7% (trees alone 62.3%,
neural net 61.7%). Seeds 3-5, 900 test tasks, single guides re-run in the same process (identical to
study 11):

| guide | solved @1,000 | @10,000 | per seed @10,000 |
|---|---|---|---|
| trees & neural net | **52.8%** | **74.4%** | 74.3, 71.7, 77.3 |
| trees alone | 49.2% | 70.8% | 72.0, 67.3, 73.0 |
| trees & Tsetlin machine | 43.2% | 69.7% | 71.3, 65.7, 72.0 |
| neural net alone | 44.9% | 68.6% | 67.0, 66.7, 72.0 |
| Tsetlin machine alone | 32.1% | 55.7% | 59.0, 53.3, 54.7 |

- **H1a passed**: trees & neural net minus trees +3.7 (+2.0 to +5.3); at 1,000 candidates +3.6
  (+1.6 to +5.6); against the neural net alone +5.9 (+4.0 to +7.8).
- **H1b passed**: trees & Tsetlin minus the neural net +1.1 (-1.2 to +3.4). But the ensemble is 1.1
  points below trees alone: the Tsetlin machine adds nothing, and the pass comes from the trees.
- 3,052 reported programs re-executed.

**The loop (H2, H2c).** Every part that won in studies 7-12 together: library as actions, matching
for round 0, practice tasks, and 600 candidates per unsolved task per round. Pools 10-14.

| loop (mean of 5 pools) | round 0 | 1 | 2 | 3 | 4 | 5 | executions |
|---|---|---|---|---|---|---|---|
| all winning parts | 674.0 | 902.8 | 940.2 | 951.6 | 958.0 | **961.8** | 780k |
| without practice tasks, 800 candidates | 688.8 | 874.6 | 920.4 | 932.6 | 939.2 | 942.8 | 740k |
| practice tasks, 300 candidates (study 12) | 622.2 | 865.0 | 909.4 | 927.2 | 936.8 | 941.8 | 597k |
| without practice tasks, 600 candidates | 674.0 | 855.2 | 908.0 | 923.2 | 931.8 | 936.0 | 619k |

- **H2 passed**: above both the practice-task loop at 300 (+15 to +22) and the 600-candidate loop
  without practice tasks (+19 to +48) in all five pools.
- **H2c passed**: above the loop without practice tasks at 800 candidates, which used 5% fewer
  executions, in all five pools (+20, +20, +20, +18, +17; mean +19.0).
- Reading: at 300 candidates practice tasks were worth only +5.8 at equal compute (study 12); at the
  larger budget they are worth +19. Extra search alone flattens out (936 at 600, 943 at 800);
  practice tasks keep the guide improving as the budget grows.
- 14,198 + 9,523 reported solutions re-executed.

# Study 12: practice tasks in the loop (`run10_loop.py` arms ALLd and ALLf; `analyze12-14.py`)

Each round, the combined loop of study 10 also trains on 3,000 practice tasks: random programs
sampled from the system's own action distribution (actions weighted by how often its solutions use
them, lengths drawn from its solutions), run on random inputs and kept if the outputs are
informative. Executions spent making them are counted. Pools 10-14, idiom regime, 7-step programs,
1,000 tasks, 300 candidates per unsolved task per round unless stated.

| solved of 1,000 (mean of 5 pools) | round 0 | 1 | 2 | 3 | 4 | 5 | executions |
|---|---|---|---|---|---|---|---|
| combined loop + practice tasks | 622.2 | 865.0 | 909.4 | 927.2 | 936.8 | **941.8** | 597k (291k making practice tasks) |
| combined loop (study 10) | 622.2 | 807.8 | 866.0 | 889.8 | 900.6 | 906.6 | 396k |
| study 5's best loop | 231.2 | 696.2 | 856.6 | 887.2 | 900.8 | 908.0 | not recorded |
| combined loop, 450 candidates | 651.2 | 835.0 | 896.6 | 915.8 | 921.6 | 924.4 | 511k |
| combined loop, 600 candidates | 674.0 | 855.2 | 908.0 | 923.2 | 931.8 | 936.0 | 619k |

- **T3b passed**: ends higher than study 5's best loop in all five pools (+56, +29, +33, +22, +29;
  mean +33.8).
- **T3c passed, but under-matched**: higher than the 450-candidate loop in all five pools (+17.4),
  which used 17% fewer executions.
- **T3d inconclusive**: against the 600-candidate loop, which used 4% more executions, +5, +2, +26,
  -1, -3 (mean +5.8, ahead in 3 of 5).
- Reading: practice tasks are a cheap way to spend compute, worth a few tasks at equal executions;
  the jump above 910 comes mostly from compute. The 600-candidate loop also took less wall time
  (about 500 s against 720-970 s per pool, on a shared machine), because training on practice tasks
  costs time that executions do not count.
- **Development pool only (pool 100)**: practice tasks chosen at the frontier, asymmetric self-play
  style (9,000 drawn, those the previous guide cannot solve in 30 candidates kept first), ended at
  941, the same as plain practice tasks (941), after 2.8 times the executions. Not run on test pools.
- All 13,782 + 9,331 + 9,389 reported solutions re-executed on regenerated pools.

# Study 11: scale test on a DeepCoder-style language (`deepcoder.py`, `run11.py`, `tsetlin.py`, `analyze11.py`)

38 functions (HEAD, LAST, TAKE, DROP, ACCESS, MINIMUM, MAXIMUM, REVERSE, SORT, SUM, ten MAPs, four
FILTERs, four COUNTs, five ZIPWITHs, five SCANL1s), integer and list inputs, values -20..20,
straight-line programs. As in DeepCoder, a guide predicts from the input-output examples which
functions the program uses, and best-first search enumerates programs in that order. Training: 30,000
programs of 1-5 lines; test: 300 programs of 3-5 lines per seed, seeds 3-5. Budget 10,000 candidates.

| guide | solved @1,000 | @10,000 | 5-line programs | vs neural net @10,000 (95% interval) | training |
|---|---|---|---|---|---|
| boosted trees on generated features | 49.2% | **70.8%** | 37.0% | +2.2 (-0.2 to +4.7) | 229 s |
| DeepCoder's neural architecture | 44.9% | 68.6% | 39.1% | | 93 s |
| trees x matching | 48.6% | 70.3% | 39.1% | +1.8 (-0.7 to +4.2) | 229 s |
| neural net x matching | 45.7% | 68.0% | 39.1% | -0.6 (-1.4 to +0.2) | 93 s |
| Tsetlin machine | 32.1% | 55.7% | 30.4% | -12.9 (-15.8 to -10.1) | 96 s |
| matching, no training | 28.6% | 45.3% | 28.3% | -23.2 (-26.4 to -20.0) | 0 |
| blind | 21.6% | 38.1% | 26.1% | -30.4 (-33.7 to -27.2) | 0 |

- **S11 passed**: trees minus the neural net, lower end of the interval above -2 points. At 1,000
  candidates the trees are clearly ahead (+4.3, +1.6 to +7.0).
- Features: feature programs over the language's own list functions (study 4 style, with an exact
  difference template added), 592 per input slot; no hand-written features, no neural network.
- The neural net is DeepCoder's architecture (value embeddings, three dense layers, averaged over
  examples) trained on CPU on the same 30,000 programs, not DeepCoder's full-scale training, so this
  is parity with that baseline, not with published DeepCoder numbers.
- **Tsetlin machine** (written for this project in C, no library): one machine per function on its
  own 128 most informative bits of the generated features, 200 clauses, automata with 256 states;
  vote counts made into probabilities by a logistic fit on validation data. Best of six settings on
  development seed 100 (45.3%, 45.7%, 47.3%, 48.3%, 43.7%, 34.3% there). Against trees -15.1 (-17.8
  to -12.6). Its rules are readable conjunctions of feature tests, but they rank the functions less
  sharply than the trees' probabilities.
- 3,751 reported programs re-executed on regenerated test tasks.

# Study 10: everything in one loop (`run10_loop.py`)

Each round: mine the library; use it as actions (study 7) and as feature transforms (study 5);
select 120 + up to 40 built features (studies 4-5); train per-action trees on the loop's own
solutions. Round 0 is searched by training-free matching on generated features (study 9), so no
hand-written feature appears anywhere in the guide. Compared with study 5's best loop (built
features + library as features, primitive actions) on pools 10-14, idiom regime, 7-step programs.

| solved of 1,000 (mean of 5 pools) | round 0 | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|---|
| combined loop | 622.2 | 807.8 | 866.0 | 889.8 | 900.6 | 906.6 |
| study 5's best loop | 231.2 | 696.2 | 856.6 | 887.2 | 900.8 | 908.0 |

- **T3 failed**: at the end the combined loop is -1.4 tasks on average (+11, -5, -1, -15, +3).
- It gets there faster: +24.4 tasks averaged over rounds 1-5, ahead in all five pools.
- Development pool: adding the hybrid guide (trees x matching) in every round lowered the end to
  893 (against 905); look-ahead was not added because it wins only by running every operation at
  every step.
- Reading: on this budget the loops converge to about 910 of 1,000; the parts that each helped
  change how fast the loop gets there, not where it ends.

# Study 9: hybrid guides (`run9.py`, `manylearn.Mix`)

Same 200-operation language, data and test tasks as study 6 (seeds 3-5), so every result pairs
task by task with studies 6 and 8. Two changes, both fixed on development seed 100:

- **Id dropout**: while training the tensor train, the identity of 30% of the operations is hidden
  at random in every step, so the description path has to carry the score (a standard zero-shot
  training trick). Operations without training data are scored as "unknown".
- **Hybrid**: p = p_tensor-train x p_matching^0.25, renormalised (both experts must agree).

| solved within 1,000 (900 tasks) | all trained | 40 unseen |
|---|---|---|
| tensor train (study 6) | 81.0% | 75.4% |
| tensor train with id dropout | 80.0% | 77.3% |
| **hybrid: tensor train with id dropout x matching** | **82.9%** | **79.3%** |
| neural net with descriptions (study 6) | 82.2% | 78.3% |
| neural net with id dropout | 82.0% | 78.1% |
| hybrid with the neural net instead | 83.0% | 80.3% |
| per-operation trees (study 6) | 80.0% | 52.9% |

- **T1 passed**: hybrid minus neural net with descriptions +0.7 (95% interval -1.1 to +2.3) all
  trained, +1.0 (-0.7 to +2.7) unseen; the rule asked for a point estimate of zero or more and a
  lower end above -2 in both.
- Fairness check: the same hybrid built on the neural net is level with it (-0.1, -1.0; both
  intervals include zero). The non-neural guide is level with the neural one, not ahead.
- At 100 candidates the hybrid solves 62.1% / 59.4% against 61.0% / 54.7% for the neural net with
  descriptions.
- **T2 failed**: matching on generated features (programs over the 24 primitives with the generic
  kit plus an exact-difference template, 673 features, sharpness 0.03 from the development seed)
  solves 66.7% on unseen operations against 69.4% for matching on hand-written features: -2.8
  (-4.4 to -1.1), beyond the -2 margin. Against blind: +43.4. Two variants tried afterwards on the
  development seed (one-sided comparisons; a target fixed-point test for every operation) did not
  improve it (69.3%, 69.0% against 69.0%) and were not run on the test seeds.

# Study 8: a guide that needs no training (`manylearn.Match`)

**Idea.** The search row describes the transformation still needed (current state to target) with
the 60 hand-written + grammar features and the exact-difference block. An operation's description
is the same features computed on what it does: run it on three fixed batteries of five random lists,
and describe each (input, output) pair. A training-free guide scores each operation by agreement:
every feature on which the two agree adds -log(share of operations with that description value), so
rare agreements count more, averaged over the batteries; p(op) is proportional to exp(0.5 x score).
The sharpness 0.5 was chosen on the development seed. Nothing is trained on any task.

This is the program-search version of attribute-based zero-shot classification (classes described by
attributes; Lampert, Nickisch and Harmeling, 2009). Related synthesis work samples operators'
input-output behaviour to learn abstract transformers (Atlas, Wang, Dillig and Singh 2018). I did not
find this exact training-free matching in program synthesis; the search was not exhaustive.

**Z1, zero-shot search** (study-6 test tasks, seeds 3-5, 900 per setting, solved within 1,000 candidates):

| | 24 operations | 100 | 200 | 200, 40 held out |
|---|---|---|---|---|
| blind | 50.7% | 24.1% | 21.0% | 23.2% |
| matching, no training | 92.9% | 74.2% | 70.1% | 69.4% |
| per-operation trees, trained on 20,000 tasks | 99.6% | 86.2% | 80.0% | 52.9% |
| best trained guide | 99.6% | 87.3% | 82.2% | 78.3% |

Matching minus blind: +42.2, +50.1, +49.1, +46.2 points; minus per-operation trees on held-out
operations: +16.6 (95% interval +13.1 to +19.8). Passed. At 100 candidates on held-out operations
matching (48.1%) equals the trained tensor train (48.6%) and beats per-operation trees (33.0%).

**Z2, the loop started from matching** (idiom regime, 7-step programs, pools 10-14, the study-7 loop
with round 0 searched by matching instead of blind search):

| solved of 1,000, mean of 5 pools | round 0 | round 1 | round 2 | round 3 | round 4 | round 5 |
|---|---|---|---|---|---|---|
| trees + library, started blind | 231.2 | 649.0 | 801.0 | 846.6 | 864.4 | 872.6 |
| trees + library, started from matching | 628.6 | 768.0 | 828.8 | 851.6 | 867.8 | 876.4 |
| trees, primitives, started blind | 231.2 | 623.0 | 771.0 | 824.2 | 840.8 | 849.4 |
| trees, primitives, started from matching | 628.6 | 762.8 | 814.6 | 842.8 | 857.6 | 864.8 |

- Round 0: matching solves 615-645 tasks per pool before anything is learned, against 225-237 for
  blind search, close to what the learned loops reach after one round of learning (601-649 on average).
- Primary test (trees + library): +31.8 tasks averaged over rounds 1-5, ahead in four of five pools
  (pool 14: -3.6). Inconclusive by the rule. End of loop: +3.8.
- Trees on primitives: +46.8 over rounds, five of five; +15.4 at the end. Tensor train + library:
  +37.2, four of five; +10.4 at the end.
- In development, multiplying the trained guide by matching in every round hurt (800 against 873).

**Reading.** A system can search usefully before it has learned anything, and can use operations it
has never seen, if it describes "what is needed" and "what this operation does" in the same terms.
Inside the loop this is a head start, not a higher ceiling.

# Study 7: the learned library as actions (`run7_loop.py`)

Loop rules of studies 1, 2 and 5 (1,000 tasks, round 0 blind, five rounds of learning from own
solutions, 300 candidates per task per round). Actions: the 24 primitives, or the primitives plus a
library re-mined every round (study-2 miner, up to 24 two- or three-step sequences). A library action
counts as one candidate; primitive executions are reported too. Training rows come from the system's
own solutions segmented into the current actions. Situation features are identical in every arm.
Fresh pools 10-14.

| end of loop (mean of 5 pools) | idiom, 7 steps | uniform, 5 steps |
|---|---|---|
| blind, primitives | 346.8 | |
| blind, primitives + library | 269.6 | |
| per-action trees, primitives | 849.4 | 877.2 |
| per-action trees, primitives + library | 872.6 | 867.8 |
| tensor train over action descriptions, primitives | 825.6 | 862.8 |
| tensor train over action descriptions, primitives + library | 857.6 | 849.4 |

- **H7a passed** (idiom): the library as actions with the tensor train, +36.4 averaged over rounds
  and +32.0 at the end, five of five pools. With trees: +25.0 and +23.2, five of five.
- **H7b failed**: inside the loop the tensor train is behind per-action trees (-27.0 over rounds,
  ahead in no pool). The loop trains on a few hundred to a few thousand rows, where the trees do better.
- Blind search with the library is 77 tasks worse than without it, as in study 2: without a guide,
  a bigger action space only dilutes the budget.
- Uniform regime (no recurring structure to find): the library hurts slightly (trees -9.4, tensor
  train -13.4 at the end).
- Gains sit in long programs: 6-7 step tasks solved 66.6% (trees, primitives) against 71.8% (trees +
  library). The library arm used about 10% more primitive executions (0.70M against 0.63M per pool).

# Study 6: hundreds of operations (`manyops.py`, `manylearn.py`, `run6.py`)

**Language.** The 24 primitives plus families with an argument (add k, multiply by k, keep values
above k, take k, rotate by k, clamp at k, ...): 223 behaviourally distinct operations, none of which
lengthens a list. Languages of 24, 100 and 200 operations (each contained in the next), programs of
1-4 steps, 1,000 candidates per task.

**Operation descriptions.** Computed from behaviour only: the situation features of (battery,
operation(battery)) on three fixed batteries; 87, 132 and 154 informative columns.

**Guides** (situation features identical everywhere; only the representation of an operation changes):
per-operation trees (LightGBM multiclass); ranking trees over (situation, description, id); a tensor
train over situation x operation (a matrix product state on each side, contracted through a bond
matrix; configuration fixed on the development seed: bond 32, no per-step renormalisation, so it
behaves like an Exponential Machine, Adam); a neural net with an id-only output layer; a neural net
that also sees the descriptions. Cold start: 40 of the 200 operations held out of training and
validation, every test task uses at least one.

| solved within 1,000 (seeds 3-5, 900 tasks) | 24 | 100 | 200 | 200, cold start |
|---|---|---|---|---|
| blind | 50.7% | 24.1% | 21.0% | 23.2% |
| per-operation trees | 99.6% | 86.2% | 80.0% | 52.9% |
| ranking trees | 99.4% | 87.0% | 79.2% | 71.7% |
| tensor train (description + id) | 99.6% | 86.1% | 81.0% | 75.4% |
| neural net (id only) | 99.4% | 87.3% | 81.8% | 69.2% |
| neural net (description + id) | 99.2% | 86.8% | 82.2% | 78.3% |

- **S1 not passed**: at 200 operations with all trained, tensor train minus per-operation trees
  +1.0 (95% interval -0.7 to +2.7). All guides are within about 2 points; the neural net (id only)
  is 1.8 ahead of per-operation trees (-3.4 to -0.1). My earlier worry, that separate trees per
  operation would fall apart at hundreds of operations, did not materialise when every operation
  has training data.
- **S2 passed**: on held-out operations the tensor train is +22.6 ahead of per-operation trees
  (+19.4 to +25.6); ranking trees +18.8.
- **S3 failed**: with descriptions on both sides, the neural net is ahead of the tensor train on
  held-out operations by 2.9 points (-4.6 to -1.3), beyond the -2 margin; at 200 operations all
  trained the gap is -1.2 (-2.8 to +0.3).
- Descriptions help the neural net only for new operations (+9.1), not when all are trained (+0.4).
- Cost: ranking trees score every operation separately, 3-13 ms per candidate against 0.3-1.5 ms
  for the others. The tensor train takes the longest to train (210-450 s; the others 30-330 s).
- Development: the tensor train first used per-step renormalisation (77.7% at 200 operations);
  removing it gave 80.7-82.0%. Five tensor-train configurations were tried on the development seed;
  the neural nets kept the defaults of the earlier studies.

# Study 5: the loop on features it builds itself, and its library as feature programs (`run5_loop.py`)

Two questions. Does the self-improvement loop of studies 1-2 still work, and work better, when the
features are built by the system from its own solutions instead of written by me (H-A)? And when the
system mines a library from its solutions, do the library's operations, used as feature programs,
make the loop compound faster (H-B)?

## Setup

- **Loop**, unchanged from studies 1-2: a pool of 1,000 tasks, no reference programs shown; round 0
  is blind search with 300 candidates per task; then five rounds of (learn only from the system's own
  solutions, 300 more candidates on every unsolved task). Boosted trees and the 24 primitives as
  actions in every arm; only the features differ.
- **Fresh pools 3-7**, five per setting (pools 0-2 were used by studies 1-2; pool 100 is development).
  Settings: idiom regime (tasks composed from 24 hidden idioms) with programs up to 5 and up to 7
  steps; uniform regime up to 5 steps.
- **Arms**
  - *hand-written*: the 60 hand + grammar features (the study-2 loop, repeated on these pools).
  - *built*: 160 features synthesised from the primitives (study 4, one-sided pool), re-selected
    every round from the solutions found so far.
  - *built + library*: the 120 best built features, plus up to 40 features that use a library
    operation as their transform. The library is re-mined every round with the study-2 miner (the
    up-to-24 n-grams, n = 2 or 3, that save the most steps in the system's own solutions); sequences
    that behave like the identity, a primitive or an earlier entry are dropped. The 40 are chosen
    stage-wise (`featsynth.select_added`): candidates enter boosted trees together with the 120 base
    features and the ones with the largest gain are kept, so nothing is displaced.
  - *built + random compositions* (control, 7-step idiom setting only): the same, with every mined
    sequence replaced by a random sequence of the same length.

## Criteria fixed before the fresh-pool runs

- **H-A** per setting: pass if *built* ends with more tasks solved than *hand-written* in all five
  pools; fail if fewer on average; otherwise inconclusive.
- **H-B** in the 7-step idiom setting, on the mean number solved over rounds 1-5: pass if
  *built + library* beats *built* in all five pools and beats the random control in at least four
  of five pools with a positive mean difference; fail if it does not beat *built* on average;
  otherwise inconclusive. End-of-loop counts and the other two settings reported alongside.

## Results (5 fresh pools per setting, tasks solved of 1,000, mean over pools)

| end of loop (after round 5) | idiom, 7 steps | idiom, 5 steps | uniform, 5 steps |
|---|---|---|---|
| blind search, same total budget | 358.2 | 512.4 | 407.6 |
| hand-written features | 846.6 | 941.6 | 869.2 |
| built features | 884.6 | 960.0 | 905.6 |
| built features + own library | 898.4 | 963.0 | 914.0 |
| built features + random compositions | 903.6 | not run | not run |

| mean over rounds 1-5 | idiom, 7 steps | idiom, 5 steps | uniform, 5 steps |
|---|---|---|---|
| hand-written features | 779.9 | 901.8 | 827.5 |
| built features | 816.9 | 918.0 | 855.3 |
| built features + own library | 837.9 | 925.6 | 869.2 |
| built features + random compositions | 828.6 | not run | not run |

Round by round, idiom regime, 7 steps (every arm starts from the same blind round, 244.4):

| | round 1 | round 2 | round 3 | round 4 | round 5 |
|---|---|---|---|---|---|
| hand-written | 625.8 | 772.2 | 817.8 | 837.2 | 846.6 |
| built | 648.6 | 816.6 | 859.0 | 875.8 | 884.6 |
| built + own library | 682.2 | 840.4 | 877.0 | 891.4 | 898.4 |
| built + random compositions | 657.4 | 822.4 | 868.4 | 891.2 | 903.6 |

- **H-A: passed in all three settings.** *Built* minus *hand-written* at the end of the loop, per
  pool: +40, +50, +63, +27, +10 (idiom 7); +13, +25, +8, +15, +31 (idiom 5); +35, +30, +23, +58, +36
  (uniform). Means +38.0, +18.4, +36.4; ahead in 15 of 15 pools.
- **H-B: passed by the rule, with a qualifier.** Mean over rounds, *built + library* minus *built*,
  per pool: +25.2, +28.8, +2.8, +19.8, +28.2 (mean +21.0, five of five). Against the random control:
  +5.4, +17.6, +5.0, +6.0, +12.4 (mean +9.3, five of five). The qualifier: the advantage is a head
  start. At the end of round 5 the library arm is +13.8 ahead of *built* (four of five pools) but
  -5.2 behind the random control (ahead in one of five).
- Secondary settings: idiom 5 steps, library minus built +7.6 over rounds (four of five pools),
  +3.0 at the end (three of five). Uniform, where no hidden library exists: +13.9 over rounds (five
  of five), +8.4 at the end (four of five).
- The gains sit in long programs. Solved at the end among 6-7 step tasks (idiom 7): hand-written
  66.4%, built 72.9%, built + library 75.4%, built + random 76.6%.

## Reading

1. The loop no longer needs my features. It builds its own each round from whatever it has solved,
   and ends higher in every pool.
2. Library operations used as feature programs speed up the early rounds: after round 2 the library
   arm has solved 840 tasks, a level the hand-written loop reaches between rounds 4 and 5.
3. Most of that is multi-step look-ahead as such, not the learned library. Random 2-3 step
   compositions give +11.7 of the +21.0 over rounds and all of the end-of-loop gain. Mined sequences
   help in the uniform regime too, where there is nothing to recover. Only 3-5 of the ~23 mined
   entries behave like a hidden idiom in the 7-step setting (5-7 in the 5-step setting); the rest
   are equivalent forms and fragments.
4. Almost none of the added features is the obvious one, "this library operation applied to the
   state gives the target" (0.1%). They are softer comparisons such as
   `min(tgt) - min([cumsum>sort](cur)) constant?`: 48% apply the operation to the state only,
   41% to the target only, 11% to both.

## Cost

Equal candidates in every arm; wall-clock per pool is not equal.

| seconds per pool (mean) | idiom, 7 steps | idiom, 5 steps | uniform, 5 steps |
|---|---|---|---|
| hand-written | 102 | 51 | 79 |
| built | 224 (47 selecting) | 133 (49) | 193 (45) |
| built + library | 284 (99 selecting) | 201 (104) | 231 (98) |
| built + random compositions | 294 (98) | | |

## Development-pool observations (pool 100 only, not confirmed)

- Letting library features compete with ordinary ones for the same 120 slots made the loop worse:
  872 against 900 at the end (7 steps), 964 against 974 (5 steps). The same happened with random
  compositions (883 / 976) and with the true hidden idioms (870 / 969). Hence the stage-wise design.
- Supplying the true hidden idioms as the library (stage-wise) did no better than the mined one:
  876 against 910 (7 steps), 977 against 971 (5 steps).
- 120 against 160 built features: 974 / 969 (5 steps), 900 / 896 (7 steps).
- Arms that should behave alike differed by up to about 20 tasks on one 7-step pool.

## Limits

- Five pools per setting. The pool is the independent unit, because all tasks in a pool share one
  learner; the task-level intervals in `results/analysis5_output.txt` understate loop-to-loop
  variation.
- *Built* features include one-sided ones (one step of look-ahead), which my hand-written set never
  had. H-A compares what the system chooses to build with what I wrote, not equal information.
- The library is used only as feature programs. Using it as actions is the classic route (the
  Exploration-Compression algorithm, DreamCoder); in study 2 macro-actions without a learned policy
  hurt, and macro-actions with a learned policy were not tested here.
- The neural loops of study 2 were not repeated on these pools.
- All 51,824 reported solutions were re-executed on regenerated pools (`recheck5.py`).

# Study 4: can the system produce its own features? (`featsynth.py`)

Study 3 left one clear neural advantage: a network with a shared encoder learns from raw numbers
what boosted trees only get from features I supplied (15 hand-made ones plus a 45-feature grammar
with hand-picked aggregates and predicates such as "all even", "ascending", "number of distinct
values"). This study removes that supply without using a neural network.

## Method

A candidate feature is a tiny program assembled from two sources.

- **From the language itself (generated, not chosen):** a transform `T`, which is the identity or one
  operation of the language. List language: its 24 primitives. Loop language: every grammatical loop
  body of at most 2 tokens that emits something, used as a list-to-list function, with bodies that
  behave identically on a random battery merged; 41 remain. They are compiled to Python functions
  and checked against the interpreter on all 16,044 bodies of up to 3 tokens (`test_featsynth.py`).
- **A fixed kit, generic to lists of integers:** six reducers (len, sum, min, max, first, last), six
  list relations (equal, prefix, suffix, subsequence, sub-multiset, subset), and five templates:
  the order of `r(T(target))` against `r(T(state))`; whether that difference is zero / the same in
  every example / varying; a list relation between `T(target)` and `T(state)`; elementwise order;
  and the fixed-point test `T(x) == x`. Every feature is pooled over the five examples.

"State" is whatever the interpreter exposes at a search node: the current list in the list language;
the emitted list, the two variable traces, the guard-selected elements and the input in the loop
language (the same objects the study-3 features and the raw-number network were given).

- **Symmetric pool** (same `T` on both sides; describes the pair, as my hand-written set does):
  523 candidates in the list language, 4,236 in the loop language.
- **One-sided pool** (also `T` on one side only, so `T(state)` against the target is one step of
  look-ahead): 1,435 and 12,026 candidates.
- **Selection, training tasks only** (2,500 tasks in the list language, 1,200 in the loop language):
  rank by mutual information with the next token, drop identical columns keeping the simplest, keep
  300, fit boosted trees, keep the 120 with the largest split gain.

Everything else is the study-3 forward system unchanged: boosted trees, the same 20,000 training
tasks, best-first search, 1,000 candidates, the same 900 test tasks per setting (seeds 6-8), so each
result pairs task by task with study 3. All design choices were made on development seed 100. The
study-3 hand-feature runs were repeated inside this study and reproduce the stored results exactly
(7 of 7 repeated runs).

## Criteria fixed before the fresh-seed runs

- **F1** synthesised (symmetric pool) against hand-written features: pass if the 95% interval of
  the paired difference lies above -2 points in all three settings; fail if the difference is below
  -2 in any; otherwise inconclusive.
- **F2** synthesised beats boosted trees on raw numbers, interval above zero (list, 5 steps).
- **F3** against the raw-number network (DeepSets): reported, no pass/fail.
- **F4** the kit cut down to "length, first, last, equal, greater/less": reported as a cost.
  One-sided features reported separately because they carry look-ahead information.

## Results (seeds 6-8, 900 test tasks per setting, solved within 1,000 candidates)

| | list, 5 steps | list, 7 steps | loop language |
|---|---|---|---|
| blind | 35.2% | 24.3% | 32.7% |
| boosted trees on raw numbers (study 3) | 86.7% | not run | 76.0% (one seed) |
| boosted trees, hand-written features (study 3) | 97.1% | 84.6% | 86.0% |
| **boosted trees, synthesised features, symmetric pool** | **97.7%** | **86.4%** | **85.4%** |
| boosted trees, synthesised features, one-sided pool | 98.0% | 89.1% | 87.2% |
| boosted trees, synthesised, cut-down kit, symmetric | 96.4% | 82.8% | 86.4% |
| boosted trees, synthesised, cut-down kit, one-sided | 98.1% | not run | not run |
| boosted trees, 60 synthesised features (symmetric) | 96.2% | not run | not run |
| DeepSets on raw numbers (study 3) | 96.7% | 85.3% | 84.7% |
| hand-written features + look-ahead scorer (study 3) | 99.2% | 95.1% | 91.1% |

Paired differences in points, 95% bootstrap intervals over tasks:

| | list, 5 steps | list, 7 steps | loop language |
|---|---|---|---|
| F1 synthesised - hand-written | +0.6 (-0.3 to +1.4) pass | +1.9 (+0.2 to +3.6) pass | -0.6 (-2.0 to +0.8) inconclusive |
| same, at 100 candidates | +3.1 (+1.1 to +5.1) | +4.2 (+2.0 to +6.4) | +0.4 (-1.3 to +2.1) |
| F2 synthesised - raw-number trees | +11.0 (+9.0 to +13.1) pass | | +9.7 (+6.3 to +13.3), one seed |
| F3 synthesised - DeepSets | +1.0 (-0.1 to +2.1) | +1.1 (-1.1 to +3.2) | +0.8 (-1.1 to +2.7) |
| one-sided - DeepSets (not like for like) | +1.3 (+0.2 to +2.4) | +3.8 (+1.8 to +5.7) | +2.6 (+0.8 to +4.4) |
| F4 cut-down kit - full kit | -1.2 (-2.2 to -0.3) | -3.7 (-5.3 to -2.1) | +1.0 (-0.4 to +2.4) |
| cut-down kit - hand-written | -0.7 (-1.8 to +0.4) | -1.8 (-3.6 to -0.1) | +0.4 (-1.0 to +1.9) |
| one-sided - symmetric | +0.3 (-0.4 to +1.2) | +2.7 (+1.1 to +4.2) | +1.8 (+0.6 to +3.0) |
| one-sided - hand-written | +0.9 (-0.1 to +2.0) | +4.6 (+2.8 to +6.3) | +1.2 (-0.3 to +2.8) |
| one-sided - look-ahead scorer | -1.2 (-2.1 to -0.3) | -6.0 (-7.8 to -4.3) | -3.9 (-5.6 to -2.2) |

- **F1: inconclusive by the rule as written.** Two settings pass. In the loop language the interval's
  lower end is exactly -2.0 (18 wins, 23 losses of 900) and the rule required it to lie above -2.0.
  No setting failed, and on 7-step programs the synthesised set is ahead of the hand-written one.
- **F2: pass.** The gap that boosted trees showed on raw numbers is closed by features the system
  built itself.
- **F3:** level with the raw-number network in all three settings (all intervals include zero,
  all point estimates positive).
- **F4:** the size of the supplied kit matters in the list language (up to -3.7 points on 7-step
  programs) and not in the loop language. With one-sided transforms the cut-down kit loses nothing
  on 5-step programs (+0.1, interval -0.8 to +1.0, against the full kit one-sided).
- With 60 features, the same count as the hand-written set, the synthesised set is 0.9 points behind
  it (interval -2.0 to +0.1). It needs roughly twice as many features to match.
- One-sided features recover part of the study-3 look-ahead gain inside the ordinary forward search
  (7 steps: 84.6% hand-written, 89.1% one-sided, 95.1% look-ahead scorer).

## Cost

| mean over seeds | build + select | features | search time per candidate | fit |
|---|---|---|---|---|
| list 5 steps, hand-written | 0 s | 60 | 374 us | 29 s |
| list 5 steps, synthesised | 20 s (523 candidates) | 120 | 509 us | 38 s |
| list 5 steps, synthesised one-sided | 32 s (1,435) | 120 | 589 us | 43 s |
| list 5 steps, 60 synthesised | 19 s | 60 | 360 us | 28 s |
| list 7 steps, hand-written | 0 s | 60 | 360 us | 36 s |
| list 7 steps, synthesised | 22 s | 120 | 602 us | 52 s |
| loop language, hand-written (seed 6 only) | 0 s | 225 | 902 us | 191 s |
| loop language, synthesised | 39 s (4,236) | 120 | 945 us | 94 s |
| loop language, synthesised one-sided | 83 s (12,026) | 120 | 949 us | 101 s |

Search is 1.4-1.7x slower per candidate in the list language and about equal in the loop language;
selection adds 20-80 s once. For reference, the study-3 DeepSets runs took 99 / 136 / 329 s to train
and 10 / 39 / 61 s to search 300 tasks, against 10 / 38 / 57 s of search for the synthesised features
(different runs, so only roughly comparable).

## What the system chose

- The choice is stable: of the 120 features, 84 / 89 / 66 (list 5, list 7, loop) were selected in
  all three seeds.
- It rediscovered most of what I had written by hand, as fixed points and comparisons of its own
  operations: `sort(tgt) == tgt` (my "ascending"), `evens(tgt) == tgt` ("all even"),
  `abs(tgt) == tgt` ("non-negative"), `dedup(tgt) == tgt` ("no duplicates"),
  `len(dedup(tgt)) <=> len(dedup(cur))` ("number of distinct values"),
  `sort(tgt) equal of sort(cur)` ("permutation"), `sum(abs(tgt)) <=> sum(abs(cur))`.
- It also kept features I had not written, e.g. `sq(tgt) subset of sq(cur)` (same values up to
  sign), `sum(cumsum(tgt)) <=> sum(cumsum(cur))`, `max(sq(tgt)) <=> max(sq(cur))`.
- It has no counterpart of my "all multiples of 3" and "all perfect squares" predicates: no
  operation of the language computes them in one step.
- Loop language: 79% of kept features compare a reducer of a short loop body run on the target with
  the same body run on one of the exposed objects (emitted list, a variable trace, the guard-selected
  elements, the input), e.g. `len({if x>0:; emit x}(tgt)) <=> len({if x>0:; emit x}(emitted))`.

Notation: `a <=> b` is the pooled order of a against b; `constant?` asks whether a difference is the
same in every example; `X subset of Y` etc. are the list relations.

## Development-seed observations (seed 100, 300 tasks, not confirmed on fresh seeds)

- Transforms of depth 2 (421 behaviourally distinct compositions, 8,860 candidates) did not help:
  95.3% against 95.0% at depth 1, at twice the cost per candidate.
- Number of features kept, list 5 steps: 30 -> 91.7%, 60 -> 95.3%, 120 -> 95.0-95.7%, 240 -> 95.7%.
- One-sided pool in the loop language: 83.3% against 82.7% symmetric (it was then run on fresh seeds, table above).
- Compiling the loop-body feature programs changed no result (`results/results4_loop_100_dev.json`
  and `results/results4_loop_100_dev2.json` hold identical candidates and features) and halved the
  search time.

## What is still supplied by hand

1. The kit of reducers, relations and templates. It is generic to lists of integers, not to the
   tasks, and F4 measures what cutting it costs.
2. Which objects the interpreter exposes (in the loop language: traces, emitted list, guard-selected
   elements). The raw-number network was given the same objects.
3. Three numbers: 300 candidates after the first filter, 120 features kept, size of the selection
   sample. They were set once on the development seed and not tuned.

The neural route has its own manual supply, the architecture: on the same raw numbers a plain
one-hot MLP reached 80.0% (one seed), a small transformer 86.3% (development), and the hand-designed
shared-encoder network 96.7%.

## Limits

- This works because the tasks are programs in a known language, so features that predict the next
  step can be written in that language. Images or audio come with no such vocabulary, and nothing
  here shows the approach works there.
- Seeds 6-8 had already been used by study 3 for other methods. The method tested here was fixed on
  the development seed before it was run on them.
- Toy scale, as in the earlier studies.

# Study 3

Fresh seeds 6-8, 900 test tasks per setting unless stated, solved within 1,000 candidates
(a candidate = one executed prefix). All tests were stated before the runs.

## A. A language with a loop, two variables and conditionals (`reglang.py`)

`a = 0; b = 0; for x in xs: <body of 1-5 tokens>; return emitted list`, 28 tokens (updates of `a` and
`b`, emits, one-statement guards). Reference bodies are minimal (deleting any token changes the
output). A partial body does not walk towards the target, so the execution-guided protocol compares
the trace of each variable, the emitted list and the guard-selected elements with the target
(4 x 45 grammar features + task features + history). No sound duplicate-state merging exists here.

| | solved <= 100 | solved <= 1,000 | 3 / 4 / 5 tokens | fit (s) |
|---|---|---|---|---|
| blind search | 8.3% | 32.7% | 13 / 8 / 2 | |
| prefix only / boosted trees | 65.3% | 79.0% | 99 / 70 / 26 | 54 |
| prefix only / neural MLP | 62.4% | 78.4% | 99 / 68 / 26 | 43 |
| trace features / naive Bayes | 35.6% | 55.1% | 65 / 31 / 14 | <1 |
| trace features / boosted trees | 72.1% | 86.0% | 99 / 84 / 46 | 255 |
| trace features / neural MLP | 67.7% | 83.9% | 98 / 80 / 41 | 88 |
| raw numbers / DeepSets (neural) | 70.1% | 84.7% | 99 / 79 / 45 | 329 |
| raw numbers / boosted trees (seed 6 only) | | 76.0% | | 159 |
| trace features / look-ahead scorer (boosted trees) | 78.4% | 91.1% | 99 / 93 / 62 | 47 |

- A1 passed: trace-guided beats prefix-only by +7.0 points (95% CI +5.2 to +8.8) for boosted trees,
  +5.4 (CI +3.7 to +7.2) for the MLP.
- A2 passed: boosted trees vs MLP on the same trace features, G = 1.041 (CI 1.013-1.072); the trees
  are ahead by +2.1 points (CI +0.7 to +3.7).

## B. Backward search through invertible steps (`bidir.py`)

Eight of the 24 list primitives have exact inverses. A bidirectional policy (24 forward moves, 8
"strip the last step" moves, trained on every prefix / invertible-suffix split) was compared with the
forward policy on 7-step programs: 82.2% vs 84.6%, a difference of -2.3 points (CI -4.0 to -0.8).
**It hurts.** The larger action space costs more than the easier sub-problems return.

*Note of 28 November 2026 ([review check](docs/review_check.md)).* This holds for this design: one
policy receives the forward move and the backward move as two labels for the same situation, so it
must split its probability between them, and both kinds of move share one queue. It is not a result
about searching from both ends in general.

## C. Look-ahead (`lookahead.py`, `run3_reglook.py`)

Execute every successor, score the resulting state with a boosted-tree scorer shared across
primitives (trained on 8,000 tasks; 6,000 for the loop language).

| setting | forward policy | look-ahead | difference at 1,000 | difference at 100 |
|---|---|---|---|---|
| list language, 5 steps | 97.1% | 99.2% | +2.1 (CI +1.1 to +3.2) | +10.9 |
| list language, 7 steps | 84.6% | 95.1% | +10.6 (CI +8.6 to +12.7) | +19.9 |
| loop language | 86.0% | 91.1% | +5.1 (CI +3.3 to +7.0) | +6.3 |

The gain is per candidate checked. Each expansion executes 24 primitives, so per primitive execution
the forward policy is ahead (7 steps: 84.6% vs 78.2% within 1,000 executions, 92.7% vs 89.9% within
6,000). In wall-clock on the 7-step set the two are level up to 1 s per task (90.0% vs 90.6%) and
look-ahead is ahead at 3 s (95.1% vs 92.7%, same total time of 234 s vs 233 s for a forward policy
given 6,000 candidates). In the loop language look-ahead search took 6x longer (1,200 s vs 206 s).

## D. A neural architecture designed for raw examples (`rawnet.py`)

No features. Learned integer embeddings plus numeric side-channels, one encoder shared across the
five examples, mean and max pooling, small head; 363k parameters (747k for the loop language),
trained with Adam and backprop in JAX.

| solved <= 1,000 | list, 5 steps | list, 7 steps | loop language |
|---|---|---|---|
| blind | 35.2% | 24.3% | 32.7% |
| boosted trees on raw numbers | 86.7% | | 76.0% (one seed) |
| plain one-hot MLP on raw numbers (seed 6 only) | 80.0% | | |
| DeepSets on raw numbers | 96.7% | 85.3% | 84.7% |
| boosted trees on hand + grammar features (forward) | 97.1% | 84.6% | 86.0% |
| boosted trees on features + look-ahead | 99.2% | 95.1% | 91.1% |

- D1 passed: DeepSets beats boosted trees on the same raw numbers by +10.0 points (CI +8.0 to +12.1)
  on the list language and +8.3 (CI +5.0 to +11.7, one seed) on the loop language. The development
  observation that trees beat a *plain* MLP on raw numbers also holds on a fresh seed (86.7% vs 80.0%).
- D2 passed: against the feature-based boosted trees DeepSets has G = 0.993 / 1.013 / 0.975; the
  differences (-0.4, +0.8, -1.3 points) all have intervals that include zero. It ties the feature
  system without being given any features.
- A 2-layer transformer encoder (82k parameters) reached 86.3% in development with 4,000 training
  tasks, against 93.0% for DeepSets, and took 16x longer to train; it was not run on fresh seeds.

## E. Constraint solver (`z3syn.py`)

All 24 primitives encoded as SMT relations over bounded symbolic lists (each relation checked against
the interpreter), Z3 with iterative deepening and counter-example guided refinement, 20 s per task,
first 60 test tasks of the 5-step set.

| | solved | median time when solved | total time |
|---|---|---|---|
| Z3 | 51.7% (by length: 100 / 100 / 88 / 32 / 9%) | 2.3 s | 766 s |
| blind search to completion, duplicate states merged | 100% | 0.04 s | 19 s |
| forward policy (boosted trees, features) | 100% | 0.005 s | 1 s |
| look-ahead | 100% | 0.012 s | 1 s |

**Scale caveat.** Blind search to completion also solves 38 of 40 seven-step tasks within 20 s each
(54 s total, against 4 s for either learned search), because merging duplicate states collapses the
list language's search space. In the loop language, where no sound merging exists, it solves 25 of
30 tasks within 20 s (2 of 7 five-token bodies), against 28 of 30 for look-ahead.

## What study 3 changes

1. Loops, variables and conditionals did not separate neural from non-neural learners. The interface
   (expose variable traces) mattered again: +7 points.
2. The neural network's real advantage showed up where expected: it learns features from raw
   numbers. Boosted trees need the feature grammar; DeepSets does not.
3. The largest gain came from a non-neural idea, look-ahead through the interpreter, and it stacks on
   top of features: it is ahead of raw DeepSets by +2.6, +9.8 and +6.4 points.
4. Not run: look-ahead with a neural scorer on raw states; a tensor train in the loop language
   (`tt.py` is tied to 24 classes and its cost grows with the 228 inputs); automatic search for
   features as the non-neural counterpart of representation learning (the last of these is study 4).

# Study 2

## What changed

1. **Direct access to evidence.** Study 1's chain pushed all features through one 32-dim memory
   vector and had to carry the prefix in that vector too. Study 2's tensor train has one small
   matrix per input value and reads every input at every step:
   `score(x) = A_1[x_1] ... A_N[x_N] W`, `p = softmax(score)`. The score is linear in each core, so
   the loss is convex in each core; training is alternating convex optimisation (L-BFGS on one core
   at a time, right-to-left sweeps, early stopping). No end-to-end backprop. With bond >= 25 the
   train is initialised to reproduce the plain log-linear model exactly, so sweeps only add
   interactions.
2. **Execution-guided protocol.** Instead of (task features + prefix tokens), the proposer sees
   features of (current intermediate lists -> target) + previous token + depth. The interpreter
   carries the state.
3. **Grammar-generated features.** 45 features from four templates (`autofeat.py`) in addition to
   the 15 hand-made ones.
4. **Search.** Same best-first search for everyone, now with duplicate-state pruning.

## Confirmatory results (seeds 3-5, 900 test tasks per regime, solved within 1,000 candidates)

G = (model - blind) / (neural - blind), neural = 2x256 MLP with identical inputs and search.

| protocol / model | idiomatic | G | uniform | G | fit time (s) |
|---|---|---|---|---|---|
| blind search | 41.9% | | 35.7% | | |
| prefix / Born chain (study-1 design, re-run) | 86.2% | 0.828 | 57.1% | 0.461 | 42 / 22 |
| prefix / neural MLP | 95.4% | | 82.2% | | 37 / 22 |
| prefix / boosted trees | 95.9% | 1.008 | 81.3% | 0.981 | 41 / 24 |
| prefix / tensor train | 93.6% | 0.965 | 79.6% | 0.943 | 71 / 131 |
| exec, hand features / naive Bayes | 96.2% | 0.964 | 87.1% | 0.922 | <1 |
| exec, hand / associative memory | 98.0% | 0.996 | 89.0% | 0.956 | 1 / 3 |
| exec, hand / hypervector prototype | 90.9% | 0.870 | 82.3% | 0.837 | <1 |
| exec, hand / log-linear + conjunctions | 98.3% | 1.002 | 92.3% | 1.016 | 42 / 39 |
| exec, hand / boosted trees | 98.4% | 1.004 | 92.2% | 1.014 | 28 / 20 |
| exec, hand / tensor train | 98.0% | 0.996 | 91.7% | 1.004 | 43 / 93 |
| exec, hand / neural MLP | 98.2% | | 91.4% | | 42 / 22 |
| exec, hand + grammar / boosted trees | 99.0% | 1.000 | 96.2% | 1.013 | 40 / 28 |
| exec, hand + grammar / neural MLP | 99.0% | | 95.4% | | 25 / 23 |
| exec, hand / tensor train, Born read-out (seed 3 only) | 96.0% | 0.966 | 90.0% | 0.933 | 60 / 149 |
| exec, hand / tree tensor network (seed 3 only) | 98.0% | 1.000 | 93.3% | 0.994 | 110 / 242 |

Hypotheses fixed before the run, all passed:

- H1 tensor train, prefix protocol, G >= 0.90: 0.965 / 0.943 (it is still 1.9 / 2.7 points below the
  MLP there; intervals exclude zero).
- H2 tensor train, execution-guided, G >= 0.90: 0.996 / 1.004.
- H3 boosted trees and log-linear, execution-guided, G >= 0.90: 1.004 / 1.014 and 1.002 / 1.016.
- H4 grammar features: +4.0 points for boosted trees in the uniform regime (95% CI +2.7 to +5.4);
  boosted trees vs neural on the same features G = 1.000 / 1.013 (difference +0.0 / +0.8 points,
  intervals include zero: a tie, not a win).
- H5 best non-neural system vs prefix-protocol neural: +3.6 points (CI +2.3 to +4.9) idiomatic,
  +14.0 points (CI +11.8 to +16.3) uniform.
- H6 loop: boosted-trees loop keeps 101% / 103% of the neural loop's gain over blind search.

## Self-improvement loop (same pools and budget as study 1; mean solved of 1,000 after 6 rounds)

| | idiomatic | uniform |
|---|---|---|
| blind search, same total budget | 527 | 420 |
| study 1: Born chain loop | 657 | 397 |
| study 1: neural loop (prefix protocol) | 797 | 623 |
| boosted trees loop (exec, hand + grammar) | 953 | 882 |
| neural loop, same inputs | 947 | 868 |
| count-based learner (AODE) updated after every solution | 894 | 775 |
| neural net updated after every solution | 923 | 824 |
| library learning only (macros mined from own solutions, no learned prior) | 414 | 284 |

The online learners solve 800 / 636 (count-based) and 782 / 613 (neural) in the very first pass,
against 371 / 275 for blind search. Gains shrink every round in every loop. Study-1 loops used the
earlier search without duplicate-state pruning (its blind control was 515 / 404).

## Limits from study 1, and what testing them showed

| limit | test | result |
|---|---|---|
| one memory vector | tensor train with direct access (H1, H2) | passes; ties the MLP when execution-guided |
| chain, not tree | tree tensor network, m = 26 | same as the chain (one seed) |
| bond size | bond 26 / 32 / 48 (dev) | 91.3 / 90.7 / 91.0%: no effect |
| interference | Born vs softmax read-out | Born slightly worse (one seed; dev agrees) |
| toy scale: length | programs up to 7 steps (dev, budget 3,000) | boosted trees 76.3 vs MLP 75.3 (hand); 84.3 vs 84.7 (hand + grammar); blind 19.0 |
| toy scale: data | 2,500 / 20,000 / 80,000 training tasks (dev) | boosted trees 87.3 / 92.7 / 93.0, MLP 88.0 / 92.7 / 93.3, naive Bayes 83.0 / 84.7 / 85.3 |
| hand-made features | 45 grammar-generated features (H4) | +4.0 points uniform; half of boosted-tree split gain |
| perception | raw clipped numbers, no features (dev, one run) | boosted trees 85.7 vs one-hot MLP 74.7 |
| hypervector memory | prototype classifier; exact associative memory | G 0.87 / 0.84; 0.996 / 0.956 |
| library learning | macros from own solutions, no prior | below blind search with the same budget |
| checked self-rewriting | rewrite rules, bounded-exhaustive check | 178 of 576 token pairs redundant, 0 of 10,000 programs broken; helps blind search only |

*Note of 28 November 2026 ([review check](docs/review_check.md)).* The steps-to-go heuristic added its
cost to a state and to everything below it. Study 20 measured that form on another language: it loses
almost the whole gain of a state model (36% against 64%; without a model 35%). So the line below is
not evidence against a distance heuristic.

Also tried in development without gain: steps-to-go heuristic, geometric-mean ensembles, a longer
token history, retraining on the system's own shorter solutions (median effort down, solve rate at
1,000 unchanged). The tensor train with 9 grammar features chosen by boosted-tree importance reached
93.7% on dev uniform (hand only: 90.7%); it was not run with all 60 features because its training
cost grows with inputs x bond^2 x classes.

## Not tested in study 2

Bidirectional search, look-ahead, constraint solvers, a language with loops and variables, and a
neural architecture for raw examples were all taken up in study 3. Still untested: stochastic
program search beyond a simple distance-guided baseline (58% on dev uniform), real code, anything
above toy scale.

## Prior work

The full map, with links, is in [docs/prior_work.md](docs/prior_work.md).

Feeding the interpreter's state back to the proposer is execution-guided synthesis (Chen, Liu and
Song, ICLR 2019). A tensor-train model of all feature-interaction orders is the Exponential Machine
(Novikov, Trofimov and Oseledets, 2016); the alternating convex training used here differs from
their Riemannian optimisation. Averaged one-dependence estimators are due to Webb, Boughton and Wang
(2005). Whether boosted trees or neural nets are better on tabular features is debated in the
literature.

The overall loop (search for programs, a learned guide, a library grown from solutions) is the
Exploration-Compression algorithm (Dechter, Malmaud, Adams and Tenenbaum, IJCAI 2013; guide = a
stochastic grammar, no neural network) and DreamCoder (Ellis et al., PLDI 2021; neural guide).
Non-neural learned guides for program search from features of the examples go back to Menon et al.
(ICML 2013; a library of "clues" and a log-linear grammar) and Euphony (Lee, Heo, Alur and Naik,
PLDI 2018; probabilistic higher-order grammar).

Study 4 is closest to property signatures (Odena and Sutton, ICLR 2020): properties are small
programs in the same language as the programs being synthesised, generated at random, pruned, and
fed to a neural network; BUSTLE (Odena et al., ICLR 2021) applies them to intermediate values in
bottom-up search. What differs here: features compare the current state with the target at every
step of a forward search, selection is by mutual information and tree gain, the consumer is boosted
trees, and the result is tested pairwise against hand-written features and a raw-number network.
Generating features from a domain's own vocabulary and selecting a few is also Deep Feature Synthesis
(Kanter and Veeramachaneni, 2015) for relational data and Bonet, Frances and Geffner (AAAI 2019) for
planning. I found no earlier use of a tensor network as the guide in program search; that search was
not exhaustive.

# Study 1

### Setup

- **Task.** Find a list-processing program (1-5 steps from 24 primitives) from 5 input/output
  examples. Two regimes: `idiom` (programs reuse a hidden library of idioms and wrapper pairs)
  and `uniform` (random programs).
- **Inputs.** Every learned proposer gets the same 15 hand-made discrete features of the examples.
- **Search.** Best-first over program prefixes ordered by prefix probability. Cost unit: one
  executed prefix ("candidate"). All methods share one sound pruning rule (no primitive lengthens
  a list) and the same 2% uniform smoothing.
- **Proposers.**
  - `blind`: uniform enumeration, shortest first.
  - `born_tn`: Born-machine MPS in isometric form, bond dimension 32 (a 5-qubit memory register,
    simulated exactly), 136,497 parameters. Trained by local sweeps: one tensor at a time, line
    search for feature tensors, Riemannian steps with polar retraction for the isometries.
    Conditionals are exact; the distribution is exactly normalised for every feature vector.
  - `nonneg_chain`: identical shapes, non-negative entries, linear probabilities (an input-output
    hidden Markov chain). Removes interference. Trained with Adam on log-parameters.
  - `neural_mlp`: 2x256 ReLU MLP, 115,481 parameters, Adam and backprop (scikit-learn), early
    stopped on validation log-loss. Default settings, not tuned.
- **Data.** 20,000 training tasks, 2,000 validation, 300 test tasks x 3 seeds per regime.
- **Primary metric.** Share of test tasks solved within 1,000 candidates, as guidance gain
  G = (born_tn - blind) / (neural_mlp - blind).

### Head-to-head (seeds 0-2, 900 test tasks per regime)

| | Idiomatic | | | Uniform | | |
|---|---|---|---|---|---|---|
| | solved <=1,000 | bits/program | median candidates | solved <=1,000 | bits/program | median candidates |
| blind | 46.6% | 19.87 | 1,693 | 32.4% | 19.82 | >3,000 |
| nonneg_chain | 84.8% | 11.08 | 46 | 48.0% | 16.39 | 1,154 |
| born_tn | 90.0% | 9.78 | 16 | 53.3% | 17.30 | 780 |
| neural_mlp | 97.3% | 6.42 | 4 | 78.6% | 11.53 | 85 |

- G at 1,000 candidates: idiomatic 0.856 (95% bootstrap CI 0.822-0.887; per seed 0.865, 0.853,
  0.848); uniform 0.453 (CI 0.405-0.501; per seed 0.459, 0.396, 0.511).
- Seen vs novel reference programs, solved within 1,000 (born_tn / neural_mlp):
  idiomatic seen 97.7% / 99.6%, novel 63.2% / 89.6%; uniform seen 95.7% / 99.2%, novel
  36.3% / 70.2%.
- Interference ablation (born_tn minus nonneg_chain, solved within 1,000): +5.2 points
  (CI +3.8 to +6.9) idiomatic, +5.3 points (CI +3.4 to +7.3) uniform. The two were trained with
  different optimisers, so this is suggestive rather than clean.
- Cost, single thread: training 51 s / 27 s (born_tn) vs 34 s / 26 s (neural_mlp). Search time per
  candidate 43.5 / 45.2 microseconds vs 56.6 / 70.2 (blind: 37.2 / 31.7).

### Self-improvement loop (1,000 tasks per pool, 3 pools per regime)

No reference programs are shown. Round 0 is blind search with 300 candidates per task; in each of
5 further rounds the proposer is trained only on programs it has found, then spends 300 more
candidates on each unsolved task. Control: blind search with the same total budget (1,800).

Mean solved after each round:

| | Idiomatic | Uniform |
|---|---|---|
| blind, same budget | 371, 438, 467, 482, 495, 515 | 275, 341, 362, 380, 392, 404 |
| born_tn loop | 371, 543, 590, 624, 646, 657 | 275, 331, 361, 378, 390, 397 |
| neural_mlp loop | 371, 620, 720, 765, 783, 797 | 275, 469, 564, 595, 613, 623 |

Final counts per pool: idiomatic born_tn 685, 639, 647 vs blind 530, 507, 508 vs neural 818, 773,
799; uniform born_tn 351, 448, 392 vs blind 378, 426, 409 vs neural 603, 660, 605.

### Development-phase notes (separate seeds 100-102, before the criteria were fixed)

- Bond dimension 64 (504k parameters) lowered training loss to 11.7 bits but left validation at
  16.3 bits in the uniform regime: more memory was spent on memorising.
- Replacing the matrix-product feature encoder with a product-form (CP) encoder changed nothing.
- `fchain.py`, a factored variant (diagonal token gates plus rotations, memory 64, 31k
  parameters), removed the train/validation gap but underfit and trained about ten times slower;
  search results were no better. It was not carried into the confirmatory run.
- An untuned global-gradient (Adam) run of the same tensor network did worse than the sweeps.

### Limits listed after study 1

- Toy scale: 5-step programs, 24 primitives, 20,000 training tasks.
- The features were hand-made, so the experiment says nothing about perception from raw data.
- One tensor-network topology (a chain) was confirmed; trees were not tested.
- The neural baseline is a small default MLP, not a tuned model or a transformer.
- Both implementations are by the same author; three seeds per regime.
- The hypervector memory, library learning and proof-gated self-rewriting parts of the design
  were not tested here.

## Reproduce

Requires Python 3.13, numpy, scipy, scikit-learn, lightgbm; study 3 also needs jax and z3-solver;
studies 4 and 5 need nothing beyond lightgbm. The versions used are in `requirements.txt`. All
commands run from `src/`.

```
cd src
python3 test_chain.py && python3 test_fchain.py && python3 test_lab.py && python3 test_study3.py && python3 z3syn.py   # checks
# study 1
for r in idiom uniform; do for s in 0 1 2; do OMP_NUM_THREADS=1 python3 run_main.py $r $s; done; done
for r in idiom uniform; do for k in born_tn neural_mlp; do for s in 0 1 2; do
  OMP_NUM_THREADS=1 python3 run_boot.py $r $k $s; done; done; done
python3 analyze.py
# study 2
for r in idiom uniform; do for s in 3 4 5; do OMP_NUM_THREADS=1 python3 run2_main.py $r $s
  OMP_NUM_THREADS=1 python3 run2_chain.py $r $s; done; done
for r in idiom uniform; do for s in 0 1 2; do
  OMP_NUM_THREADS=1 python3 run2_boot.py $r $s gbt_both,mlp_both,aode_online,mlp_online,library; done; done
python3 analyze2.py
# study 3 (seeds 6-8)
for s in 6 7 8; do python3 run3_reglang.py $s; python3 run3_reglook.py $s; python3 run3_raw.py reglang $s deepsets
  TN_MAXLEN=7 python3 run3_list.py $s fwd,bidir,fwdlong,look; TN_MAXLEN=5 python3 run3_list.py $s fwd,fwdlong,look
  python3 run3_raw.py list $s deepsets,gbt; TN_MAXLEN=7 python3 run3_raw.py list $s deepsets 20000 _L7
  python3 run3_blind.py $s; TN_MAXLEN=7 python3 run3_blind.py $s; done
python3 run3_raw.py reglang 6 gbt; python3 run3_raw.py list 6 mlp
python3 run3_z3.py 60 20; TN_MAXLEN=7 python3 run3_blindL7.py; python3 run3_blindreg.py
python3 analyze3.py
# study 4 (seeds 6-8; needs the study-3 result files for pairing)
python3 test_featsynth.py
for s in 6 7 8; do
  TN_MAXLEN=5 python3 run4.py list $s hand,sym:full:1,full:full:1,sym:minimal:1,full:minimal:1,sym:full:1:60
  TN_MAXLEN=7 python3 run4.py list $s hand,sym:full:1,full:full:1,sym:minimal:1
  python3 run4.py loop $s sym:full:1,sym:minimal:1,full:full:1; done      # add "hand," for the reproducibility check (seed 6 here)
TN_MAXLEN=5 python3 recheck4.py list; TN_MAXLEN=7 python3 recheck4.py list; python3 recheck4.py loop
python3 analyze4.py
# study 5 (fresh pools 3-7)
for s in 3 4 5 6 7; do
  TN_MAXLEN=7 python3 run5_loop.py idiom $s blind,hand,P160,L+,R+
  TN_MAXLEN=5 python3 run5_loop.py idiom $s blind,hand,P160,L+
  TN_MAXLEN=5 python3 run5_loop.py uniform $s blind,hand,P160,L+; done
TN_MAXLEN=7 python3 recheck5.py idiom; TN_MAXLEN=5 python3 recheck5.py idiom; TN_MAXLEN=5 python3 recheck5.py uniform
python3 analyze5.py
# studies 6-8 (see scripts/queue6_*.sh, queue7_*.sh, queue8.sh for the exact runs)
for s in 3 4 5; do for K in 24 100 200; do python3 run6.py $s $K blind,tt,nn_id,nn_desc,perop,rank; done
  python3 run6.py $s 200 blind,tt,nn_id,nn_desc,perop,rank 20000 "" cold; done
for s in 10 11 12 13 14; do TN_MAXLEN=7 python3 run7_loop.py idiom $s P_tt,L_tt,P_tree,L_tree,L_blind,blind
  TN_MAXLEN=5 python3 run7_loop.py uniform $s P_tt,L_tt,P_tree,L_tree
  TN_MAXLEN=7 python3 run7_loop.py idiom $s L_tree+m0,L_tt+m0,P_tree+m0 _m0; done
for s in 3 4 5; do for K in 24 100 200; do python3 run6.py $s $K blind,match:beta=0.5 2000 _match; done
  python3 run6.py $s 200 blind,match:beta=0.5 2000 _match cold; done
python3 recheck6.py; TN_MAXLEN=7 python3 recheck7.py idiom; TN_MAXLEN=5 python3 recheck7.py uniform; TN_MAXLEN=7 python3 recheck8.py
python3 analyze6.py; python3 analyze7.py; python3 analyze8.py
# studies 9-10 (scripts/queue9_*.sh, queue10.sh)
for s in 3 4 5; do A="tt_drop,prod(tt_drop,match,0.25),nn_drop,prod(nn_drop,match,0.25)"
  python3 run9.py $s 200 "$A"; python3 run9.py $s 200 "$A" 20000 "" cold
  BETA_GEN=0.03 python3 run9.py $s 200 matchgen 1000 _gen cold; done
for s in 10 11 12 13 14; do TN_MAXLEN=7 python3 run10_loop.py idiom $s ALL; TN_MAXLEN=7 python3 run5_loop.py idiom $s L+ _s10; done
python3 analyze9.py; TN_MAXLEN=7 python3 analyze10.py
```

Files, all in `src/`: `dsl.py` (DSL, tasks, hand features), `autofeat.py` (grammar features), `chain.py` /
`fchain.py` (study-1 Born chains), `tt.py` (tensor train and tree tensor network), `lab.py`
(protocols, all other learners, shared search), `rules.py` (rewrite-rule discovery),
`proposers.py` (study-1 baselines and search), `reglang.py` (loop language), `bidir.py`, `lookahead.py`,
`rawnet.py`, `z3syn.py`, `klearn.py` (study 3), `featsynth.py` (study 4: feature synthesis), `run4.py`,
`recheck4.py`, `test_featsynth.py`, `fs_dev.py` / `fs_dev2.py` (study-4 development runs; logs in
`logs/fsdev*.log`, `logs/run4_*_dev.log`), `run5_loop.py`, `recheck5.py` (study 5; development runs in
`logs/run5_*_100_dev*.log` and `results/results5_loop_*_100_dev.json`), `manyops.py` (the 223-operation language and operation
descriptions), `manylearn.py` (per-operation trees, ranking trees, tensor train and neural two-tower
guides, training-free matching), `run6.py`, `run7_loop.py` (studies 6-8), `run9.py`, `run10_loop.py` (studies 9-10), `run*.py`, `analyze*.py`,
`lab_dev*.py` (development runs; records in `results/lab_dev*.jsonl`, `logs/labdev*.log`,
`logs/scale_*.log`), `paths.py` (sends every script's result files to `results/`).

Study 19: `run19.py` (`check`, `sweep`, `compress`, `decompress`, `lm`, `dry`; run with `python3 -I`, the file is passed as an
argument), `test_codec.py`, `analyze_study19.py`. enwik8 is not in the repository.

Study 18: `diag18.py` (the diagnosis), `ctxmix.c` / `ctxmix.py` (context mixer), `tokctx.py` (side contexts for token
streams), `ngram_np.py` (Kneser-Ney baseline), `gru_char.py` (recurrent-net reference), `run18.py` (`prep`, `kn A|B`,
`dev A|B <stage>`, `gru A|B`, `test A|B`, `fraud`), `run17.py hybrid-18 <cm|cm_plus>`, `explore18_decomp.py`,
`explore18_node_A.py`, `analyze_study18.py`; integrated as `nnps/sequence.py`. Stream B needs the BankSim file (see study 17).

In `results/`: `results*.json` (raw per-task results including every program found), `summary*.json`,
`analysis*_output.txt`.


## Quantum error-correction discovery (QEC-X)

QEC-X is a separate quantum error-correction adapter. It proposes bounded Steane and hypergraph-product CSS families plus a non-CSS five-qubit stabilizer reference; independently checks CSS or phase-aware general symplectic commutation, logical dimension and exact small-code distance under explicit budgets; and includes exact maximum-likelihood decoding for idealized iid data-error models with perfect syndrome measurements. It is exposed through nnps.QECXScientificAdapter and the shared System.scientific_search lifecycle.

The advanced extension adds a bounded Bacon–Shor subsystem family and exact small-instance bare/dressed-distance referee, a sampled Clifford Pauli-frame circuit-noise model, CSS BP+OSD and graphlike MWPM baselines, finite-size Monte Carlo tools, and abstract hardware estimates. The temporal extension compiles repeated CSS subsystem-centre extraction rounds in separate X and Z blocks, verifies that each circuit measures its checks, derives a circuit-specific space-time detector model with logical observables by fault injection, decodes with BP+OSD or an exact table, scores failures after an ideal final readout, and supports digest-frozen same-n,k simulated comparisons. Its first version did not measure its checks and was replaced on 7 December 2026 ([docs/check_6bbdc0d.md](docs/check_6bbdc0d.md)). Leakage is explicitly unresolved in that temporal decoder, and categorical depolarizing alternatives are approximated as marginal independent DEM variables. Broad qLDPC discovery, mixed-Pauli extraction, independent simulator/decoder validation, calibrated device noise, independent replication and novelty review remain outstanding. See [docs/qec-x.md](docs/qec-x.md), [docs/qec-x-advanced.md](docs/qec-x-advanced.md), and [docs/qec-x-temporal.md](docs/qec-x-temporal.md).

## Experimental reversible quantum gate search

See [docs/qphase.md](docs/qphase.md) for a fixed three-qubit CNOT-dihedral prototype (X/CX/T/T-dagger), a matching C/Python/Z3 vocabulary and a counterexample-guided superoptimizer. Only candidates with a full 64-bit Z3-UNSAT proof are labelled `proved`; this is an experimental proposal engine, not a complete quantum compiler or optimality certificate.
