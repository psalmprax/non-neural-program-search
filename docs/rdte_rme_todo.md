# RDTE V / RME — ordered TODO and acceptance gates

Companion to [progress register](rdte_rme_progress.md),
[RME roadmap](rme_roadmap.md) and [consolidated project status](project_status_and_remaining_work.md). Snapshot 14 December 2026.
Use IDs in commits and update the progress register after every increment.
Checked boxes mean the stated bounded subtask is supported by evidence, not
that the parent research gate has passed. Unchecked implemented candidates
need validation. This is a research work queue, not a promise of novel results.

## P0 — repository integrity before further promotion

- [x] INT-01 Consolidate PR #40 into #41 and retain both histories.
- [x] INT-02 Inspect current PR, saved representation candidate and upstream
  stage delta; five new upstream commits, eleven changed files.
- [x] INT-03 Prepare ancestry-preserving reconciliation of stage and candidate;
  retain both workflow and implementation-status changes.
- [x] INT-04 Verify exact new candidate/PR head against stage and run all
  applicable workflows (including AXIOM-X if triggered); inspect failures,
  skips and test coverage; fix before claiming completion. PR #41 exact head a0a224e passed all seven; nine Core and one Discovery skips remain documented. This bounded gate must repeat on future heads.
- [x] INT-05 Independent review / explicit owner-approved promotion as
  applicable; merge only when authorized. Preserve failed experiments. Owner-authorized software merge #41 created 3f165506; no independent human/scientific acceptance claimed.
- [ ] INT-06 Keep this TODO list and progress log current after every increment.
  Maintain [stage integration and branch preservation register](stage_branch_integration.md). #41 merged, restored tests validated; historical retirement deferred. One active feature branch/PR only; preserve legacy refs and negative evidence.

## P0/P1 — implementation quality and maintainability

See [maintainability remediation](codebase_maintainability.md) for the
stage-pinned review, verified counts and acceptance criteria. These tasks
are engineering controls, not a substitute for the RDTE/RME science gates.

- [ ] ENG-01 Reproducible architecture, complexity, typing and dependency inventory.
  Full baseline report collected (736 parsed files, 6260 functions); static cycles and missing package imports analyzed. API classification, reachability and native review pending. Actual wheel source membership/import-cycle gate passed PR #43 CI at fe026377 (249 packaged Python files, zero unreviewed omissions, four static cycles). Shared rational-kernel extraction validated in engineering and discovery CI; static cycles reduced from four to three, no missing dependencies. Continuation/retention extraction passed all five applicable workflows at 64b2a8a0; actual package audit confirms two remaining cycles, 254 packaged sources and no omissions. API/RDTE solver/facade separation passed all five applicable workflows at 0e1ae8b2; 255 packaged sources, one static cycle. Final UMSD shared constraint extraction now has passing exact PR-head engineering CI. [PR #44 engineering evidence](https://github.com/psalmprax/non-neural-program-search/actions/runs/49607633227/job/152767870135) for head `4e624ef` reported 274 packaged Python sources, no static source or packaged cycles, and no unreviewed omitted imports at checked merge revision `13ad891`. Dynamic reachability and public/native API review remain open.
- [ ] ENG-02 Characterize clean wheel/sdist build and installed-package behavior.
  Actual installed xe/sx/cmx and voc_dc repairs verified; all eight required smokes passed at 6d0fa3ba. Ten-helper packaging integrated at c2b96130; engineering #4 passed all eleven installed smokes. Remaining full-head CI, broader adapter and actual NNPS sdist-install validation pending. Actual direct and independent sdist-derived installations each passed 15/15 smoke checks on a0a224e. Actual package boundary checks passed in the same PR #44 job: checkout wheel and sdist-derived wheel each installed and passed 15/15 bounded smokes, including NNPS. This is not exhaustive runtime or cross-platform coverage. Dependent native-cache candidate migrates ctxmix/distsearch/genrel, packages their helpers and adds three more installed checks (14 total); five real GCC tests and fixture packaging passed locally. See [native cache evidence](engineering_native_cache.md). See [helper closure evidence](engineering_helper_dependencies.md).
- [ ] ENG-03 Separate study scripts and preserve reproduction/entry points.
  First bounded extraction: installed voc_dc no longer depends on run24 (actual native smoke passed); historical parity checks and further dependency separation remain under review. Archive preflight and explicit installed-wheel refusal integrated and CI validated; full historical replay still pending.
- [ ] ENG-04 Characterize and refactor high-risk functions, starting with persistent_fused.advance.
  First narrow snapshot I/O extraction and checkpoint identity repair integrated; geometric and discovery regression CI passed. Broader characterization and exact parity across the full phase machine remain open. See [snapshot evidence](engineering_fused_snapshot.md). Remaining phase-machine decomposition and other high-risk functions open.
- [ ] ENG-05 Add precise types to selected public package APIs and check them.
- [ ] ENG-06 Decompose xe.c and make state ownership explicit; preserve exact behavior and limits.
- [ ] ENG-07 Complete reliable non-editable packaging, clean-install CI and license decision.
- [ ] ENG-08 Add import boundaries, skip reporting, incremental lint/type/build gates and regression controls.
- [ ] ENG-09 Repeat comparable quality audit and review; no promised score.

Priority after the existing DAG integration: ENG-01/02; then incremental
refactoring with mathematical regression tests. Keep RME1-06 open and all
later research gates intact.

## P1 — RDTE V.1 scientific and optimization limitations

- [x] RD-01 Exact sparse obstruction, moment/contrast and bounded annihilator
  certificates exist; statistical noise and covariance variants implemented.
