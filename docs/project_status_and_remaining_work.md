# NNPS / SCIENTIA-X / AXIOM-X² — consolidated implementation, evidence and remaining work

**Snapshot: 14 December 2026.** This is the cross-project handover and status
index requested by the owner. It consolidates the maintained repository
specification, implementation status, research register, engineering reports
and deferred roadmap. It is not a new experiment or a fresh audit of every
historical study. The detailed source registers remain authoritative. Preserve
negative results and update the status with evidence after each increment.

## 1. Repository and validation snapshot

| Property | State at inspection |
|---|---|
| Authoritative PR | [#41](https://github.com/psalmprax/non-neural-program-search/pull/41), draft, open, unmerged |
| Actual PR head | `c2b961303c442acfc290c16e2b38a0d529982c29` |
| Base stage | `2f50d8f0bc28d233ca5b55ec1adebcdc14f2536d` |
| Last full seven-workflow green head | `6d0fa3ba289aae054734e6a09e01730b06d47904` |
| Current PR scope | 207 commits; 134 changed files |
| Stage drift at inspection | 0 behind, including pending candidate |
| Saved native-cache implementation | `2aa884b923154907e2ab577f2e636eef9b02385c`, one commit beyond actual PR head; not yet integrated |
| This status update | Documentation-only descendant of native-cache candidate; no new PR, no stage merge |

Current PR workflow observations (not a prediction of the eventual outcome):

| Workflow | Run | State |
|---|---|---|
| Geometric and residual reasoning validation #211 | [49213191821](https://github.com/psalmprax/non-neural-program-search/actions/runs/49213191821) | queued |
| Scientific search and QPhase validation #544 | [49213191764](https://github.com/psalmprax/non-neural-program-search/actions/runs/49213191764) | queued |
| UMSD Lean formal verification #256 | [49213191767](https://github.com/psalmprax/non-neural-program-search/actions/runs/49213191767) | in_progress |
| Core engine tests #676 | [49213191839](https://github.com/psalmprax/non-neural-program-search/actions/runs/49213191839) | in_progress |
| Engineering characterization #4 | [49213191832](https://github.com/psalmprax/non-neural-program-search/actions/runs/49213191832) | success |
| Sparse and scientific discovery #98 | [49213191818](https://github.com/psalmprax/non-neural-program-search/actions/runs/49213191818) | success |
| Pinned APEDP wave bridge #18 | [49213191816](https://github.com/psalmprax/non-neural-program-search/actions/runs/49213191816) | success |

Engineering #4 job 151397470313 reported checked-out merge revision
68708712e16f6b9561886ef5f4fd49e80455b4a5, clean tracked state, eight
engineering tooling tests passed and the real packaging fixture passed.
Both distribution builds and clean wheel installation passed, and **all
eleven required installed smokes passed**: nnps, scientia_x, umsd, qphase_n,
xe, sx, cmx, voc_dc, deepcoder, nnps.chain, nnps.strings. These are actual
CI log results, not just inferred from the green badge. The new
engineering artifact was not independently downloaded/reanalyzed for this
documentation increment. This is a bounded installed-wheel gate, not
full deployment approval. The remaining workflows must be reviewed before
promoting the native-cache candidate.

## 2. Status vocabulary and scope

- **Validated, bounded:** code and declared software checks passed at the cited
  revision. Does not imply independent mathematical proof or real-world utility.
- **Exploratory:** measured development results, including unfavorable findings;
  does not establish a confirmatory or general superiority claim.
- **Candidate:** implementation exists on a saved commit, but required
  integration or full tests have not passed.
- **Partial/open:** some implementation or audit exists, but acceptance
  criteria remain open.
- **Planned/gated/deferred:** no completion claim; gated work needs prerequisite
  closure and explicit review/owner release where applicable.
- **Failed/inconclusive/unresolved:** preserve negative outcomes, don't
  relabel as completed.

Repository-wide Phases 0–10, RDTE V, RME I–VIII, the owner's research
stages 3–7 and SEMANTIA-X are different naming schemes. Progress in one
does not close another. Counts below are checklist items, not percentages of
software, scientific discovery or intelligence completed.

## 3. What has been done: implemented capabilities and evidence

The earlier repository baseline is indexed in
[implementation_status.md](implementation_status.md),
[project_log.md](project_log.md), and the [README](../README.md).
The following summarizes their recorded evidence, not a rerun.

| Area | Work implemented or measured | Evidence and remaining boundary |
|---|---|---|
| NNPS core | Typed search budgets/results, line search, state-aware hand/generated guidance, deterministic program replay, library/actions/features and optional guidance | [NNPS search](nnps_search.md), [study 32](results_study32.md), [study 33](results_study33.md). Phase 1 bounded gate passed, but default state model remains off after failed short-program margin |
| Native engines | XE integer/list/bit/phase vocabularies, SX strings, CMX; resource-limit and replay repairs, geometric partner projection in b64 | Implementation status; 360/360 existing-domain searches matched in recorded engine check. C ownership/modularization and portability still open |
| SCIENTIA-X | Hypothesis archive, Bayes and information gain, evidence ledger, uncertainty, adaptive planners, checkpoint/resume, polynomial verification, continuous/censored scalar Gaussian inference, proposal portfolio and operator memory | [Implementation status](implementation_status.md); software and exploratory results, not calibrated general science |
| UMSD | Exact linear-map equivalence, semantic envelopes, polyhedral/Farkas certificates, finite countermodels, rational budgets, Lean import/checking, bounded axiom proposals | [UMSD research charter](umsd_research_charter.md); finite known-algebra control confirmatory result only, no broad transfer |
| AXIOM-X² / ODE-X | Bounded Rust integer/rational runtime, Python bridge, experiments 002–014 and measurement operator synthesis | [AXIOM-X README](../axiom_x/README.md), historical experiment documents. No new universal operator language or novelty claim |
| RDTE I–IV | Representation recovery, integer/tensor recovery, hidden-structure and latent-geometry controls, retrospective public measurements | [RDTE I](rdte.md), [II](rdte_ii.md), [III](rdte_iii.md), [IV](rdte_iv.md). Interpolation is stronger on recorded prediction controls |
| RDTE V.1 | Exact sparse/moment/contrast/covariance annihilators; Gaussian/noisy and bounded calibration variants; point/batch predictive commitments, dependence and robustness controls | [RDTE V](rdte_v.md), RD-01/02. Independent measured calibration and general model-misspecification tests outstanding |
| GICO-X | Finite integer-input rational tensor cuts and local maps; Euclidean prices, bounded width estimates, cut duals, label network synthesis, finite partition search, compositional cut-rank memory | [Tensor geometry integration](tensor_geometry_integration.md). General spectrum, degeneration, verified tensor DAG integration and physical cost claims not established |
| Geometry / residual reasoning | Residual search and ablations, metered/fused execution, physical-profile and acquisition diagnostics, resource-limited worker paths | [Geometric reasoning](geometric-reasoning.md), [residual diagnostic probe](residual-ablation-015c3b2b3a-diagnostic-probe.md). Full research sequence and independent cost verification open |
| Evidence governance V1–V6 | Canonical commitments, signed event ledger, incremental audit, versioned trust policy, witnessed journal, single-domain durable at-most-once release authority | GOV-01–05, [progress register](rdte_rme_progress.md). External trust roots, rollback and compromise recovery, OS isolation and deployment evidence open |
| RME I | Proof-carrying graph, exact rational identities/counterexamples, moment proofs, residual witness/repair, signed calibration binding, adaptive Horner, bounded computational DAG | RME1-01–05; [DAG benchmark](rme_i_computational_dag.md). Stronger fixed-order CSE removes adaptive advantage; DAG objective, reuse and independent checking open |
| QPhase / QPhase-N | Bounded basis/phase gate synthesis and Z3 equivalence checks, resource-aware proposals | [QPhase-N](qphase-n.md). Not universal quantum simulation, global phase convention and broader gate support open |
| QEC-X | Bounded CSS/subsystem algebra, decoding, categorical faults, repeated-round circuits, constructive search | Implementation status. No measured hardware, threshold, equal-qubit advantage or general scaling claim |
| Scientific adapters | Nine supported families with planted-model and bounded synthetic/public tests | Implementation status and specification Phase 7; none promoted as independently measured-data validated |
| APEDP bridge / VTX | Bounded pinned bridge and retrospective physical controls | [VTX-II](vtx_ii.md) and bridge workflow. Not independent general integration or a new physical measurement |
| Engineering | Static AST/dependency/typing reports, packaging probes, native source inclusion, DeepCoder shared benchmark extraction, fail-closed installed checks, ten-helper packaging expansion | Section 4; eleven current installed smokes passed, broader package and maintainability gates open |
| Research architecture | TG, CMP, TGSC, ATG, UNI design records and measurable acceptance criteria | Section 7; documentation exists, not completed integrated engines |

### Negative results that must not be lost

- Study 32's 1,350 fresh tasks at 1 CPU second each: recorded 77.0% versus
  57.2%; study 33's 6,000 tasks: 51.9% versus 43.4% overall, but -5.1 points
  on two-line tasks violated the registered -3 point margin. Keep the
  state-model default off. Study 33 tasks had been used in study 24.
- SCIENTIA-X fixed schedule and residual baselines sometimes win; real
  proposer allocation 11 versus 8 passes in 144 paired tasks was
  inconclusive, with interval including zero. Fixed equal allocation remains
  default. UMSD v0.1 false identity survived finite controls; v0.2
  confirmatory pass is restricted to known finite control algebras.
- RDTE IV retrospective interpolation remains stronger on the reported
  prediction control. Finite tensor rank checks are not complete
  feasibility tests or general spectrum results.
- Experiment 014: six mixed nonlinear calls versus eight restricted parity
  calls, but unrestricted parity also needs six; uniform cost is not
  measured physical cost. Experiment 015 local prototype's advantage
  disappeared under complexity penalties; four-variable nonlinear run
  unresolved; 015B is unimplemented.
- Adaptive Horner on 60 constructed polynomials: expanded tree 1552,
  best fixed tree 1024, adaptive tree 1010. Stronger DAG comparison:
  adaptive 963, best fixed-order DAG 953, retrospective per-case best 943.
  No general performance or amortized gain. RME1-06 must target DAG cost.
- Successful proof replay, signed evidence and software tests do not imply
  empirical truth, scientific novelty, general quantum advantage, superiority
  over LLMs or sustained recursive self-improvement.

## 4. Engineering: done, in progress, and not done

| Work | Current status |
|---|---|
| Full static inventory | Measured. First report 736 files, 6260 functions; current engineering #4: 739 files, 6270 functions, zero parse errors, 91 spans >100 lines, 312 functions >20 AST decisions, 197/2094 fully annotated public-candidate functions. Heuristic categories and AST decisions are not authoritative public API or cyclomatic complexity. |
| Baseline dependencies | 1635 static local edges, 36 heuristic library-to-study/test occurrences, four two-module static SCCs, no module collision in first report. Review reachability before moving code. |
| Native wheel/sdist files | Nine C/header inputs included; actual installed xe/sx/cmx checks passed. |
| DeepCoder historical import | Shared interpreter extracted; installed native Python/C boundary checks passed; process-global switch preserved, not thread-safe. |
| Ten reusable Python helpers | Included in actual c2b96130 PR head; engineering #4 eleven installed functional smokes passed. |
| Standalone native cache | Saved candidate 2aa884b9: shared content-keyed cache for ctxmix/distsearch/genrel, five additional existing modules plus helper, 12 native inputs; recorded 14 local engineering tests including five real GCC tests and fixture packaging. Full installed NNPS checks (14 proposed smokes) not yet executed at that candidate. |
| Dependency closure | Original 16 omitted static edges; 15 measured after DeepCoder extraction; six predicted after ten-helper packaging; one predicted after cache candidate (nnps/regress -> run18). Recompute on fresh artifact; not zero confirmed missing dependencies. |
| Actual sdist round trip | Fixture verified, full NNPS wheel from sdist and separate installation not yet implemented/tested as required gate. |
| Historical reproduction | run18 depends on archival results, A/B caches and additional study modules. nnps.regress is an archival driver; explicit checkout/data contract and refusal/skip behavior remain to implement, not solved by shipping all historical files. |
| Optional dependency matrix | Base-only and advertised extras, supported Python/platforms, non-root read-only prefix, cache integrity, provenance and release license not fully validated. |
| High-risk functions | No refactor yet: persistent_fused.advance (170 lines/134 decisions), continuation.advance (144/134), decode_css_bp_osd (200/87), decode_temporal_detector_bp_osd (174/83), reasoning_graph.audit (124/83); characterization before changes. |
| Public interfaces and native ownership | Authoritative API inventory, type checks, C state decomposition, ABI/search-order invariance, memory/file/CPU caps, sanitizer checks, full re-audit remain open. |
| Engineering acceptance | ENG-01–09 all remain open; partial work above is not gate closure. |

Native-cache limitations: no authenticated/hermetic compiler store,
system-header closure, cache eviction, corruption recovery, single-flight,
untrusted-code isolation, Windows/macOS support or full non-root proof.
See [native cache candidate](engineering_native_cache.md),
[baseline](engineering_baseline_native_repair.md),
[DeepCoder repair](engineering_deepcoder_dependency.md) and
[helper dependency audit](engineering_helper_dependencies.md).

## 5. Original repository-wide implementation phases (0–10)

These are the existing specification phases, independent of RDTE and
owner research sequencing. Source: [implementation specification](implementation_and_validation_spec.md)
and [implementation status](implementation_status.md). Do not mark an
entire phase complete from one bounded success.

| Phase | Existing progress | Remaining acceptance work |
|---|---|---|
| 0 integrity/CI | Earlier replay/ledger repairs and bounded engine parity, CI at specific heads | Exact new head tests, skips/coverage, cross-platform replay, integrity and review continuously |
| 1 state-aware search | Search interfaces and Phase 1 study 32 pass; study 33 default-promotion failure | Standard state/feature and consumed-budget contract, remaining-cost scorer, cheap selective scoring, depth heads, bottom-up/meet-in-middle, certified shortest curriculum, pattern databases, composition, failure constraints, lexicase/evolution strategies; matched registered tests |
| 2 hot path | Existing C engines and prior optimization | Stable compiled engine interface, semantics/search-order preserving acceleration, measured time/memory and parity; no complete phase |
| 3 reachability/selection | Bounded search, held-out replay | Computed arguments, candidate reachability benchmark, fit ranking, active examples, abstention and independent generalization |
| 4 controlled improvement | Features, guide retraining and library growth measured as components | Budget-matched loop and independent transfer/ablation, verified reusable abstractions and cumulative acquisition cost |
| 5 sequence/perception | Context mixer and optional baselines, candidate native packaging | ARM/platform, drift detection, signal vocabulary and measured transfer; optional dependency checks |
| 6 scientific inference | Bounded SCIENTIA-X and RDTE primitives | Unified scientific contracts, vector experiment costs, categorical/multistep planning, uncertainty/calibration, independent verifier registry, closed-loop runner and replicated proposer allocation |
| 7 scientific adapters | Nine exploratory families | Independent measured data and comparator for each; see section 6 |
| 8 quantum | QPhase/QEC-X bounded software | Global phase, explicit gate/depth/routing/error cost profiles, new gate semantics, exact references, measurement/rotations/noise, optimizer comparison; QEC noisy preparation/readout, two-qubit gauge measurement, second size, detector parity, leakage/crosstalk, device calibration, thresholds and replication |
| 9 external proposer | Existing hooks and hand seeds | Optional structured model interface, independent sandbox/verifier, frozen data controls, provenance/costs, matched NNPS/model/hybrid arms; preserve strictly non-neural baseline |
| 10 packaging/deployment | Engineering repairs above | Full install/extra/platform coverage, paths/config audit, native allocation/error handling, resource isolation, release manifest/reproducibility, license decision and quality gates |

For residual historical questions not enumerated as a new task ID, retain
[open_questions.md](open_questions.md) as the authoritative source; its
15 sections include scale beyond custom languages, hundreds of operations,
libraries, unfinished studies, unbuilt original design elements, perception,
open-ended language, problems without checkers, older string/adapter/QEC
checks, replay and Phase 1 leftovers. This snapshot does not silently close
or newly assert completion of any of them.

## 6. Scientific-adapter work outstanding (Phase 7)

All nine families remain exploratory. Required work, summarized from the
existing specification:

| Adapter | Outstanding |
|---|---|
| Scalar equations | Non-polynomial and numeric fitting, independent symbolic/sparse comparator, noise calibration and held-out transfer |
| Polynomial dynamics | Measured trajectories, latent variables, delays, irregular sampling, conserved quantities, correlated errors |
| Mass-action chemistry | Stoichiometry, positivity, conservation, dimensions, measured kinetics and rate calibration |
| Generalized Lotka–Volterra | Sparse interactions, identifiability/uncertainty, measured ecology and chronological holdout |
| Molecular reaction graphs | Charge, valence, atom balance, stereochemistry, thermochemistry, independent chemistry tools/data |
| MS/MS spectrum-first | Instrument calibration, isotope/adduct handling, blind/replicate spectra, library comparison, false discovery control |
| Single-step product graphs | Atom mapping, validity, blind reaction-class generalization, conditions and uncertainty |
| Multi-step pathway search | Intermediate stability, balance, cycles, route uncertainty, independent validation and comparisons |
| Materials | Descriptor/target uncertainty, independent structures/sources, real calculations or measurements, near-degenerate alternatives |

Each requires preregistration, frozen splits, no-signal/wrong-family
negative controls, noise/mismatch/outlier/drift/correlation tests, coverage,
false discovery, calibration, predictive error, constraint and abstention
reporting, and independent replication. None is claimed complete here.

## 7. Research work: all ordered checklist gates

This is a count of the actual checkbox items in
[rdte_rme_todo.md](rdte_rme_todo.md) at the source revision, including
continuously maintained gates, not a percentage complete. 15 checked
bounded subtasks, 77 unchecked. Additional RME II–VIII and
SEMANTIA-X milestones follow separately; there is overlap with UNI and
other acceptance gates, so do not sum them into an overall project score.

| Track | Checked | Open |
|---|---:|---:|
| INT | 3 | 3 |
| ENG | 0 | 9 |
| RD | 2 | 8 |
| GOV | 5 | 5 |
| RME1 | 5 | 5 |
| TG | 0 | 10 |
| CMP | 0 | 4 |
| TGSC | 0 | 10 |
| ATG | 0 | 10 |
| UNI | 0 | 8 |
| OMLE | 0 | 4 |
| GATE | 0 | 1 |
| Total | 15 | 77 |

### Checked bounded subtasks (full IDs)

- **INT-01** — Consolidate PR #40 into #41 and retain both histories.
- **INT-02** — Inspect current PR, saved representation candidate and upstream
- **INT-03** — Prepare ancestry-preserving reconciliation of stage and candidate;
- **RD-01** — Exact sparse obstruction, moment/contrast and bounded annihilator
- **RD-02** — Point and batch split-conformal commitments and explicit sampling
- **GOV-01** — Canonical model/calibration/query commitments; declared separation.
- **GOV-02** — Signed ledger and incremental verification in static-key journal;
- **GOV-03** — Versioned policy, rotation, quarantine and witnessed chain audit.
- **GOV-04** — Governed transactional journal and post-commit witness checks.
- **GOV-05** — Shared authoritative release reservation, process-crash and
- **RME1-01** — Content-addressed typed graph, topological replay, exact rational
- **RME1-02** — Exact residual diagnosis, bounded constructive witness and
- **RME1-03** — Signed calibration binding, quarantine and scope separation;
- **RME1-04** — Integrated adaptive Horner candidate; compare expanded,
- **RME1-05** — (bounded implementation CI validated at 0063410f): represent executable arithmetic as a canonical

### Unchecked tasks (full source descriptions and continuation clauses)

- **INT-04** — Verify exact new candidate/PR head against stage and run all applicable workflows (including AXIOM-X if triggered); inspect failures, skips and test coverage; fix before claiming completion.
- **INT-05** — Independent review / explicit owner-approved promotion as applicable; merge only when authorized. Preserve failed experiments.
- **INT-06** — Keep this TODO list and progress log current after every increment.
- **ENG-01** — Reproducible architecture, complexity, typing and dependency inventory. Full baseline report collected (736 parsed files, 6260 functions); static cycles and missing package imports analyzed. API classification, reachability and native review pending.
- **ENG-02** — Characterize clean wheel/sdist build and installed-package behavior. Actual installed xe/sx/cmx and voc_dc repairs verified; all eight required smokes passed at 6d0fa3ba. Ten-helper packaging candidate and eleven-smoke gate locally tested at tooling level. Full expanded CI, broader adapter and actual NNPS sdist-install validation pending. Dependent native-cache candidate migrates ctxmix/distsearch/genrel, packages their helpers and adds three more installed checks (14 total); five real GCC tests and fixture packaging passed locally. See [native cache evidence](engineering_native_cache.md). See [helper closure evidence](engineering_helper_dependencies.md).
- **ENG-03** — Separate study scripts and preserve reproduction/entry points. First bounded extraction: installed voc_dc no longer depends on run24 (actual native smoke passed); historical parity checks and further dependency separation remain under review.
- **ENG-04** — Characterize and refactor high-risk functions, starting with persistent_fused.advance.
- **ENG-05** — Add precise types to selected public package APIs and check them.
- **ENG-06** — Decompose xe.c and make state ownership explicit; preserve exact behavior and limits.
- **ENG-07** — Complete reliable non-editable packaging, clean-install CI and license decision.
- **ENG-08** — Add import boundaries, skip reporting, incremental lint/type/build gates and regression controls.
- **ENG-09** — Repeat comparable quality audit and review; no promised score.
- **RD-03** — Calibrate covariance, dependence, likelihood uncertainty, contamination and distribution-shift bounds using independent data. Report simultaneous coverage and uncertainty, negative controls and assumption violations. Do not claim arbitrary conditional coverage or independence from IDs.
- **RD-04** — Validate noisy continuous inference, censoring, model misspecification and nonlinear/out-of-class nuisance; preregister acceptance and abstention.
- **RD-05** — Complete resource-aware Pareto frontier or certified bounded gaps; evaluate strong mixed measurement/decoder baselines; preserve trade-offs.
- **RD-06** — Extend GICO-X beyond finite bounded grammar only with independent mathematical certificates; no general tensor-spectrum claim without proof.
- **RD-07** — Independent APEDP integration with frozen version and governance; existing pinned bridge is a bounded integration check, not full validation.
- **RD-08** — Preregister independent frozen families and measured evidence, compare strong symbolic/tool-augmented and simple lookup/interpolation baselines under matched resources; report failures and uncertainty.
- **RD-09** — Independent mathematical verification of relevant certificates (Lean or independently implemented checker); document trust assumptions.
- **RD-10** — Close RDTE V.1 review gate before RDTE V.2.
- **GOV-06** — Deploy independently controlled trust roots, current policy source, timestamp/witness service, protected-label ACL and authenticated remote execution. Demonstrate freshness, independent hosting and no direct bypass.
- **GOV-07** — Protect against entire database rollback, witness equivocation and root/witness compromise. Define key recovery, legacy migration and continuity; preserve consumed IDs across recovery.
- **GOV-08** — If distributed operation is required, define fault model and consensus/linearizability protocol, test partition, restart, duplicate and ambiguous commits. Do not claim it from SQLite locking.
- **GOV-09** — Bound CPU, memory, wall time, file output, subprocesses and callbacks at OS level; verify no protected data access. Reuse existing resource-limited worker infrastructure where compatible; new PCRG path is not yet isolated.
- **GOV-10** — Measure integrated overhead, harden malformed-input handling, optimize governed full policy replay and audit recovery; verify equivalence against full replay, not just speed. External gates remain open even if mathematical development proceeds on development-only data.
- **RME1-06** — NEXT MATH TASK: optimize the DAG cost directly and compare ordinary hash-consing/CSE, conventional factorization, fixed-order Horner+CSE and adaptive+CSE under the SAME cost model and inputs. Add competitive equality-saturation or equivalent rewrite-search baseline. Include acquisition, verification, storage, repeated evaluation, peak memory and CPU/wall time; calculate break-even only in commensurate units.
- **RME1-07** — Learn reusable factorizations/operators beyond structural CSE: typed parameterized patterns, substitution checks, domain constraints, generalization and exact proof obligations. Compare equal-library and equal-budget hand-designed baselines. If improvement vanishes, report it.
- **RME1-08** — Broaden non-polynomial rules only with explicitly checked domains (division by zero, branch cuts, partiality), counterexamples and independent proof kernel. Avoid unsound general equivalence claims.
- **RME1-09** — Integrate checked UMSD/Lean certificates and RDTE statistical certificates with distinct evidence types; graph-bound revocation and authenticated snapshots. Do not upgrade annotations to proofs.
- **RME1-10** — Freeze new families and matched budgets independently of development, include known negative controls, record failure rates and uncertainty. Require independent replay/review before closing RME I.
- **TG-01** — Inventory tensor interfaces, field/axis contracts, resource model and dependencies (with ENG-01/02).
- **TG-02** — Bind exact finite tensor and geometric certificates to PCRG; preserve obstruction vs feasibility distinction (RME1-09).
- **TG-03** — Strengthen higher-dimensional width and price bounds with independently checked normalization (RD-06).
- **TG-04** — Implement typed tensor-aware DAG/contraction plans and matched cost comparisons (RME1-06).
- **TG-05** — Obstruction-guided representation proposals with equal-budget cold controls (RME1-07).
- **TG-06** — Extend certified spectral/asymptotic bounds for declared families; no general exact oracle (RD-06/RME1-09).
- **TG-07** — Research degeneration and border rank/subrank with explicit field/limit semantics and proof obligations.
- **TG-08** — Persistent verified tensor knowledge and reusable operators (gated by RME II–V).
- **TG-09** — Preregister independent frozen tensor benchmarks and matched physical/resource comparisons.
- **TG-10** — Research new geometric invariants and representations; independent novelty and net-benefit evidence (gated by RME VI–VIII).
- **CMP-01** — Define task-specific hypotheses, success/abstention criteria and resource models.
- **CMP-02** — Establish strong symbolic, tensor-network and tool-augmented neural/transformer comparators with matched information/resources.
- **CMP-03** — Ablate geometry, obstruction pruning, verification, recurrence and memory; charge total costs and report losses.
- **CMP-04** — Independently preregister/freeze comparative tasks and verify scoped gains with uncertainty.
- **TGSC-01** — Audit QPhase/GICO-X/PCRG interfaces and semantics with ENG-01/02 and TG-01.
- **TGSC-02** — Design typed tensor/circuit IR; distinguish general algebraic restrictions from quantum realizability.
- **TGSC-03** — Exact bounded complex/algebraic amplitude semantics and independent quantum-circuit reference checks.
- **TGSC-04** — Verified tensor-network lowering and contraction planning with measured resource costs (TG-04/RME1-06).
- **TGSC-05** — Evaluate MPS/TTN and later MERA where justified; bound exactness, bond growth and approximation.
- **TGSC-06** — Geometry-guided circuit synthesis against equal-resource standard optimizers (TG-05/RME1-07).
- **TGSC-07** — Test interference-inspired symbolic proposals against ordinary exact search; no assumed quantum advantage.
- **TGSC-08** — Verified reusable tensor/circuit operator memory (gated by RME II–V).
- **TGSC-09** — Independent tensor/circuit simulator and synthesis benchmarks; separate classical simulation from physical quantum advantage.
- **TGSC-10** — Research novel geometric invariants/representations (gated by RME VI–VIII).
- **ATG-01** — Audit pinned source/theorem dependencies and reproduce selected small arithmetic tensor geometry lemmas; include exact finite matrix multiplication controls (ENG-01/02, TG-01).
- **ATG-02** — Exact rational/algebraic number fields and checked field embeddings, with independent arithmetic controls.
- **ATG-03** — Exact prime valuations, finite-precision p-adic arithmetic and valuation-aware tensors.
- **ATG-04** — Certified arithmetic height and product-formula calculations with explicit place normalization.
- **ATG-05** — Scoped adelic tensor comparison with verified local/global hypotheses and witnesses.
- **ATG-06** — Algebraic differentials and transcendence-degree certificate research; audit period/monodromy dependencies, not numerical independence claims.
- **ATG-07** — Arithmetic obstruction discovery with sound inequalities, constructive controls and matched conventional search.
- **ATG-08** — Integrate typed arithmetic certificates with GICO-X, UMSD and PCRG, dependency pins, quarantine and bounded replay.
- **ATG-09** — Research automatic discovery of arithmetic invariants and reusable operators (gated by RME IV–VIII).
- **ATG-10** — Independent formal proof and frozen comparative benchmarks, including resource/negative controls and reviewed theorem statements.
- **UNI-01** — Shared architecture/dependency inventory, typed interfaces and trust/cost boundaries (ENG-01/02, TG-01, TGSC-01, ATG-01).
- **UNI-02** — Independently verified cross-representation translation with domain/shape/field and tamper controls (TG-02/04, TGSC-02, ATG-08, RME1-09).
- **UNI-03** — Resource-aware representation selection and sound obstruction pruning; strong matched baselines and full acquisition/verification cost (RME1-06, TG-05, CMP-01/03).
- **UNI-04** — Verified reusable operator and representation synthesis, explicit starting grammar, equal-library/equal-budget comparisons and independent transfer (RME1-07 and relevant later gates).
- **UNI-05** — Persistent verified knowledge and bounded recurrent learning, replay, revocation and rollback (gated by RME II–V).
- **UNI-06** — Whole-system resource/evidence accounting and independent validation, including failures and abstentions (RD-03–09, GOV-09/10, CMP-01–03).
- **UNI-07** — Preregister matched symbolic, tensor/circuit and tool-augmented neural STEM benchmarks; measure coverage, correctness and net resource benefit (CMP-02/04, TG-09, TGSC-09, ATG-10, RME1-10).
- **UNI-08** — Governed discovery-strategy evolution and multigeneration net-benefit evaluation (gated by RME VI–VIII).
- **OMLE-01** — Reconcile Experiment 014/015 code and documented baselines with current consolidated implementation; local 015 was not promoted.
- **OMLE-02** — Resolve four-variable nonlinear optimization with certified bounds or explicit unresolved outcome; verify correlated fault domains and nonuniform physical/complexity costs against strong baselines.
- **OMLE-03** — Implement demand-driven operator and separating-constraint generation (015B), rather than enumerating every operator first. Compare full MILP, constraint-only and joint search at matched resources; prove any lower bound and replay all fault cases in the declared finite model.
- **OMLE-04** — Demonstrate representations not efficiently constructed by competing methods, rather than only cheaper acquisition of the same library; independent frozen-family transfer and cumulative cost accounting.
- **GATE-01** — RDTE V.2, Experiment 015B, RME II and owner's stages 3–7 require prerequisite closure and review. SEMANTIA-X remains deferred until the owner explicitly releases its sequencing gate.

The detailed acceptance contracts remain in
[tensor geometry integration](tensor_geometry_integration.md),
[transformer comparison](tensor_geometry_vs_transformers.md),
[TGSC](tgsc_quantum_inspired.md),
[ATG](arithmetic_tensor_geometry_roadmap.md),
[tensor geometry and number theory](tensor_geometry_number_theory.md),
[unified mathematical intelligence](unified_mathematical_intelligence.md),
[maintainability](codebase_maintainability.md) and
[RME roadmap](rme_roadmap.md). External matrix multiplication,
Schanuel and Riemann-related research is recorded as motivation, not
proofs independently reproduced by this repository. No general
mathematical or physical claim follows from the bounded implementations.

## 8. Subsequent RME milestones — all gated

| ID | Stage | Required acceptance evidence |
|---|---|---|
| RME2 | Persistent recurrent mathematical state | Immutable versioned snapshots, deterministic transitions, authenticated dependency pins, atomic crash recovery/rollback, bounded memory and equivalence to replay |
| RME3 | Obstruction-driven reasoning recurrence | Typed failures, bounded termination, no repeat-state loops or final-holdout tuning; matched nonrecurrent ablation |
| RME4 | Knowledge consolidation | Canonical equivalent representations, deduplicated reusable certificates, revocation propagation, cumulative acquisition and frozen-family transfer |
| RME5 | Meta-operator synthesis | Typed operators with domains, preconditions, invariants, costs and independent proofs; matched fixed grammar/library comparison |
| RME6 | Strategy synthesis | Learn strategy from development evidence alone; matched resources and information, recurrence/memory/failure-learning ablations |
| RME7 | Governed architecture evolution | Isolated proposals, immutable external verifier, signed artifacts, explicit promotion authority, resource caps, rollback |
| RME8 | Independent multigeneration RSI evaluation | Preregistered fresh tasks, negative controls, cumulative costs, cold/warm starts, repeatable net benefit with uncertainty and saturation reported |

RME I itself remains open at RME1-06–10. All later persistent/recurrent
and architecture-evolution proposals require independent validation,
immutable proof/evidence rules and approved promotion. RDTE V.2,
Experiment 015B and owner research stages 3–7 remain gated. No general
recursive self-improvement demonstrated.

## 9. SEMANTIA-X — all 12 deferred

| Phase | Component | Required evidence before promotion |
|---|---|---|
| SEM-01 | Typed executable semantic IR | Formal meaning contract, type/binding checks, canonical representation, exact interpreter on bounded language fragment and negative controls |
| SEM-02 | Non-neural language parser | Supported sentence-to-IR mapping, alternative parses, compositional and out-of-grammar tests |
| SEM-03 | Semantic counterexample engine | Witnesses distinguishing genuinely different interpretations, clarification and equivalence tests |
| SEM-04 | Temporal world knowledge engine | Versioned source-linked facts, validity/observation time, historical query, revision and persistence tests |
| SEM-05 | Contradiction and uncertainty engine | Competing claims, provenance-aware inference, retraction, abstention and calibration tests; no explosion from contradictions |
| SEM-06 | Autonomous lexical learning | Learned word senses from evidence; contrast with fixed lexicon and simple frequency baseline on frozen vocabulary/context splits |
| SEM-07 | Semantic grammar discovery | Learn compositional rules, validate on unseen constructions and compare acquisition cost against hand rules and established parsers |
| SEM-08 | Acquisition-aware knowledge learning | Select discriminating evidence under explicit budgets; compare with retrieval-only, random and direct acquisition baselines |
| SEM-09 | Multilingual semantic representation | English/German initial parity, preservation of meaning and ambiguity across languages, native-speaker or independent reference review |
| SEM-10 | Autonomous semantic abstraction | Discover representations beyond initial grammar; verified semantics, independent transfer, acquisition-versus-execution cost and ablation |
| SEM-11 | Meaning-preserving language generation | Generate understandable natural language from supported IR/evidence; round-trip semantics, faithfulness and human quality checks |
| SEM-12 | Independent competitive evaluation | Frozen preregistered tests, matched access/resources, strong baselines, independent replication and honest publication of failures |

See [SEMANTIA-X roadmap](semantia-x-roadmap.md). No new semantic
implementation is authorized until explicit owner release after the
existing programme is reviewed. Natural-language and world-knowledge
superiority are not established.

## 10. Ordered next work and release conditions

1. Finish and inspect every workflow on actual PR head c2b96130; investigate
   failures, skips, stage drift. Eleven installed checks have passed; not all
   workflows have passed yet at this observation.
2. Integrate and independently validate native-cache candidate 2aa884b9
   only after step 1. This status document is a documentation-only
   descendant of that candidate. No bypass of its fourteen-smoke gate.
3. Recompute real omitted import graph; explicitly scope nnps.regress/
   run18 archival checkout and data requirements; add refusal tests.
4. Implement required actual NNPS sdist-derived wheel installation, fresh
   environment and functional checks, then base/optional extras and
   non-root native-cache controls; preserve existing editable/ABI behavior.
5. Finish ENG-01/02 classification, shared TG/TGSC/ATG/UNI inventory,
   then ENG-04 characterization of persistent_fused.advance, preserve
   state, budgets, failure outcomes, checkpoints and search ordering.
   Continue targeted ENG-03–09 repairs; do not make a blanket rewrite.
6. Resume bounded RME1-06/UNI-03 DAG-objective optimization, strong
   conventional baselines, costs and independent replay; address adverse
   results before expanding. Then typed translation, reusable operators,
   independent proof and frozen benchmarks under the existing gates.
7. Keep deployment governance, scientific-adapter validation, higher
   RME stages and SEMANTIA-X gates intact. Independent review, explicit
   approval and scope-specific acceptance are required before promotion.

After each increment update [TODO](rdte_rme_todo.md),
[progress](rdte_rme_progress.md), and when scope changes this summary.
Record exact head, CI/fixture/actual experiment distinction, artifacts,
negative evidence, outstanding criteria and next dependency. Do not
invent a completion percentage or a deadline for unresolved research.

**This increment only documents status.** No new algorithms, historical
dependency repair, full sdist gate, refactoring or mathematical experiments
were implemented in this update. No extra PR was created. Full local
repository builds remain unavailable in the documented environment; use
the actual GitHub results and independently verify relevant claims.

## Follow-up engineering candidate (14 December 2026)

See [archival reproduction boundary and source-distribution gate](engineering_archive_sdist.md). The previous outstanding archival preflight and round-trip gate now have code in a dependent candidate, with 20 passing local fixture/tooling tests. Actual NNPS installed/archival execution remains pending and the previous 14-smoke native-cache predecessor must be validated independently. This supersedes the earlier snapshot's "not implemented" wording for these two bounded changes only; all checklist counts and acceptance gates are unchanged.

## Follow-up native-cache validation and ENG-04 candidate (14 December 2026)

Engineering #5 at acd9a901 passed 14/14 required installed checks, both builds
and installation (Core #677 still running at inspection). See [snapshot
I/O and characterization](engineering_fused_snapshot.md) for the narrow
first persistent_fused refactor and five actual SQLite controls. Full
search characterization and the archive/sdist predecessor's own CI are
pending. No complete ENG gate or research phase closed.

## Branch preservation and stage integration

The [stage branch integration register](stage_branch_integration.md) tracks all 59 branch refs at the 14 December inspection, the pending candidate sequence and historical content-review queue. Keep it current before promotion; no branches are to be blindly merged or deleted.


## Superseding integration update — 14 December 2026

The historical snapshot above is retained for provenance. PR #41 exact head
a0a224e546252fae3454327dceb2005ffedd55b0 passed all seven PR workflows and
was merged into stage at 3f1655060c7150bfae8be48e5df1c9a539df6c58 with
identical tree content. Native cache, actual sdist-derived installation,
15 direct and 15 derived smoke checks, archival refusal and repaired fused
snapshot identity are integrated. Restored mixed polyhedral tests passed
Core CI. Nine Core and one Discovery skips remain; no independent human
review or scientific acceptance claimed. Post-merge CI not yet observed.
INT-04/05 bounded tasks closed (17 checked, 75 open in this revision of the
register); ENG-01/02/08 remain open. The next increment adds actual wheel
membership/import-boundary audit, eight local fixture tests passed; full CI
pending. Reuse one active feature branch; do not create new candidate refs.
Historical deletion remains deferred. No new mathematical experiment.


## GSMA-X roadmap extension — 14 December 2026

Added ten open [geometric sparse mathematical attention](geometric_sparse_mathematical_attention.md)
acceptance tasks to the TODO register: 17 checked, 85 open, 102 total.
GSMA is a proposed shared non-neural selection layer, not a separate engine.
RME1-06/UNI-03 remain the next bounded mathematical optimization work after
engineering prerequisites; GSMA-09 is gated by RME II–V. No new algorithm
or measured advantage. PR #43 predecessor 5762222c passed applicable
engineering CI (249 packaged Python sources, zero unreviewed omitted edges,
four static import cycles); remaining engineering gates stay open.

## 2026-12-14 owner-authorized parallel development update

The owner has released the development sequencing restriction for RDTE V.2,
RME II, Experiment 015B and research stages 3–7, not their acceptance gates.
Initial candidates are implemented in src/scientia_x/rdte_residual_algebra.py,
rme_state.py and axiom_demand_synthesis.py. See the [parallel development
register](parallel_research_development.md) and current progress register.
Seven local tests passed with exact production dependencies. Four-bit lazy
joint synthesis remains unresolved; the full greedy arm succeeds. No
independent holdout, APEDP transfer, scientific superiority, production
release, or complete GOV-09 containment is claimed. The matched-worker
benchmark contract repair and geometric CPU-cap regression are tracked
separately. Historical status descriptions above remain dated records.

## Current audited gate inventory — 2026-12-15

The older counts above are historical. The live ordered checklist at 634e4e7 contains 17 checked bounded subtasks and 85 open items, including recurring and scientific acceptance gates of unequal scope. See [consolidated limitation audit and implementation evidence](consolidated_limitation_audit.md) for all 13 tracked workstreams, explicit remaining closure requirements, new combined remediation and separate external dependencies. No overall percentage complete is defined.

## Latest consolidated status — 2026-12-15

The live master register remains 17 checked and 85 open, rather than the older historical count above. See [consolidated audit](consolidated_limitation_audit.md) and [increment 02 closure matrix](consolidated_limitation_increment_02.md) for updated scope, exact predecessor CI and tested bounded advances. No new parent gate closed. This is a gate inventory, not a project completion percentage.