- [x] RD-02 Point and batch split-conformal commitments and explicit sampling
  ID separation; prior repository CI passed.
- [ ] RD-03 Calibrate covariance, dependence, likelihood uncertainty, contamination
  and distribution-shift bounds using independent data. Report simultaneous
  coverage and uncertainty, negative controls and assumption violations.
  Do not claim arbitrary conditional coverage or independence from IDs.
- [ ] RD-04 Validate noisy continuous inference, censoring, model misspecification
  and nonlinear/out-of-class nuisance; preregister acceptance and abstention.
- [ ] RD-05 Complete resource-aware Pareto frontier or certified bounded gaps;
  evaluate strong mixed measurement/decoder baselines; preserve trade-offs.
- [ ] RD-06 Extend GICO-X beyond finite bounded grammar only with independent
  mathematical certificates; no general tensor-spectrum claim without proof.
- [ ] RD-07 Independent APEDP integration with frozen version and governance;
  existing pinned bridge is a bounded integration check, not full validation.
- [ ] RD-08 Preregister independent frozen families and measured evidence,
  compare strong symbolic/tool-augmented and simple lookup/interpolation
  baselines under matched resources; report failures and uncertainty.
- [ ] RD-09 Independent mathematical verification of relevant certificates
  (Lean or independently implemented checker); document trust assumptions.
- [ ] RD-10 Close RDTE V.1 review gate before RDTE V.2 scientific acceptance/promotion. Development-only V.2 candidates may proceed in parallel under the owner instruction below.

## P1 — evidence governance (external deployment track)

- [x] GOV-01 Canonical model/calibration/query commitments; declared separation.
- [x] GOV-02 Signed ledger and incremental verification in static-key journal;
  bounded local benchmark; actual predictor broker passed CI.
- [x] GOV-03 Versioned policy, rotation, quarantine and witnessed chain audit.
- [x] GOV-04 Governed transactional journal and post-commit witness checks.
- [x] GOV-05 Shared authoritative release reservation, process-crash and
  cross-process controls; V6 CI passed. Single trusted coordination domain.
- [ ] GOV-06 Deploy independently controlled trust roots, current policy source,
  timestamp/witness service, protected-label ACL and authenticated remote
  execution. Demonstrate freshness, independent hosting and no direct bypass.
- [ ] GOV-07 Protect against entire database rollback, witness equivocation and
  root/witness compromise. Define key recovery, legacy migration and continuity;
  preserve consumed IDs across recovery.
- [ ] GOV-08 If distributed operation is required, define fault model and
  consensus/linearizability protocol, test partition, restart, duplicate and
  ambiguous commits. Do not claim it from SQLite locking.
- [ ] GOV-09 Bound CPU, memory, wall time, file output, subprocesses and callbacks
  at OS level; verify no protected data access. Reuse existing resource-limited
  worker infrastructure where compatible; new PCRG path is not yet isolated.
  Native-task guard exposed 21 Discovery failures and 3 fixture errors at
  d03b5499. A data-only fresh-process repair candidate preserves the guard
  and adds a fixed JSON protocol for built-in proposal/verification. Eight
  local transport fixture controls passed with exact entry/transport blobs;
  At 8ad1cc3f all 657 discovery/legacy tests passed (one external skip),
  no fork warnings reported; sparse/paired validation passed. Workflow still
  failed after those tests: the scorecard was not supplied the separate
  resource JUnit report. Repair combines reports without dropping any gate;
  full workflow, caller migration, matched overhead, checkpoint and OS-level
  external containment remain open. Historical 656 matched JUnit records
  identify 88% of added time in three recurrent suites; matched development
  worker benchmark passed at 756632e6 (40/40 receipt-equivalent requests).
  Fresh median overhead 142.61–154.814 ms; targeted deferred numerical
  imports prepared as a dependent candidate. Optimized fresh exact-worker median time reduced 31.27% (proposal) and 27.64% (verification) at 46627d56; numerical requests essentially flat; both profiles had 40/40 successful identical receipts. Further overhead and containment work open. No legacy race-free claim.
- [ ] GOV-10 Measure integrated overhead, harden malformed-input handling,
  optimize governed full policy replay and audit recovery; verify equivalence
  against full replay, not just speed. External gates remain open even if
  mathematical development proceeds on development-only data.

## P1 — RME I: proof-carrying reasoning and structure discovery

- [x] RME1-01 Content-addressed typed graph, topological replay, exact rational
  identities, counterexamples, transitivity and RDTE moment checking; CI passed.
- [x] RME1-02 Exact residual diagnosis, bounded constructive witness and
  replayable algebraic repair; local tests and obstruction discovery CI passed.
- [x] RME1-03 Signed calibration binding, quarantine and scope separation;
  code and discovery CI passed at obstruction head; no empirical-to-proof rule.
- [x] RME1-04 Integrated adaptive Horner candidate; compare expanded,
  every fixed order and original with exact replay; 7 local tests and 60 cases
  recorded; six reconciled-head workflows passed (1557b253).
- [x] RME1-05 (bounded implementation CI validated at 0063410f): represent executable arithmetic as a canonical
  topologically ordered DAG/straight-line program; share identical operations,
  validate arity/types/dependencies, reject cycles, tampering and unused nodes
  as appropriate, bound nodes/bit growth/work. Verify exact polynomial semantics
  without trusting a claimed cost. Test zero, constants, powers, cancellations,
  duplicate subexpressions, negative cases and budget abstention.
- [ ] RME1-06 NEXT MATH TASK: optimize the DAG cost directly and compare ordinary hash-consing/CSE, conventional factorization,
  fixed-order Horner+CSE and adaptive+CSE under the SAME cost model and inputs.
  Add competitive equality-saturation or equivalent rewrite-search baseline.
  Include acquisition, verification, storage, repeated evaluation, peak memory
  and CPU/wall time; calculate break-even only in commensurate units.
  First direct whole-DAG-cost rewrite search implemented with fixed/expanded
  baselines, shared budget and exact replay; main discovery regression passed.
  Added exact separable rank-one factor baseline, isolated rational and negative
  controls passed; five-arm whole-cost development benchmark implemented,
  five-arm execution passed all 68 cases; direct 981 vs separable 1007
  operations but acquisition 3.945s vs 1.020s. Added explicit zero/limited
  rewrite modes and proof reuse; seven-arm CI completed 68/68 per arm: limited search tied separable
  on every case while costing more; extended retains 26-operation gain
  at higher acquisition cost. Keep negative result; no default promotion.
- [ ] RME1-07 Learn reusable factorizations/operators beyond structural CSE:
  typed parameterized patterns, substitution checks, domain constraints,
  generalization and exact proof obligations. Compare equal-library and
  equal-budget hand-designed baselines. If improvement vanishes, report it.
  First verified polynomial-template admission and explicit substitution pilot
  implemented; five isolated tests passed. 50 constructed applications tied
  an equal hand-designed template. Automatic learning/retrieval, strong
  comparators, whole costs, independent review and full CI remain open.
  Finite automatic argument-pool binding and verified catalog search added;
  nine local tests pass. Nine-case shift grid reduces arithmetic cost vs
  explicit binding but increases acquisition time ~5x. General unification,
  autonomous discovery, equal-search comparators and full CI remain open.
  Current finite binding audit: exact-cap status and per-binding refusal
  repaired, sound modular mismatch screen added; 13 local tests passed.
  Matched local screen experiment retains all 44 matches and program pins;
  integrated CI, broader workloads and whole-cost accounting remain open.
  Screened retrieval CI passed; added exact affine square complement join
  and tiny-search bypass, 16 local tests passed. Broader inference,
  screening policy, complete cost accounting and integrated CI remain open.
- [ ] RME1-08 Broaden non-polynomial rules only with explicitly checked
  domains (division by zero, branch cuts, partiality), counterexamples and
  independent proof kernel. Avoid unsound general equivalence claims.
- [ ] RME1-09 Integrate checked UMSD/Lean certificates and RDTE statistical
  certificates with distinct evidence types; graph-bound revocation and
  authenticated snapshots. Do not upgrade annotations to proofs.
- [ ] RME1-10 Freeze new families and matched budgets independently of
  development, include known negative controls, record failure rates and
  uncertainty. Require independent replay/review before closing RME I.

## P1/P2 — tensor-geometric reasoning (GICO-X integration)

See [tensor-geometric reasoning integration](tensor_geometry_integration.md)
for the current source inventory, mathematical boundaries and acceptance
criteria. Existing bounded tensor geometry is implemented on PR #41;
the unified RME integration and general asymptotic theory are not.

- [ ] TG-01 Inventory tensor interfaces, field/axis contracts, resource model and dependencies (with ENG-01/02).
- [ ] TG-02 Bind exact finite tensor and geometric certificates to PCRG; preserve obstruction vs feasibility distinction (RME1-09).
- [ ] TG-03 Strengthen higher-dimensional width and price bounds with independently checked normalization (RD-06).
- [ ] TG-04 Implement typed tensor-aware DAG/contraction plans and matched cost comparisons (RME1-06).
- [ ] TG-05 Obstruction-guided representation proposals with equal-budget cold controls (RME1-07).
- [ ] TG-06 Extend certified spectral/asymptotic bounds for declared families; no general exact oracle (RD-06/RME1-09).
- [ ] TG-07 Research degeneration and border rank/subrank with explicit field/limit semantics and proof obligations.
- [ ] TG-08 Persistent verified tensor knowledge and reusable operators (gated by RME II–V).
- [ ] TG-09 Preregister independent frozen tensor benchmarks and matched physical/resource comparisons.
- [ ] TG-10 Research new geometric invariants and representations; independent novelty and net-benefit evidence (gated by RME VI–VIII).

## P1/P2 — geometric sparse mathematical attention (GSMA-X)

See [GSMA-X design and acceptance criteria](geometric_sparse_mathematical_attention.md).
This is a non-neural, budgeted selection layer over existing mathematical
representations, not a new independent reasoning engine or transformer
requirement. All ten tasks are open research/engineering acceptance gates.

- [ ] GSMA-01 Audit existing NNPS search, SCIENTIA-X information gain, geometric
  pruning, retrieval and DAG selection; inventory shared contracts and avoid
  duplicate implementations (ENG-01/02, UNI-01, TG-01).
- [ ] GSMA-02 Define a typed mathematical attention graph: canonical node/edge
  identities, domains, shape/field, dependencies, evidence scope, provenance,
  deterministic ordering, resource bounds and mandatory dependency closure.
  First bounded declared-signature/tag snapshot pilot implemented; actual
  typed mathematical identity, provenance, ACL and integration remain open.
- [ ] GSMA-03 Implement deterministic structural candidate retrieval/ranking
  using indexes and dependency traversal; compare against ordinary heuristic
  and exhaustive selection. Count index construction, updates and scoring.
  Structural pilot matches exhaustive overlap scores in 100 seeded fixtures;
  dense workloads, full costs and actual mathematical retrieval remain open.
- [ ] GSMA-04 Implement geometric/tensor-aware selection for compatible
  transformations, cuts and contractions; preserve exact semantics and
  compare full costs against ordinary contraction planners (TG-03/04).
  First exact bounded coefficient-flattening rank certificate pilot implemented;
  four isolated tests passed including 100 rational known-rank cases.
  Candidate ordering and rank-informed sum-of-products DAG pilot implemented;
  seven isolated tests passed. 68 matched development cases: 1201 operations
  vs separable 1007; retain negative result and no default promotion.
  Eight-arm integrated comparison, general tensor methods and independent
  evaluation remain open.
- [ ] GSMA-05 Prioritize obstructions, counterexamples and failed hypotheses;
  distinguish scoped certified impossibility from heuristic irrelevance
  (RME1-02/07, TG-05). Do not generalize failure beyond its proven domain.
- [ ] GSMA-06 Implement bounded resource/evidence-aware scheduling using
  information gain, cost uncertainty, exploration and deterministic tie
  breaks. Charge retrieval, verification and acquisition costs (RD-05, UNI-03).
- [ ] GSMA-07 Require independent certificates for permanent pruning; retain
  mandatory dependencies, expand deferred candidates, test adversarial missed
  dependencies and use finite exhaustive fallback or explicit UNRESOLVED on
  budget exhaustion. No completeness claim from top-k selection alone.
  Pilot mandatory closure and budget refusal tested; actual proof-scoped
  exclusions, expansion and PCRG integration remain open.
- [ ] GSMA-08 Integrate a bounded vertical slice with the computational DAG
  and PCRG; verify unchanged exact semantics, dependency closure and proof
  replay, reject tampering; independently check any exclusion certificates
  (RME1-06/09, TG-02/04).
  First verified DAG scheduling adapter with deterministic receipt replay and
  separate budgets: four isolated integration tests passed; actual execution,
  exclusion certificates and independent checking remain open.
  Bounded selected-root execution and failed-index accounting implemented;
  13 isolated regression tests and all five applicable workflows passed.
  Added bounded batch execution with one replay per call, cumulative instruction
  and result-byte limits; 17 isolated tests passed, full CI/profile pending.
  Whole-output execution retains all prerequisites.
- [ ] GSMA-09 Persistent recurrent attention and verified memory: versioned
  indexes, revocation/invalidation, deterministic replay, cycle detection,
  bounded expansion and rollback. Gated by RME II–V; no protected evaluation
  feedback or automatic weakening of verification.
- [ ] GSMA-10 Preregister frozen independent families and matched-budget
  comparisons with ordinary heuristic search, constraint propagation,
  indexed retrieval, exact exhaustive controls and relevant sparse-attention
  baselines; ablate each selection signal, report recall, abstention, failure,
  correctness, CPU/wall time, memory, acquisition and verification overhead.
  Do not claim novelty or superiority without evidence (CMP-01–04, UNI-07).

## P1/P2 — tensor geometry versus neural architectures and quantum-inspired computing

See [tensor geometry versus transformers](tensor_geometry_vs_transformers.md)
and [TGSC quantum-inspired computing](tgsc_quantum_inspired.md). These are
research hypotheses and scoped acceptance gates, not new implementation
claims or authorization to begin deferred semantic work.

- [ ] CMP-01 Define task-specific hypotheses, success/abstention criteria and resource models.
- [ ] CMP-02 Establish strong symbolic, tensor-network and tool-augmented neural/transformer comparators with matched information/resources.
- [ ] CMP-03 Ablate geometry, obstruction pruning, verification, recurrence and memory; charge total costs and report losses.
- [ ] CMP-04 Independently preregister/freeze comparative tasks and verify scoped gains with uncertainty.
- [ ] TGSC-01 Audit QPhase/GICO-X/PCRG interfaces and semantics with ENG-01/02 and TG-01.
- [ ] TGSC-02 Design typed tensor/circuit IR; distinguish general algebraic restrictions from quantum realizability.
- [ ] TGSC-03 Exact bounded complex/algebraic amplitude semantics and independent quantum-circuit reference checks.
- [ ] TGSC-04 Verified tensor-network lowering and contraction planning with measured resource costs (TG-04/RME1-06).
- [ ] TGSC-05 Evaluate MPS/TTN and later MERA where justified; bound exactness, bond growth and approximation.
- [ ] TGSC-06 Geometry-guided circuit synthesis against equal-resource standard optimizers (TG-05/RME1-07).
- [ ] TGSC-07 Test interference-inspired symbolic proposals against ordinary exact search; no assumed quantum advantage.
- [ ] TGSC-08 Verified reusable tensor/circuit operator memory (gated by RME II–V).
- [ ] TGSC-09 Independent tensor/circuit simulator and synthesis benchmarks; separate classical simulation from physical quantum advantage.
- [ ] TGSC-10 Research novel geometric invariants/representations (gated by RME VI–VIII).

## P1/P2 — arithmetic tensor geometry and number theory (ATG)

See [matrix multiplication, Schanuel and RH](tensor_geometry_number_theory.md)
and [ATG acceptance gates](arithmetic_tensor_geometry_roadmap.md). The external
research releases are motivation; no universal proof or theorem from them
has been reproduced by this repository. Preserve prior TG/CMP/TGSC tasks.

- [ ] ATG-01 Audit pinned source/theorem dependencies and reproduce selected small arithmetic tensor geometry lemmas; include exact finite matrix multiplication controls (ENG-01/02, TG-01).
- [ ] ATG-02 Exact rational/algebraic number fields and checked field embeddings, with independent arithmetic controls.
- [ ] ATG-03 Exact prime valuations, finite-precision p-adic arithmetic and valuation-aware tensors.
- [ ] ATG-04 Certified arithmetic height and product-formula calculations with explicit place normalization.
- [ ] ATG-05 Scoped adelic tensor comparison with verified local/global hypotheses and witnesses.
- [ ] ATG-06 Algebraic differentials and transcendence-degree certificate research; audit period/monodromy dependencies, not numerical independence claims.
- [ ] ATG-07 Arithmetic obstruction discovery with sound inequalities, constructive controls and matched conventional search.
- [ ] ATG-08 Integrate typed arithmetic certificates with GICO-X, UMSD and PCRG, dependency pins, quarantine and bounded replay.
- [ ] ATG-09 Research automatic discovery of arithmetic invariants and reusable operators (gated by RME IV–VIII).
- [ ] ATG-10 Independent formal proof and frozen comparative benchmarks, including resource/negative controls and reviewed theorem statements.

## P1/P2 — unified non-neural mathematical intelligence (cross-track integration)

See [unified architecture and evaluation](unified_mathematical_intelligence.md).
UNI IDs are shared integration acceptance gates, not duplicate implementations.
Existing ENG, RD, GOV, RME, TG, CMP, TGSC, ATG, GSMA and OMLE criteria remain intact.

- [ ] UNI-01 Shared architecture/dependency inventory, typed interfaces and trust/cost boundaries (ENG-01/02, TG-01, TGSC-01, ATG-01).
- [ ] UNI-02 Independently verified cross-representation translation with domain/shape/field and tamper controls (TG-02/04, TGSC-02, ATG-08, RME1-09).
- [ ] UNI-03 Resource-aware representation selection and sound obstruction pruning; strong matched baselines and full acquisition/verification cost (RME1-06, TG-05, CMP-01/03).
- [ ] UNI-04 Verified reusable operator and representation synthesis, explicit starting grammar, equal-library/equal-budget comparisons and independent transfer (RME1-07 and relevant later gates).
- [ ] UNI-05 Persistent verified knowledge and bounded recurrent learning, replay, revocation and rollback (gated by RME II–V).
- [ ] UNI-06 Whole-system resource/evidence accounting and independent validation, including failures and abstentions (RD-03–09, GOV-09/10, CMP-01–03).
- [ ] UNI-07 Preregister matched symbolic, tensor/circuit and tool-augmented neural STEM benchmarks; measure coverage, correctness and net resource benefit (CMP-02/04, TG-09, TGSC-09, ATG-10, RME1-10).
- [ ] UNI-08 Governed discovery-strategy evolution and multigeneration net-benefit evaluation (gated by RME VI–VIII).

## P2 — subsequent RME gates (not started as completed milestones)

| ID | Stage | Required acceptance evidence |
|---|---|---|
| RME2 | Persistent recurrent mathematical state | Immutable versioned snapshots, deterministic transitions, authenticated dependency pins, atomic crash recovery/rollback, bounded memory and equivalence to replay |
| RME3 | Obstruction-driven reasoning recurrence | Typed failures, bounded termination, no repeat-state loops or final-holdout tuning; matched nonrecurrent ablation |
| RME4 | Knowledge consolidation | Canonical equivalent representations, deduplicated reusable certificates, revocation propagation, cumulative acquisition and frozen-family transfer |
| RME5 | Meta-operator synthesis | Typed operators with domains, preconditions, invariants, costs and independent proofs; matched fixed grammar/library comparison |
| RME6 | Strategy synthesis | Learn strategy from development evidence alone; matched resources and information, recurrence/memory/failure-learning ablations |
| RME7 | Governed architecture evolution | Isolated proposals, immutable external verifier, signed artifacts, explicit promotion authority, resource caps, rollback |
| RME8 | Independent multigeneration RSI evaluation | Preregistered fresh tasks, negative controls, cumulative costs, cold/warm starts, repeatable net benefit with uncertainty and saturation reported |

All RME2–RME8 remain gated for scientific acceptance and promotion. RME II development-only candidates may now proceed in parallel. Explicit algorithmic derivation traces and
recurrent state transitions are intended, not neural recurrence or hidden
natural-language reasoning. No automatic self-modification of evaluation
standards or evidence access.

## P2 — AXIOM-X² Experiment 015 / 015B and research stage sequence

- [ ] OMLE-01 Reconcile Experiment 014/015 code and documented baselines with
  current consolidated implementation; local 015 was not promoted.
- [ ] OMLE-02 Resolve four-variable nonlinear optimization with certified
  bounds or explicit unresolved outcome; verify correlated fault domains
  and nonuniform physical/complexity costs against strong baselines.
- [ ] OMLE-03 Implement demand-driven operator and separating-constraint
  generation (015B), rather than enumerating every operator first. Compare
  full MILP, constraint-only and joint search at matched resources; prove
  any lower bound and replay all fault cases in the declared finite model.
- [ ] OMLE-04 Demonstrate representations not efficiently constructed by
  competing methods, rather than only cheaper acquisition of the same
  library; independent frozen-family transfer and cumulative cost accounting.
- [ ] GATE-01 RDTE V.2, Experiment 015B, RME II and owner's stages 3–7 require
  prerequisite closure and review before scientific acceptance or promotion.
  Owner instruction (2026-12-14): build development-only candidates in
  parallel with current limitation repairs, without accessing protected
  holdouts or weakening existing acceptance gates. SEMANTIA-X remains deferred
  until the owner explicitly releases its sequencing gate.
  See [parallel research development](parallel_research_development.md).

## Work ordering and reporting

Resolve regressions, upstream drift and current-head CI first. Carry out
ENG-01/02 before larger architectural expansion; apply the engineering
acceptance criteria in bounded increments. Develop
RME1-05/06 on bounded development-only inputs, with GSMA-01–08 scoped to
existing contracts and bounded selection experiments, while separately tracking
external deployment requirements; do not promote RME II or other gated stages.
After every increment update [progress](rdte_rme_progress.md) with evidence,
limitations, negative results, exact commit, CI state and next TODO IDs.
No arbitrary percentage-complete score: the tasks have unequal uncertainty.

### Owner-authorized parallel development (2026-12-14)

GATE-01 is a promotion gate, not a blanket development freeze. Continue
GOV-09/10, ENG and RD-03–10 repairs together with RDTE V.2 residual algebra,
RME II persistent state, OMLE-03/015B and owner stages 3–7 on bounded
development-only data. The initial local candidates and negative results
are recorded in [parallel research development](parallel_research_development.md).
No unchecked parent gate is closed by this scheduling change.

### Parallel increment 02 — scoped development progress

GOV-09: controlled resource setup errors and early deadline refusal tested locally; hard isolation and protected data remain open. RDTE V.2: compiled DAG receipts are replayed and charged, wider grammar and stronger baselines remain. RME II: externally pinned ancestry recovery candidate, independent authenticated head/rollback and crash tests remain. OMLE-03/015B: four-bit finite feasibility at the seven-call packing bound by distinct restricted parity; joint batching feasible at 12 calls but more work than eager search. Full MILP, weighted correlated faults, total resource costs and independent transfer remain. See [increment 02](parallel_research_increment_02.md). No parent checkbox closed.

### Parallel increment 03 — scoped development progress

GOV-09: validate parent output allocation and worker limits before setup; OS containment and hard aggregate memory remain. RDTE V.2: bounded grouped factoring, broader grammar and matched baselines open. RME II: streaming pinned recovery, authenticated head and complete crash tests open. OMLE-03/015B: exact weighted distinct parity subset comparison with correlated domain replay; nonlinear/MILP comparator, physical costs and independent transfer open. See [increment 03](parallel_research_increment_03.md). No parent checkbox closed.

### GOV09 result packet repair candidate

The worker-side result cap now rejects oversized stable JSON before allocating a full large scalar encoding. Local wire parity and actual transport controls passed; valid small results incur extra traversal. Original dispatcher result memory and complete OS containment remain outside the scope. Full exact-head CI and matched representative overhead validation are required. No parent checkbox closed.

### RME II snapshot read hardening candidate

Local regular-file/no-follow/nonblocking/size and descriptor-identity checks repair symlink acceptance and FIFO blocking at the final path component. Local regression controls passed. Trusted directory, independent authenticated head, crash recovery, hard aggregate memory and complete OS isolation remain open; no parent checkbox closed.

### RME II snapshot envelope and persistence exception repair

Structural load/persist validation now rejects self-hashed malformed graph envelopes and impossible work counters. Explicit temporary descriptor ownership closes on stream setup failure; file/directory fsync exception injection checks cleanup and idempotent retry. These are local bounded checks, not authenticated head history or full power-loss recovery. Additional validation overhead and full CI remain unmeasured/unverified. No parent checkbox closed.

### RME II checkpoint floor and abrupt-exit recovery

Optional externally retained minimum checkpoint is now enforced by ancestry membership and complete replay, rejecting stale and forked histories relative to that pin. The caller must supply a current authenticated checkpoint; old calls without it remain unchanged. Actual process exits before/after link publication pass retained-head recovery and retry. Abandoned temporary blobs remain; safe concurrent reclamation, actual power-loss validation, external head authority and mandatory deployment wiring are open. No parent checkbox closed.

### GOV09 inherited CPU limit handling

Both legacy and fresh worker paths now restore the CPU-limit signal to its default unblocked state even when no explicit tighter CPU budget is supplied. Actual child probes and busy-loop termination pass locally, preserving host limits and masks. OS containment, aggregate process resource limits, pre-startup enforcement and full exact-head validation remain open. No parent checkbox closed.

### GOV09 legacy result preflight alignment

Legacy fork execution now uses the same bounded stable-JSON result preflight as the fresh interpreter, with five pre-encoder overflow controls and twelve exact byte-cap controls passing locally. Full legacy fork-guard suite passed. Original result construction, arbitrary subclass hooks, aggregate resource enforcement, OS containment and representative performance remain open. No parent checkbox closed.

### GOV09 inherited address-space and pre-fork deadline repair

Both workers now compare current mappings against the effective finite inherited/requested address-space limit even without an explicit request cap. Real child entry probes pass; legacy rechecks its deadline after the native-task guard and before fork. Complete local fork guard and structured transport fixtures pass. Aggregate resource limits, pre-startup/atomic ownership, hard parent memory, filesystem/network containment and full candidate CI remain open. No parent checkbox closed.

### ENG/GOV09 shared result helper dependency repair

Engineering acyclicity gate failed on d890c02 because the legacy result helper import reached the structured entry and API. Extract the unchanged encoder into a dependency-free sibling module and preserve the existing gate. Both local subprocess suites pass; exact-head installed wheel/roundtrip and static graph validation remain required. No parent checkbox closed.

### GOV09 post-spawn cleanup repair

The structured transport now covers descriptor-stack cleanup inside its assigned-child ownership region. An actual spawned child is reaped and accounted for even when an injected duplicate-close error occurs after spawn; the status is WORKER_ERROR rather than fallback-eligible UNSUPPORTED. Invalid metrics containers are refused before setup. Atomic spawn-to-ownership, competing reapers, aggregate limits and OS containment remain open. Local fixture passed; exact-head CI required. Stage integration withheld under the owner's latest limitation condition. No parent checkbox closed.

### GOV09 deferred site initialization

Fresh worker now starts with -I -S and initializes trusted site dependencies after descriptor cleanup and resource limits. Actual virtual-environment startup hook regression and full transport fixture pass locally. Initial interpreter bootstrap, trusted site code, aggregate resource enforcement, filesystem/network containment and full exact-head scientific integration validation remain open. No parent checkbox closed.

### RME II cooperative temporary reclamation

Explicit bounded local temporary reclamation now shares a cooperative directory-lock protocol with publishers. Actual interrupted and active publisher tests pass, immutable snapshot names are preserved, and overflow refuses deletion before scanning completes. Requires stable trusted local POSIX store, no mixed old/new writers, reserved tempfile namespace, and flock support. Distributed coordination, authenticated head authority, actual power-loss validation and partial-cleanup I/O recovery remain open. No parent checkbox closed.

### Consolidated limitation remediation — 2026-12-15

See [live inventory, combined implementation and outstanding closure criteria](consolidated_limitation_audit.md). All 102 checklist entries audited: 17 checked and 85 open (not a project completion percentage). Added compute-only profile and request fd closure, authenticated checkpoint recovery, fixed-order Horner portfolio, independent exact grid checker, full finite Boolean MILP/ANF comparator and finite three-arm matched-score controls. 27 research tests, two subtests, nine legacy and two structured fixture tests pass locally. Actual seal enforced in local subprocess. API routing and CI expansion await full repository tests. No parent checkbox closed; all negative evidence and external acceptance gates retained.

### Consolidated increment 02

See [current closure criteria](consolidated_limitation_increment_02.md). Scoped GOV-09 descriptor/TSYNC, RME II public checkpoint rotation, RDTE V.2 separable portfolio and independent grid acceptance, and 015B exact weighted/grouped cost proof candidates locally pass. No parent acceptance checkbox closed; broad engineering/refactors, research integration, OS aggregate controls and independent acceptance remain open. Stage unchanged.

### Consolidated increment 03

GOV-09 descriptor-specific I/O, RME II signed epoch binding and OMLE/015B frozen declared domain model now pass local regressions. See [increment 03](consolidated_limitation_increment_03.md). No parent checkbox closed. Full new-head CI required; stage unchanged.

### Consolidated increment 04 — independent bounded algebra verification

Lower-set interpolation and executable-snapshot pin binding repair the independent RDTE verifier's avoidable Cartesian work and injected pin mismatch. Five focused tests pass, including 48 exact/altered-target pairs. See [increment 04](consolidated_limitation_increment_04.md). Full new-head CI and broader closure criteria remain open; no parent checkbox closed.

### Consolidated increment 05 — support-aware exact grid

Optional bounded support-envelope proof mode, metered planning, exact fallback and 8/8 focused local tests. On the constructed sixth-power sum, 25 versus 210 points, total work 1393 versus 10710 and median 0.844 versus 4.889 ms (nine local runs each). Default degree mode and RDTE routing unchanged; whole-workload characterization, general cancellations and broader closure matrix remain open. See [increment 05](consolidated_limitation_increment_05.md). No parent gate closed.

### Consolidated increment 06 — RME II replay commitment consistency

Freeze replay snapshots, trust history and public key policy entries before validation; recheck final replay head before exposing receipt. Five focused boundary regressions fail on predecessor and pass after repair using exact retrieved interface excerpts and mocked graph/storage boundaries. Actual public-key signature verification exercised. Explicit Discovery coverage added. See [increment 06](consolidated_limitation_increment_06.md). Full installed-package CI, authority deployment and broader closure matrix remain open. No parent acceptance gate closed.

### Consolidated increment 07 — budget-preserving automatic grid selection

Optional auto mode reserves a fitting degree-grid budget, bounds speculative planning to at most one-eighth of baseline evaluation work, and falls back without dropping proof points. Twelve focused tests pass; 48 seeded identities and altered targets tested. Matched local metered work 26087 -> 22291 (13 improved, 35 incurred overhead). Default degree mode unchanged. See [increment 07](consolidated_limitation_increment_07.md). Full CI and broader closure matrix remain open; no parent checkbox closed.

### Consolidated increment 08 — exact signed-alias degree refinement

Recognize bounded exact structural cancellation and zero products in the independent verifier's degree/support bounds without rewriting its pinned executable or skipping intermediate bit checks. Two new regressions failed on predecessor; all 15 focused tests pass after repair (including one retained safety control). See [increment 08](consolidated_limitation_increment_08.md). Full installed-package CI and broader closure matrix remain open; no parent checkbox closed.

### Consolidated increment 09 — verified input snapshots and integrated grid selection

Snapshot primary DAG, proof graph, external pins and residual claims before commitment replay; expose explicit independent degree/support/auto grid mode in synthesis, with default degree and shared work budget retained. Seven new regressions fail on predecessor, 36 actual production-module subset tests pass after repair. Constructed mixed sparse synthesis: 5240 -> 2963 total metered work, identical 15/13 arithmetic-operation DAGs. Snapshot validation overhead not included in meter; full CI required. See [increment 09](consolidated_limitation_increment_09.md). No parent checkbox closed.

### Consolidated increment 10 — replayable independent grid certificates

Add grid_identity proof graph rule and emit content-addressed replay inputs for independently verified residual programs. Existing acceptance, revocation and shared budget retained. Four new graph controls and 40 combined actual mathematical subset tests pass; full authenticated storage/recovery integration test added for CI, not run locally. See [increment 10](consolidated_limitation_increment_10.md). No parent checkbox closed or stage merge.

### Consolidated increment 11 — recurrent transition consistency

Capture appended graph and both trust/revocation sequences before audit and serialization. Two deterministic transition regressions fail on predecessor and pass after repair. Actual signed grid-certificate persistence, revocation and ancestry recovery pass locally; combined exact production subset 43/43 tests. See [increment 11](consolidated_limitation_increment_11.md). Full installed-package CI and broader closure matrix remain open; no parent checkbox closed or stage merge.

### Consolidated increment 12 — authenticated local head publication

Add authenticated Ed25519 local head compare-and-swap and recovery, with independently retained prior digest and freshness floor, complete ancestry replay, bounded regular-file reads, cooperative locking, atomic replace/fsync and verified identical retry. Four new filesystem/authority controls and 47 combined local production-subset tests pass. No actual power-loss, distributed authority, mandatory application integration or performance claim. See [increment 12](consolidated_limitation_increment_12.md). Full CI and broader closure matrix remain open; no parent checkbox closed or stage merge.

### Consolidated increment 13 — recurrent replay efficiency

Reuse validated prior state in shared transition kernel; retain full proof audit, canonical byte comparison, two-pass storage reads and explicit final-head check. Three new controls, 50/50 actual local subset tests. Matched 32-generation fixture: direct loads 95 -> 32, filesystem loads 191 -> 128; median 118.966 -> 65.372 ms and 207.227 -> 153.957 ms respectively (seven runs per arm). See [increment 13](consolidated_limitation_increment_13.md). Full CI and broader closure matrix remain open; no parent checkbox closed or stage merge.

### Consolidated increment 14 — indexed proof-graph scheduling

Dependency-indexed sorted readiness waves preserve proof budget, status order, revocation and recurrent snapshot bytes. 52/52 local production-subset tests, 72 seeded topology fixtures and 18 actual old/new receipt comparisons. On the constructed 241-node deep proof graph, scheduling median 0.561072 -> 0.087564 ms; full audit 9.322781 -> 8.793619 ms. No general runtime or memory claim. See [increment 14](consolidated_limitation_increment_14.md). Full CI and broader closure matrix remain open; no parent checkbox closed or stage merge.

### Consolidated increment 15 — primary DAG polynomial liveness

Release expanded polynomial references after their last validated DAG use, preserving exact evaluation and receipt accounting. Isolated production subset 54/54 tests; old/new receipts match at seven work limits. On a constructed 127-instruction fixture, tracked live combination maps 122 -> 61; traced Python peak 262448 -> 83296 bytes (68.3% reduction); median runtime 3.229738 -> 3.198157 ms. No RSS or general speed claim. See [increment 15](consolidated_limitation_increment_15.md). Full CI and broader closure matrix remain open; no parent checkbox closed or stage merge.

### Consolidated increment 16 — verified direct DAG power lowering

Optional binary power lowering and dag_portfolio compare verified executable forms including the expanded residual itself, retaining the linear default and shared work budget. 58/58 isolated production-subset tests; 63 constructed power-subset cases. Among 60 matched cases, 15 improved and 45 tied; selected arithmetic cost 397 -> 380, metered search/proof work 39770 -> 49718. Preserve increased acquisition cost and opt-in policy. See [increment 16](consolidated_limitation_increment_16.md). Full CI and broader closure matrix remain open; no parent checkbox closed or stage merge.

### Consolidated increment 17 — invocation-local verified DAG deduplication

Opt-in direct portfolio candidate reuses primary exact-proof cost only for identical canonical program bytes and matching commitment within a single synthesis. Charges compilation and key-byte work; both independent grid replays and final repair audit remain mandatory when selected. Added five regression cases in the existing power-portfolio test file. Local checkout unavailable; tests and performance comparison not yet verified in this session. See [increment 17](consolidated_limitation_increment_17.md). No parent checkbox closed or stage merge.

### Consolidated increment 18 — bounded decoded DAG candidate retention

Prepared streaming winner selection retaining baseline and best eligible decoded programs rather than all compiled candidates. Preserves earliest tie, mode-specific baseline eligibility, complete candidate verification, shared work meter and selected independent proof auditing. Six parameterized full-list-oracle regression cases added; local tests and memory benchmarks not executed due to GitHub DNS failure. See [increment 18](consolidated_limitation_increment_18.md). No parent checkbox closed or stage merge.

## PR #43 handoff

See [frozen handoff](pr43_stage_handoff.md) for all 17 checked and 85 open items at consolidation. No acceptance item is closed by the owner-authorized software merge; continue on the sole successor branch after exact-head validation.

### Consolidated increment 19 — matched acquisition evidence harness

RME1-06: add exact-revision three-arm comparison of pre-dedup, pre-streaming and current synthesis, with historical blob checks and unchanged production dependency guard. Fixed constructed controls, common work caps, independent auto-grid proofs, full receipt parity for streaming, and separate rotated timing and Python allocation measurements. Discovery CI fetches the two pinned source revisions and retains the JSON artifact. Local GitHub DNS failure prevents checkout/execution; results are pending CI, not a measured improvement. No parent acceptance checkbox closed.
