# RDTE V / RME — implementation and validation register

**Snapshot: 14 December 2026. Scope:** NNPS / SCIENTIA-X / AXIOM-X² research
on PR #41, not a replacement for the repository-wide
[implementation status](implementation_status.md) or
[implementation and validation specification](implementation_and_validation_spec.md).

This is the companion progress record to [ordered TODOs](rdte_rme_todo.md).
Update both after each increment. Record exact commit and validation context.
A local regression pass is not an independent experiment; a green workflow
is not a scientific result or a formal proof of every module. Do not equate
implementation or review by AI with independent human approval.

## Repository baseline and integration

- Authoritative PR: [#41](https://github.com/psalmprax/non-neural-program-search/pull/41),
  branch rdte-v-obstruction-synthesis, draft, unmerged at inspection.
- PR #40 was previously consolidated into #41; no second development PR.
- At the start of this increment, PR head was b7626c00c44b197e0725728e952cd686ea4a1f16.
- Representation candidate 203cf470ba540d7022d8785e30607c6739c3b975 is one
  commit ahead of that head and contains all preceding research.
- The upstream stage branch advanced five commits from cfc0af812 to
  2f50d8f0bc28d233ca5b55ec1adebcdc14f2536d. This reconciliation retains all
  eleven upstream changed files: nine without overlapping changes, discovery
  workflow with both pinned Lean installer and expanded test list, and
  implementation-status document with both upstream audit rows and deferred
  SEMANTIA-X sequencing. New register and roadmap links are documentation,
  not a changed acceptance standard. This candidate needs fresh integrated CI.

## Evidence history

| Increment | Exact reference / evidence | State at snapshot | Remaining boundary |
|---|---|---|---|
| PR40/41 consolidation | ce10a546; combined RDTE V.1 and GICO-X / residual work | Prior history retained | Independent review and new head CI |
| Prediction commitments | aa51c432; [pinned prediction](rdte_v_pinned_prediction.md) | Four CI workflows passed | Declared IDs and pins alone do not authenticate data |
| Evidence V1 / V2 | Standalone prototypes, later ported in V3; 8/8 and 14/14 local tests; 128-event replay 16,384 vs 128 signature checks, 2.877 vs 0.205 s | Local developmental evidence | No integrated timing or general complexity claim |
| Evidence V3 | 998ef927; [signed evaluation](rdte_v_signed_evaluation.md) | Six CI workflows passed | Trusted loader; one authoritative database |
| Evidence V4 | 22f902be; [trust policy](rdte_v_evidence_trust.md) | Six CI workflows passed | Root/witness freshness and independence external |
| Evidence V5 | 0b84c027; [governed journal](rdte_v_governed_evidence.md) | Six CI workflows passed | Current-view provider and witnessed release |
| Evidence V6 | d4a7ffaf; [release authority](rdte_v_release_authority.md) | Six CI workflows passed; 9 local gate tests | Shared authoritative SQLite; not distributed consensus |
| RME I.1 PCRG | 03c32062; [reasoning graph](rme_i_reasoning_graph.md) | Six CI workflows passed; 10 local regression tests plus repository generator replay | Bounded rational polynomial and moment checks |
| RME I.2 residual / trust binding | b7626c00; [obstruction reasoning](rme_i_obstruction_reasoning.md) | 6 local tests, 100/100 constructed counterexamples; discovery CI passed, Core run 667 last observed running | Algebraic correction, not new representation discovery; no true scientific proof from signed records |
| RME I.3 adaptive representation | 203cf470; [representation search](rme_i_representation_search.md) | 7 local tests; 60/60 constructed identities verified; candidate requires integrated CI | Conventional Horner tree search; no CSE-aware or independent benchmark |

For the last observed obstruction head, workflows: discovery #89 / 49196338645,
geometry #202 / 49196338756, bridge #10 / 49196338658, Lean #247 /
49196338636, QPhase #535 / 49196338827 passed; Core #667 / 49196338884
was running at initial inspection. Treat these as historical observations,
not a statement about the eventual outcome. New upstream reconciliation and
candidate head require exact-head validation.

## Scientific evidence and negative results

- RDTE III/IV and GICO-X: see [RDTE V](rdte_v.md) and its references.
  Bounded rank/cut/map certificates do not establish a general asymptotic
  tensor spectrum; matched lookup/interpolation may outperform discovery.
- Experiment 014: six mixed nonlinear calls vs eight restricted parity calls
  in a bounded three-bit, single-fault model; unrestricted parity also needs
  six. Uniform cost is not measured physical cost. No general language invention.
- Experiment 015 local prototype: three-bit mixed schedule advantage disappears
  with complexity penalties; four-bit nonlinear solver run unresolved.
  Local prototype not promoted. 015B remains a proposal, not implementation.
- Adaptive Horner: 60 constructed development polynomials, total expanded /
  best fixed / selected operation count 1552 / 1024 / 1010; 12/60 improve
  on fixed order; only 1.37% aggregate savings over stronger fixed baseline.
  Total counted search work 82,798 (fixed 27,104, adaptive 35,324, final
  verification 6,681). Search units and runtime operation counts differ.
  No measured break-even, independent generalization or superiority established.
- The latest evidence ledger provides integrity and bounded at-most-once access
  under deployment assumptions, not truth of measurements or globally
  distributed availability. Quarantine never restores consumed units.

## Stage state (research naming, not repository-wide phases)

| Gate | State |
|---|---|
| RDTE V.1 | Partial: extensive bounded software verified; empirical, optimization, independent review and deployment gates open |
| RME I | Partial: graph, residual and adaptive search candidates; stronger baselines, CSE, independent checking and broad rules open |
| RDTE V.2 / RME II–VIII | Gated; development plan in TODO document |
| Experiment 015B / Stages 3–7 (owner's research sequence) | Gated |
| SEMANTIA-X SEM-01–SEM-12 | Deferred by owner; do not start |

The repository-wide NNPS implementation specification's phases are separate
from these research labels. Do not reinterpret a successful research increment
as completion of a numbered implementation phase.

## Update protocol (after every increment)

1. Read the actual PR and stage heads, compare ancestry, review new upstream
   changes, and reconcile without discarding earlier work.
2. Select an open TODO ID and its acceptance criteria before implementation.
3. Record changed source, test and benchmark paths, exact commit, actual
   command/run IDs, pass/fail/unresolved counts, and counterexamples.
4. Distinguish locally tested, CI-verified, exploratory, confirmatory and
   independently replicated results using the existing implementation status
   definitions. Preserve negative results and resource limitations.
5. Update [TODOs](rdte_rme_todo.md) only to the level supported by evidence;
   no gate is closed merely because code or a test exists.
6. Keep one active feature branch and one PR targeting stage; never create
   successive candidate branches. Do not advance the tested head while its
   CI runs. Use ancestry-preserving merges after exact-head validation and
   review/owner authorization. Preserve legacy refs until separately retired.
7. Record next blocker, external dependencies and next task. Never claim
   autonomous invention, RSI, novelty or superiority without the appropriate
   independently governed evaluation.

## Append-only progress log

- 2026-12-14: integrated upstream stage delta into the representation candidate
  and created this consolidated register and acceptance-criteria TODO list.
  Candidate is not yet a green integrated head at authoring time. Next:
  validate reconciliation; compare CSE-aware computation graphs and strong
  conventional factorization against adaptive Horner, with cost accounting.

- 2026-12-14: reconciled head 1557b253 verified zero commits behind stage
  at inspection. Previous obstruction head b7626c00 all six CI passed.
  Reconciled discovery #91 / 49197594542 passed, bridge #11 / 49197594548
  and QPhase #537 / 49197594538 passed; remaining checks were running
  at authoring. RME1-05 candidate adds computational_dag.py, dag_identity
  graph rule, seven tests, bench_computational_dag.py and
  [DAG specification and results](rme_i_computational_dag.md).
  Combined local DAG/Horner suite 14 passed in 0.39s. All 60 constructed
  cases verified: expanded 1552/1309 unshared/shared, adaptive 1010/963,
  strongest fixed DAG 953, per-case portfolio 943. Adaptive lost 17, tied
  35, won 8 vs fixed DAG. Negative result: tree optimization does not imply
  DAG optimization. Counted acquisition work retained; no runtime superiority.
  Candidate based on 1557b253; exact source/test hashes and commit history
  identify the implementation. RME1-05 remains unchecked until integrated
  CI; next RME1-06 DAG-aware search, factorization/rewrite and runtime controls.

- 2026-12-14: owner supplied implementation/codebase review rated 6.5/10.
  Independently confirmed PR #42 merged at stage 2f50d8f0 and six push CI
  workflows passed (including AXIOM-X #166). Reconciled PR #41 head 1557b253
  also passed all six workflows; stage ancestry is current at inspection.
  Verified flat src counts (219 non-test-prefix Python files, 187 test_*
  Python files, 39 run*.py), 1522-line xe.c and 170-line advance span,
  editable-only configuration. Other review metrics remain unverified.
  Added [maintainability remediation](codebase_maintainability.md) and
  ENG-01–09 acceptance tasks. No maintainability refactor completed yet.
  DAG candidate 24a37bb2 is retained; new combined head requires CI.
  Next: ENG-01/02 characterization, then bounded refactoring while keeping
  RME1-06 and all scientific/deployment gates open.

- 2026-12-14: inspected tensor geometry on PR #41 at 0063410f and stage
  at 2f50d8f0. Existing GICO-X implements finite geometry, exact cut ranks,
  bounded local restrictions, compositional cut profiles, finite shared-label
  network optimization and partial Lean arithmetic checks. Earlier tensor
  recovery/latent geometry is on stage; GICO-X remains in the draft PR.
  Discovery #92, geometry #205, bridge #12, Lean #250 and QPhase #538 passed;
  Core #670 was running at inspection. Added
  [tensor-geometric reasoning integration](tensor_geometry_integration.md)
  and TG-01–10 to the TODO register; no new tensor implementation or benchmark
  executed. Full asymptotic tensor spectrum, border/degeneration semantics,
  tensor-aware DAG and PCRG integration, independent proofs and benchmarks
  remain open. Next: current-head CI, ENG-01/02, bounded RME1-06 with TG-01
  interface inventory. Preserve all prior research/deployment gates.

- 2026-12-14: verified all six PR #41 workflows at 0063410f passed
  (Core #670 / 49199175132, discovery #92 / 49199175123,
  geometric #205 / 49199175090, bridge #12 / 49199175117,
  Lean #250 / 49199175118, QPhase #538 / 49199175175).
  RME1-04 and bounded RME1-05 now have integrated software validation.
  RME1-06 remains open; fixed-order DAG baseline still beats adaptive
  tree-selected DAG on the earlier development benchmark. Stage ancestry
  current at inspection. Preserved tensor geometry documentation candidate
  2d9447e5 and added [tensor geometry versus transformers](tensor_geometry_vs_transformers.md)
  and [quantum-inspired TGSC](tgsc_quantum_inspired.md), with CMP-01–04 and
  TGSC-01–10 in the consolidated TODO list. Confirmed from repository
  QPhase documentation that the packed gate vocabulary is X/CX/T/T-dagger,
  not a universal quantum circuit simulator. All new tasks remain open;
  no new algorithm, benchmark, quantum advantage or neural superiority
  established. Next ENG-01/02, TG-01/TGSC-01 inventory and bounded
  RME1-06, preserving existing gate sequence.

- 2026-12-14: verified all six PR #41 workflows at 767c64b5 passed
  (Core #671 / 49200908718, discovery #93 / 49200908731,
  geometric #206 / 49200909063, APEDP bridge #13 / 49200908708,
  Lean #251 / 49200908744, QPhase #539 / 49200908775).
  Stage ancestry current at inspection. Preserved the previous two
  research discussions (transformer comparison and quantum-inspired TGSC).
  Added [tensor geometry, matrix multiplication, Schanuel and RH](tensor_geometry_number_theory.md)
  and [arithmetic tensor geometry roadmap](arithmetic_tensor_geometry_roadmap.md).
  The public OpenAI math release history and external verification-report
  listings were checked on 14 December; external proofs were not
  independently built or reproduced here. Recorded ATG-01–10 as open
  research tasks, with finite rank/field/valuation/product-formula controls
  and independent proof gates. No new algorithm or experiment executed,
  no major theorem proved by the project. Next: ENG-01/02, TG-01/TGSC-01/ATG-01
  inventory and bounded RME1-06. All prior promotion gates remain intact.

- 2026-12-14: preserved the ATG research discussion and ATG-01–10 at
  e282d0e3. Added [unified non-neural mathematical intelligence](unified_mathematical_intelligence.md)
  and UNI-01–08 cross-track acceptance gates, linking existing components
  rather than proposing duplicate implementations. Recorded the five
  capability groups, verified representation selection, explicit
  non-neural learning, cumulative cost objective, capability ladder and
  matched STEM comparisons. Earlier negative DAG benchmark retained.
  At inspection of e282d0e3, discovery #94 / 49206750097, geometry #207 /
  49206750096, APEDP bridge #14 / 49206750089, Lean #252 / 49206750135 and
  QPhase #540 / 49206750099 passed; Core #672 / 49206750143 was running.
  No new algorithms or experiments executed; all UNI gates open.
  Next: current-head CI and ENG-01/02 with UNI-01/TG-01/TGSC-01/ATG-01,
  then bounded RME1-06 with UNI-03. No scientific or governance gates
  changed. Do not infer LLM superiority from documentation or CI.

- 2026-12-14: previous e282d0e3 exact-head CI all six passed (Core #672 /
  49206750143, discovery #94 / 49206750097, geometry #207 / 49206750096,
  APEDP bridge #14 / 49206750089, Lean #252 / 49206750135, QPhase #540 /
  49206750099). Retained unified documentation candidate 57346a83.
  Added scripts/audit_codebase.py, scripts/probe_package.py,
  tests/test_engineering_audit.py, .github/workflows/engineering.yml and
  [ENG characterization](engineering_characterization.md). Six local
  fixture/subprocess tests passed (Python 3.13.5, 2.171 s); complete
  package command paths tested with mocks. Direct GitHub clone failed
  DNS resolution; no actual full checkout audit, wheel/sdist build or
  NNPS installed import executed locally. New CI job collects reports;
  packaging probe statuses are informational and must be inspected.
  ENG-01/02 remain open; no production refactor, packaging fix, new
  mathematical experiment or scientific gate closure. Next: review actual
  reports, repair failures and classify shared interface boundaries.

- 2026-12-14: verified all seven ddd0fc7d workflows passed (engineering #1 /
  49208531709, core #673 / 49208531497, discovery #95 / 49208531516,
  geometric #208 / 49208531584, bridge #15 / 49208531509, Lean #253 /
  49208531539, QPhase #541 / 49208531577). Downloaded artifact 16715706272
  and verified its SHA-256; both reports identify merge revision e2363b32a.
  [Measured baseline and native repair](engineering_baseline_native_repair.md):
  736 Python files, 6260 functions, 91 >100 lines, 312 >20 AST decisions,
  197/2091 fully annotated public candidates; 36 heuristic suspicious
  dependency edges, four static nontrivial SCCs, 16 packaged-to-omitted
  import edges. Both builds and wheel install passed, 4 imports passed,
  xe failed missing installed xe.c; both archives omitted all native files.
  Added setup.py and MANIFEST.in nine-file native allowlist, actual
  sdist-to-wheel fixture installation test and expanded installed smokes
  (sx/cmx/voc_dc). Seven local tests passed in 7.800 s; the fixture uses
  dummy sources, no full NNPS local build or native repair validation.
  ENG-01/02/07 remain open. Next review exact-head CI and actual smoke
  results, audit omitted adapter dependencies, then characterize risky
  functions. No mathematical or governance gates changed.

- 2026-12-14: retrieved engineering #2 artifact 16717010194 at 807fcb1a,
  verified digest and merge revision 184430643d. Both builds contain nine
  native inputs; clean wheel install and seven of eight smokes pass,
  including actual xe/sx/cmx native initialization/load. voc_dc fails
  missing run24. Six workflows passed, Core #674 running at preparation.
  Added shared deepcoder_benchmark.py, retained run24 compatibility
  aliases, packaged only the extracted contract, and added bounded
  installed native DeepCoder semantic checks and --require-smokes gate.
  Two local tests with copied interpreter definitions passed (2.24 s),
  2000 seeded draws and RNG parity; study compatibility deselected
  locally. Seven engineering-tool tests passed (2.397 s). Full-checkout
  CI and candidate native checks not yet run. See
  [DeepCoder packaging repair](engineering_deepcoder_dependency.md).
  ENG-01/02/03/07/08 remain open; no new mathematical experiment.

- 2026-12-14: integrated saved 6d0fa3ba into PR #41 after all seven
  807fcb1a workflows passed. Engineering #3 / 49211903696 passed the
  fail-closed required gate; verified artifact 16717345925 digest and
  merge revision 7c46d03d. Both builds, clean wheel install and all
  eight smokes passed, including actual native DeepCoder boundaries.
  [Reusable helper dependency audit](engineering_helper_dependencies.md):
  15 remaining packaged-to-omitted static edges; ten existing helper
  modules have audited internal closure, predicted remaining six edges.
  Candidate adds their packaging metadata and expands the required
  gate to eleven smokes (DeepCoder features, chain primitive replay,
  bounded string synthesis). Eight local tooling controls passed in
  2.601 s; full new installed functional checks not run locally.
  Keep ENG-01/02/03/07/08 open; validate exact candidate, then address
  sequence/state-guide/archive dependencies and native cache, before
  refactoring or expanding mathematical research. No new algorithm.

- 2026-12-14: verified 6d0fa3ba engineering, bridge, discovery, geometry,
  Lean and QPhase passed; Core #675 still running. c2b96130 retained as
  next independent gate. Added dependent [native-cache candidate](engineering_native_cache.md):
  shared content-keyed standalone GCC cache, migrate ctxmix/distsearch/
  genrel without changing their C code or compiler flags; include five
  existing helpers and three additional C inputs (12 native inputs).
  Re-analysis of artifact 16717345925 predicts one omitted static edge
  after both candidates (historical run18); not yet measured. Required
  smokes expand to 14. Actual local 14/14 unittest controls passed
  (10.251 s, Python 3.13.5, GCC 14.2.0), including five real cache tests
  and real fixture sdist-wheel-install; no full NNPS candidate execution.
  Candidate is dependent on validation of c2b96130; no ENG or scientific
  gate closed. Remaining archive boundary, optional dependencies,
  actual sdist install, numerical parity, native state and API audits.

- 2026-12-14: owner requested a consolidated record of all completed and
  outstanding work. [Project status and remaining work](project_status_and_remaining_work.md)
  snapshots current PR c2b96130, native-cache candidate 2aa884b9, the
  repository-wide Phases 0–10, 15 checked and 77 unchecked research
  checklist items, seven later RME milestones and twelve deferred SEM
  milestones. Verified engineering #4 / 49213191832 job 151397470313
  actual logs: merge revision 68708712e, both builds and wheel installation
  passed, all eleven required installed checks passed; 739 Python files,
  6270 functions, 197/2094 fully annotated public candidates. Remaining
  workflows not all complete at observation. Native-cache full integration
  remains pending; archival run18 boundary and actual NNPS sdist install
  gate not yet implemented. Documentation only; no new tests/algorithms or
  research-gate closure. Preserve exact candidate and all prior criteria.

- 2026-12-14: dependent [archival boundary and sdist gate](engineering_archive_sdist.md)
  based on acd9a901; actual PR c2b96130 remains pending full-head CI.
  Implemented source-layout/results preflight for nnps.regress, explicit
  unavailable exit and cache skip, no sys.path injection; historical
  run18 dependency remains intentional, not packaged. Added independent
  sdist-derived wheel install with 15 required smokes and separate JSON
  report. Local 20/20 tests passed (12.203 s), including real archive
  wheel rebuild/fixture install, five GCC controls, three archive
  preflight tests and eleven tooling tests. Full NNPS candidate builds
  and archived replay not run locally. Preserve predecessor's own
  validation; no engineering or scientific gate closed.

- 2026-12-14: engineering #5 / 49214832713 at acd9a901 passed both
  builds, install and all 14 required smokes; eight tooling and five real
  native-cache tests, packaging fixture passed. 741 files/6279 functions,
  91 long functions, 312 >20 AST decisions. Merge revision e0a8578a.
  Core #677 still running at preparation. Dependent [ENG-04 snapshot
  extraction](engineering_fused_snapshot.md) on ef37f5a6: five actual
  SQLite tests passed (0.045 s) after correcting a JSON-depth test
  assumption. Extracted size/type/checksum/JSON/object/identity I/O checks,
  bound helper source digest; old code-version snapshots intentionally
  refused. Added seven-cut direct/resumed snapshot and invalid-object
  integration tests to geometry workflow, not executed locally. Preserve
  ef37f5a6 independent gate, no full search parity or ENG closure claimed.

- 2026-12-14: owner requested preservation of all branches required for
  stage. [Stage branch integration register](stage_branch_integration.md)
  records all 59 refs, 42 PR records, exact SHAs and ahead/behind counts
  against ef37f5a6. Only fused snapshot 66da2ecd is a forward candidate
  in the active sequence; other recent branches already contained.
  22 historical divergent refs have merged PR records at their
  exact tips; 13 require historical content disposition before promotion.
  No blind merge of old branches or restoration of rejected defaults.
  Saved as documentation-only descendant on fused-snapshot candidate;
  INT-04/05/06 remain open. No stage merge, code change or new PR.


- 2026-12-14 consolidation continuation: predecessor ef37f5a6 passed
  7/7 workflows, including actual 15/15 direct and sdist smoke results.
  Fast-forwarded existing PR #41 to 87fe32a2; geometry and discovery
  exposed stale managed checkpoint identity. c616e2d9 centralizes
  identity and reader and binds helper version in outer ledgers.
  Historical audit rechecked 22 contained refs and 22 exact merged
  PR records; retained negative study 33 evidence; recovered the
  40 mixed equality/inequality polyhedral tests using exact Z3 LRA
  rather than obsolete oracle code. See integration register.
  New tests and repair require exact-head CI; no stage merge, branch
  deletion, complete engineering gate or scientific superiority claim.


- 2026-12-14: final PR #41 candidate a0a224e passed all seven workflows.
  Core job 151561083815: 614 passed, nine skipped, four warnings, then
  9 and 33 passing test invocations. Geometry: 161 passed and three subtests;
  discovery: 654 passed, one external APEDP checkout skip. Engineering job
  151561082678: direct and sdist-derived builds/install/smokes passed.
  Archived study inputs, WASM tooling and platform-dependent numerical control
  account for Core skips. Software review and owner-authorized merge #41
  created stage 3f1655060c7150bfae8be48e5df1c9a539df6c58; candidate tree
  identical, no independent human/scientific review claimed. Post-merge
  workflow runs not yet observed. Retirement deferred by owner. INT-04/05
  bounded consolidation gates satisfied, INT-06 continuous. Single feature
  ref rdte-v-obstruction-synthesis reused, no new branch.

- ENG-01/02/08 increment: add scripts/audit_package_boundary.py and eight
  fixture tests; compare same-revision actual checkout and sdist-derived
  wheel Python source inventories with tracked sources, explicit setuptools
  declarations and static import edges; record cycles and the exact reviewed
  archive-only run18 edge. Reject new omissions, divergent wheel membership,
  missing declared sources and unmapped sources. Eight local unittest tests
  and syntax compilation passed; actual repository/CI results pending.
  Graph analysis is static and not proof of dynamic runtime closure, native
  ABI, cross-platform installation, full public API, or scientific acceptance.
  ENG-01/02/08 remain open; no new mathematics or deployment authorization.


- 2026-12-14: PR #43 head 5762222c engineering workflow 49277003331
  passed (job 151609649817; tested merge revision 9e867381bbd993aedf9c48543eaa7cf8dbbc1ca0).
  Actual direct and sdist-derived Python wheel inventories matched: 249
  packaged source files, zero missing declared or unmapped sources, zero
  unreviewed omitted edges, exact archive-only regress.py -> run18.py edge.
  Four static cycles remain: api/rdte, computational_dag/reasoning_graph,
  continuation/retention_plan, constraint_preservation/polyhedral_equivalence.
  Dynamic reachability, API classification, platform and native review remain
  open. Owner requested GSMA-X documentation; added GSMA-01–10, linked to
  existing RME/TG/RD/UNI/CMP gates. No new algorithm or benchmark; 17 checked,
  85 open checklist items. Existing feature branch and PR #43 reused;
  documentation-only update, no stage merge or new branch.


- 2026-12-14: PR #43 head fe026377 passed applicable engineering workflow
  49278502660, job 151614885106. 249 packaged Python source files, exact
  archive-only edge, zero unreviewed omissions or wheel differences, four
  static cycles. These are deferred-import relationships, not established
  import-time failures. ENG-01/04/08: extract the shared bounded rational
  kernel from reasoning_graph into _rational_kernel.py, preserving helper
  source bodies, constants and legacy aliases. computational_dag now imports
  the kernel, graph imports DAG verifier without reverse dependency. Added
  frozen receipt, pin, exact budget and alias assertions to existing discovery
  test file. Expected pin independently calculated from canonical fixture JSON;
  work counts derived from existing charge rules. Full regression and package
  boundary CI pending; no local full-checkout test claim. Three other cycles
  remain to investigate; expected removal of one cycle awaits actual audit.
  No changes to scientific gates, no new branch or PR. RME1-06 and GSMA
  implementation remain open.


- 2026-12-14: at 7d24c7b3 engineering 49281453990 and discovery
  49281454003 passed. 250 packaged sources, three static cycles (DAG/graph
  removed), no missing/unreviewed edges or wheel differences. Discovery
  655 passed/1 external APEDP skip/691 warnings, all isolation.py os.fork
  in a multithreaded process. Geometry 49281454059 and bridge passed;
  Core still running at preparation. GOV-09/ENG-08 first mitigation:
  require Linux /proc/self/task to contain only the calling native task
  immediately before legacy fork; refuse unsupported/unverifiable states.
  Preserve existing resource limits and callback contract for trusted
  single-threaded callers. Set native library thread caps in Discovery CI
  before imports (not warning suppression). Actual isolated local unittest
  controls 3/3 passed in 0.359s, Python 3.13.5, GCC pthread fixture:
  native thread invisible to threading.active_count rejected before fork,
  callback works after join; unavailable/malformed task inventory and
  Python thread rejected. Full-repository CI pending. This snapshot cannot
  prevent concurrent native thread creation; callers must enforce that
  contract. Fresh-process registered structured worker, callback migration,
  full resource/isolation tests and affected caller inventory remain open.
  No arbitrary pickle or untrusted-code sandbox claim. Single feature ref;
  no new PR or branch. No math experiment or formal gate closure.


- 2026-12-14: guard head d03b5499 Discovery 49283232282 failed (631
  passed, 21 failed, 3 errors, one external APEDP skip); many previously
  accepted calls return UNSUPPORTED in native-threaded parent processes.
  Engineering, geometry and bridge passed. No warning suppression or
  weakening of native-task guard. Implemented bounded repair candidate:
  fixed python -I worker via os.posix_spawn with new session, finite JSON
  request and bounded datagram response, pre-import CPU/address-space
  limits, wait4 metrics, process-group cleanup. Built-in data-only proposal
  and verification operations use it only after legacy guard abstains;
  preserve original algorithms, frozen library order, reserved inputs
  without final labels, verifier and one-use grader. Arbitrary callbacks,
  registry and external memory remain unsupported in threaded context.
  Legacy resource tests run unmodified in a separate interpreter to honor
  their documented contract, with distinct JUnit artifact; new integration
  controls exercise threaded discover/replay and label-free request.
  No local full repository test or performance claim; full CI required.
  GOV-09 and ENG-08 remain open; no new branches, no scientific gate closure.

  Additional local transport fixture validation (Linux Python 3.13.5):
  actual entry and transport files compiled and their Git blobs matched
  6404fddea616075bc52bccb9fb5d767c723316a7 and
  6285a8ef3f0c523dcb9a7418cf24e5f2b7a458a2. In a threaded parent with
  os.fork patched to reject calls, eight controls passed: successful JSON
  round trip with distinct session/worker PID and wait4 metrics, output
  limit, deadline, CPU limit, memory limit, worker exception, NaN and
  unknown operation. A stub dispatcher was used, not scientific fitting.
  Added equivalent engineering CI fixture; actual integrated discovery
  and replay controls still pending. All five predecessor workflows now
  terminal: four passed and Discovery failed. Do not mark the repair green
  until exact-head CI and performance evidence are checked.


- 2026-12-14: 8ad1cc3f Discovery run 49285275629 job 151638198536:
  legacy 9 passed (1.78s), main 648 passed/1 external APEDP skip (193.42s),
  no fork warnings reported. All 21 failures and 3 fixture errors recovered
  at test scope. Sparse/portfolio/paired validation passed (18/18 portfolio,
  combined 13/16 paired). Following examples/blind replay/scorecard step
  exited 1 without a printed failure reason. Source inspection identifies
  a deterministic scorecard evidence defect: required isolation_resources
  keys moved to legacy-resource-regressions.xml but CLI consumes only
  discovery-regressions.xml. Combine both reports with globally blocked
  failures/skips, reject duplicate/empty reports and emit failing gate names.
  Add split-report and fail-closed regression fixtures; retain all thresholds
  and tests. Full CI pending; do not infer other benchmark failures absent
  diagnostics. Main-suite time increased from 69.07s at 7d24c7b3 to 193.42s
  (different test mix/environment; not matched worker overhead). Four other
  workflows succeeded. GOV-09 and ENG-08 remain open, no new branch or PR.


### Confirmed scorecard artifact and local evidence (14 December 2026)

Downloaded original Discovery artifact 16749244092 from run 49285275629.
The saved scorecard failed only Safety because the two required legacy
resource keys were absent from the single JUnit input, not because a safety
test or blind trial failed. Both cold and warm arms validated 9/10, gplearn
4/10, all 18 accepted SCIENTIA-X certificates replayed, and independent
synthetic split coverage was 91.6015625% (4096 rows). All other scorecard
gates passed. Original artifact retained unchanged.

Executed the revised report aggregation function locally on both actual
JUnit files: 658 records, 0 failures, 1 skip, no aggregate errors; all
mandatory keys present. Tested cross-report failed, error, skipped and
aggregate-error variants and rejection of empty lists, duplicate paths
and empty reports. This validates the aggregation logic on actual evidence,
not a rerun of the full workflow or an independent scientific benchmark.
The CLI and complete scorecard test suite still require exact-head CI.


### Matched historical timing analysis — 14 December 2026

Downloaded actual artifacts 16748688802 (7d24c7b3, run 49281454003) and
16749244092 (8ad1cc3f, run 49285275629). Matching full testcase identities
across the original report and the split successor reports gives 656 common
records, two new and zero removed. Sum of common testcase durations is
63.730s vs 187.083s (+123.353s). Three suites account for 88.04% of the net
increase: representation evolution +55.559s, VTX alternatives +43.027s,
self-improvement +10.016s; composition +6.686s. This is a historical
comparison, not a causal or controlled worker-startup measurement.

Added compare_discovery_junit.py; actual artifacts and five negative controls
passed locally. Expected Git blob 4f77d471994000db715c3506f58503ef44622b59.
Added matched worker benchmark on exact RDTE and numerical development-only
science tasks: same structured proposal/verification requests, alternate
legacy/fresh order, capture per-run wall/CPU/peak RSS, require exact receipt
agreement and independent development predictions/reference proof. The
legacy native-task guard remains enforced; if unavailable, explicitly report
no paired baseline. No performance threshold, pooling or weakening of
isolation. Full scientific benchmark has not yet been executed. Add the
profile artifact to Discovery CI and parser regression tests to engineering.
GOV-09 and ENG-08 remain open, no new mathematical acceptance gates closed.


### Continuation/retention dependency separation — 14 December 2026

All five workflows at 6f377a14 succeeded. Advanced the sole feature ref to
756632e6 for the matched worker benchmark; its CI remains running. Prepared
this dependent ENG-01/04 candidate without advancing the running head.
Extract only source identities into _retention_identity.py: domain-separated
continuation identity binds its source and helper; plan identity binds both
consumers and helper. Keep retention_plan.planner_id as the same public alias.
Remove continuation's reverse import; the existing planner -> continuation
key and checkpoint functions remain. No search/DP, resource, SQLite or
fit semantics changes. Old source-bound checkpoints and plans deliberately
reject; regenerate/restart instead of relabelling or rewriting old hashes.
This includes older scan checkpoints, as on previous source revisions.
Five actual local unittest controls passed (0.016s, Python 3.13.5): stable
identities, planner-only edit, continuation edit, helper edit, missing source.
Exact helper and local-test blob hashes: 1ba61638afc490658571a590ae979437c87cf928
and ab78d7b9f4d57d1058ec9b57996ae27825f7c2b5. Added real catalog/SQLite
integration tests for legacy-style identity rejection and resumed cost parity;
full repo CI not run locally. Source hashes are drift detectors for trusted
local storage, not authenticated tamper resistance. Expect three static cycles
to become two; actual installed artifact audit must confirm. Benchmark and
GOV-09/ENG-08 remain open, no new branch or PR, no acceptance checkbox closed.


### Matched worker baseline and targeted import-cost remediation — 14 December 2026

Exact head 756632e6 Discovery 49347808671 passed; 654 main + 9 legacy tests,
one external APEDP skip. Downloaded actual artifact 16786314497. All 40
matched worker requests succeeded (five per operation/arm); all receipt
digests matched within each of four operations. Median wall/CPU in us and
max peak RSS in KiB, legacy vs fresh:

| Request | Legacy wall | Fresh wall | Legacy CPU | Fresh CPU | Legacy RSS | Fresh RSS |
|---|---:|---:|---:|---:|---:|---:|
| RDTE propose | 5142 | 159956 | 4109 | 159043 | 25172 | 44432 |
| RDTE verify | 4668 | 154432 | 3568 | 153757 | 25424 | 44432 |
| Science propose | 56269 | 202644 | 55133 | 201800 | 40544 | 52016 |
| Science verify | 61280 | 203890 | 60327 | 203231 | 41616 | 52016 |

Additional median whole-request cost 142.61–154.814 ms, not isolated import
time. Engineering artifact 16785604970 inventory 758 files, 6365 functions,
zero parse errors; actual packaged sources 253, three static cycles and no
unreviewed omitted edges or wheel differences. Static top-level prefix
reachability from package init/API finds 52 local modules, with eager NumPy
imports in _scientific, _ranking and _composition. This is a static estimate,
not proof of dynamic reachability. Candidate defers NumPy in numerical
function bodies, and science.compose becomes a same-signature lazy delegate
(keeps the existing monkeypatch seam). No numerical algorithm changes,
worker pooling, resource-bound relaxation or evidence reuse. Add fresh
interpreter regression refusing numerical imports while real exact RDTE
proposal/verification runs, then enable imports and test numerical fitting.
The benchmark explicitly preloads NumPy in the legacy parent to match the
original environment. Exact-head test and benchmark are still unexecuted;
no speedup claimed. Prepared as child of 64b2a8a0, not a new branch or PR;
validate the retention refactor and predecessor first. Remaining work:
measure optimized fresh cost, numerical startup, callback migration,
containment and independent scientific evidence. GOV-09 and ENG-08 open.


### Deferred-import validation and API/RDTE boundary — 14 December 2026

All five workflows at 64b2a8a0 succeeded, including checkpoint regression.
At 46627d56 Discovery run 49353071850 (artifact 16791857721) passed:
655 main + 9 legacy tests, one external APEDP skip, all ten scorecard gates,
including exact RDTE dispatch with numerical imports blocked. Compared
actual worker profiles in artifacts 16786314497 and 16791857721: all four
request and receipt digests identical across revisions; 40/40 executions
in each profile succeeded. Fresh-process median wall microseconds:
RDTE proposal 159956 -> 109937 (-31.270%), verification 154432 -> 111755
(-27.635%); science proposal 202644 -> 203824 (+0.582%), verification
203890 -> 204572 (+0.334%). Fresh RDTE CPU medians fell from 159043 to
109344 and 153757 to 111235 us. Peak reported RSS remains approximately
44 MiB for exact work and 51 MiB for numerical work; no memory improvement
claim. Separate CI runners, five repetitions per arm, no general speedup
or causal import-only estimate. Legacy exact requests remain faster;
numerical overhead, callbacks and external containment remain open.

Prepared dependent ENG-01/04 candidate: move exact RDTE source prefix
unchanged to _rdte_core.py; rdte.py reexports every existing defined solver
function/class and retains remember/learn_sequence bodies unchanged. API
imports the core directly. Retain prior facade imports for compatibility.
No mathematical algorithm, proof-admission, resource, memory schema or
certificate schema change. Function defining module changes; private
monkeypatching and introspection may need adaptation. Default-branch code
search found no such caller, not an exhaustive external API audit.
Added facade alias and modified-proof admission negative control with
recomputed digest plus valid positive admission; existing generation and
holdout tests retained. All 20 solver definitions are copied unchanged;
full runtime/installed audit pending. Expected two cycles to become one,
not yet validated. No new branches or PRs; no formal gate closure.


### RME1-06 bounded direct-DAG objective increment (14 December 2026)

RDTE separation at 0e1ae8b2 passed all five applicable workflows. Actual
engineering audit: 255 packaged Python sources, one remaining static cycle
(UMSD constraint/polyhedral), zero missing or unreviewed edges. Do not
block independent mathematical increments on that unrelated remediation.
New dag_rewrite.py ranks complete compiled candidates by unique arithmetic
instructions, then serialized program size and deterministic expression
order. Mandatory expanded CSE and every global fixed Horner order are
included. Bounded best-first search factors variable-bearing groups and
structurally common factors at arbitrary expression subtrees. Baseline
winner and final winner receive exact DAG replay under a shared work cap;
work failure returns no selected program. State/candidate caps report
truncation, never global optimality. New discovery regressions test
non-regression against fixed/expanded costs, deterministic replay, false
identity rejection, bounded work and zero/constant cases. This is a
conventional bounded rewrite-search pilot, not full equality saturation,
operator invention or an independent scientific result. Local full checkout
unavailable; CI pending. Remaining: matched adaptive-tree baseline, stronger
factorization/rewrite competitors, actual whole-cost measurements, frozen
independent families and separate verification. RME1-06 remains open.


### Paired research and engineering continuation — 14 December 2026

Owner requested every continuation advance both research implementation and
engineering/limitation remediation. RME1-06 first bounded DAG rewrite
increment is on the sole feature ref at 2b0829c1; its CI is active. The
predecessor 0e1ae8b2 passed all five applicable workflows; installed audit
reported 255 packaged files, one remaining static cycle, zero omissions.
Prepared a dependent engineering candidate extracting exact LinearConstraint,
LinearConstraintSet and shared input error/helpers into _linear_constraints.
Original type definitions and validation bodies unchanged, both public
modules import the same types, original compatibility exports retained.
STRUCT-009 remains the authoritative referee; no proof, budget or verdict
changes. Added identity and positive/negative wrapper/direct parity control.
Defining module of these classes changes; introspection or serializers using
module names may require adaptation; no external compatibility claim. Full
CI and installed dependency audit pending. Expected last static cycle removal
is not yet validated. No new branch or PR, no research gate closed. Future
increments pair bounded research work with pertinent engineering remediation
rather than gating unrelated research on every outstanding limitation.


### Paired RME1-06 factorization baseline and UMSD boundary increment

The first rewrite optimizer's main discovery regression step passed on
2b0829c1; downstream workflow validation is still in progress at preparation.
Address a research limitation: variable extraction alone misses direct
separable factors. Enumerate disjoint variable bipartitions (at most seven
for dimension four), require complete Cartesian support and exact rational
rank-one cross-products. The factors multiply back to the polynomial.
Include these conventional candidates after expanded/fixed Horner CSE
and before bounded rewrites; report a separate cumulative factor baseline
cost and factor work, and replay the best factor candidate if selected.
Reject factors outside the existing canonical leaf encoding. No learned
operator or general factorization claim. Local isolated exact-source test
passed 100 rational product cases, 100 coefficient-mutation controls,
100 missing-support controls and budget exhaustion. Actual factor module
blob expected ef523479edf0210c3c9533d825a29e46785583be. Integration tests
retain the factor baseline, require three operations on the constructed
four-variable product, and replay the selected DAG. Full integration and
performance comparison remain pending.

Engineering counterpart: dependent UMSD shared constraint type extraction
b2127897 prepared previously; source bodies and direct/wrapper verdict
controls retained. Removed stale comment about the old reverse import.
This commit builds directly on that candidate; no new branch or PR.
No acceptance checkbox closed. Stronger independent factorization and
rewrite baselines, matched adaptive Horner, acquisition/replay/evaluation
CPU and wall-time measurements, and independent frozen families remain open.


### RME1-06 matched five-arm benchmark prepared

Add scripts/bench_dag_rewrite.py: exact original 60 development polynomials
plus eight constructed separable products. Five arms (expanded CSE, fixed
Horner+CSE, fixed plus separable factorization, adaptive tree+CSE, direct
DAG rewrite) independently acquire under the same 100000 counted-work cap.
All accepted programs replay before timing and must agree with direct
rational evaluation at the same 16 points, four repetitions. Rotate arm
order; record per-case status/work, acquisition and evaluation CPU/wall
nanoseconds, Python allocation peak and serialized storage. Retain all
abstentions and compare aggregate arithmetic costs only on common completed
cases. Python allocation peaks are not RSS; tracemalloc affects timings.
No fixed success or speedup threshold. No full benchmark executed yet;
CI artifact required. Still need external independent checker, stronger
factorization/rewrite competitors, frozen families and commensurate
break-even analysis. No acceptance gate closure.


### Paired GSMA structural retrieval and static boundary enforcement

At 2b0829c1 all five applicable workflows passed. Advanced the sole feature
ref to e4768cf5 (UMSD shared types, separable factors, five-arm DAG benchmark).
Its exact-head CI is running; inspect all five results and actual benchmark
artifact before promoting this dependent candidate.

GSMA-02/03/07 first bounded structural pilot: gsma_index.py indexes an
already-authorized in-memory snapshot by caller-declared signature/tag.
No all-pairs matrix; deterministic overlap ranking, top-k optional roots,
mandatory transitive dependencies across signatures, reject duplicates,
missing dependencies and cycles. Explicit build/query counted budgets;
no partial closure on exhaustion. A query result is scheduling evidence
only, no mathematical proof or permanent exclusion. Snapshot hash binds
metadata bytes, not mathematical content, provenance or access authority.
Bounds: 4096 objects, 32 tags/deps each, 64 optional roots; dependency
closure can exceed k. Sorting, serialization, Python allocations and OS
resources are not fully metered. No persistence, neural attention, learned
scores or integration with actual PCRG/DAG execution yet.

Actual local tests using exact module in an isolated minimal package:
5 tests passed (100 seeded exhaustive overlap-ranking comparisons,
mandatory cross-signature transitive dependencies, deterministic order,
missing/cyclic/duplicate inputs, budget refusal, sparse postings).
1002-object rare-tag fixture: build 3006 counted units, query 6 units,
one optional root and 1000 unselected objects; no runtime comparison or
universal recall claim. Dense matching and index amortization remain open.
This is a pilot, not closure of GSMA-01/02/03/07.

Engineering: iterative Kosaraju replaces repeated reachability
intersections; graph traversal O(V+E) excluding deterministic output sort.
Preserves nontrivial SCC semantics (single-vertex self edges not reported).
3 local tests passed: 250 random graphs against exhaustive reachability
including reversed inputs, 20000-node acyclic and cyclic graphs, boundary
and self-edge cases. Added opt-in packaged static acyclic gate and CI
invocation, after expected removal of last UMSD cycle. Full audit and
installed package checks pending; do not promote if predecessor failed.
Static analysis does not prove dynamic runtime import closure.
Exact local source and test blobs: GSMA 68348a972b8d1fa06fc4aa2cf5c3ec2da3d74f02,
GSMA tests dacbd68d0bdf8ca2f1d1536441cb833b52c45db9;
SCC 7a823002cadc35d3e9ef8bb2824ba8380088a6a8,
SCC tests e199d64f41c103b261000b496fb84110bfa828a3.
No new branch/PR, no closed research acceptance checkbox.


### Matched DAG evidence and paired bounded scheduling increment — 14 December 2026

At e4768cf5 Discovery run 49362741943 passed 663 main and 9 legacy tests,
one external APEDP skip. Downloaded actual artifact 16796870004 and
examined dag-rewrite-profile.json: all five arms completed all 68 cases,
4352 exact rational evaluation checks per arm. Aggregate arithmetic counts:
expanded 1404, fixed Horner 1023, adaptive tree 1036, separable 1007,
direct rewrite 981. Direct vs separable 20 wins/48 ties/0 losses, 26 fewer
operations (2.582%); eight constructed separable products tied 54 each.
Direct vs separable acquisition wall ns 3944969635 vs 1020369400;
evaluation wall ns 185599555 vs 193492541; counted acquisition work
150278 vs 50797; storage bytes 22796 vs 23333; peak traced Python
acquisition bytes 207559 vs 57476. Higher discovery cost overwhelms
the small evaluation saving on this workload. Instrumented single CI
experiment, not RSS, independent data, or universal break-even estimate.
Engineering and Geometry/bridge passed; Core still active at preparation.

RME1-06 response: permit explicit zero rewrite states/candidates to
select the already verified baseline portfolio, retain exact replay
and total-work refusal. When the best item is still the identical
previously checked factor-baseline item, reuse its already charged proof
instead of repeating replay (report verification_reused, final_replay_work).
No adaptive horizon policy or guarantee of lower elapsed time. Extend
benchmark from five to seven arms with baseline-only and limited
(4 states/12 proposals) alongside existing full (16/48) search.
Add zero-cap, bounded-search and insufficient-work controls. Full
integration and seven-arm measurements pending; no new speed claim.

GSMA-08/ENG-08 bounded verified-DAG adapter: derive structural signatures,
operation/variable-support tags and mandatory operand edges from a copied
pinned DAG only after exact replay of caller-provided expression. Select
internal roots and transitive prerequisites using the existing index.
Bind program/claim pins, root, optional cap and all declared budgets in a
deterministic receipt. Recompute the entire receipt against externally
supplied inputs to reject alterations; no selection on proof or budget
failure. Selection remains scheduling metadata, not execution, proof,
pruning or authorization. Separate verification, adapter/index and query
work; failed index construction does not report its exact consumed build
work. No OS limits, authenticated provenance or independent proof kernel.
Four actual local integration tests passed (0.07s) using exact existing
DAG/kernel/index sources (Git blobs e087318897faab8fdd97004576f119a892b92074,
4dad595dc073a130ccb53785a7a10730ec65f53e,
68348a972b8d1fa06fc4aa2cf5c3ec2da3d74f02).
New adapter and test expected blobs a58674ed8c7b2ac944b32df43a9dd5ab9b309f91
and 341d78d017e37cf000eaac5899afa8783e80b213. Covered internal/output
closure, repeated operands, tampered receipts/query/limits, wrong claim
and separate budget refusals. Minimal local package, not full checkout.
Prepared child of b6e59324; preserve active CI and one feature ref.
All formal acceptance gates remain open.


### Seven-arm evidence and bounded GSMA execution — 14 December 2026

All five workflows at 0ce94965 passed. Discovery 49365639613 job
151924430751: 673 main + 9 legacy tests, one external APEDP skip.
Engineering 49365639646 passed new acyclic gate, 260 packaged sources,
zero static cycles, missing or unreviewed edges or wheel differences.
Downloaded actual Discovery artifact 16798232014, seven-arm profile:
all 68 cases per arm, 4352 exact rational evaluation checks per arm.

| Arm | Arithmetic operations | Acquisition wall ns | Acquisition work |
|---|---:|---:|---:|
| Expanded CSE | 1404 | 168523899 | 11086 |
| Fixed Horner CSE | 1023 | 666127789 | 48810 |
| Separable CSE | 1007 | 683670592 | 50797 |
| Adaptive tree CSE | 1036 | 1287167266 | 101313 |
| Baseline-only DAG | 1007 | 849610328 | 51228 |
| Limited DAG rewrite | 1007 | 911487632 | 57858 |
| Extended DAG rewrite | 981 | 2568430809 | 147076 |

Limited search vs separable 0 wins/68 ties/0 losses; extended 20/48/0.
Extended vs separable evaluation wall ns 143957144 vs 148482912.
Retain negative limited-search result; do not make it the default.
Neither count reductions nor cross-run acquisition changes establish
whole-workload superiority. Instrumented development-only results.
RME1-06 remains open, including stronger independent competitors and
frozen evaluation. No horizon-policy learning from these test results.

Research: gsma_execution.py evaluates requested roots and their verified
transitive operand closure in topological order, with exact bounded rational
coordinates and numerator/denominator bits and instruction work caps.
Recompute the selection receipt from externally supplied inputs before
execution; bind point and selection hashes; no partial values on refusal.
For x*y+x*z at (2,3,5), internal root returns 6 using 3/6 instructions,
two selected roots return 6 and 10 using 5/6 instructions, and whole
output returns 16 using all 6 instructions. These are visited-instruction
counts only. Every call also repeats full proof/index/query replay
(e.g. 35 verification, 20 adapter, 46 index, 21 query units for internal
root); units are heterogeneous, so no whole-request speedup or pruning
claim. Internal values are not whole-claim outputs or new proof certificates.
No persistence, arbitrary execution, or OS containment.

Engineering: WorkLimit reports used and limit, excludes refused charge;
failed index construction records exact consumed counted build work
separately from adapter work (previously omitted). Structural bounds and
all prior guard behavior retained. Local isolated pytest 13 passed in
0.27s, including nine prior tests and four new tests with 100 exact
rational point evaluations, receipt/claim refusal, canonical point and
coefficient bounds, work refusal, and every insufficient index budget
in the six-instruction fixture. Exact tested production blobs expected:
gsma_index 93207728bb8a867a272d0cc05a547a721bfbd534;
gsma_dag be5c71e2a21906377c021da04e352bc0c0f50ef3;
gsma_execution e5b48eaf3d9b087e33c5888c6360c0cecede624d;
new tests 2f275dbc479978f3ffe8b42dc4589d0fd5aefefe.
Existing kernel/compiler and prior tests match the active source blobs.
Full repository CI pending. No new branch/PR and no acceptance gate closed.
Next: amortized multi-root/batch verification with explicit costs,
geometric signals and matched exhaustive/conventional selection controls.


### Paired GSMA batch execution and atomic resource enforcement — 14 December 2026

All five workflows at 0d87310c passed (Engineering 49371296368,
bridge 49371296697, Discovery 49371296461, Core 49371296444,
Geometry 49371296379). Advance research and engineering together.

Implement evaluate_batch in gsma_execution.py, sharing the unchanged
point arithmetic with evaluate_selection. Each invocation copies stable
caller-authorized inputs, recomputes exact proof and selection receipt
once, then evaluates up to 64 canonical rational points in order using
fresh per-point value maps and a single cumulative instruction budget
(max 65536). Coefficient bound stays 4096 bits maximum. Explicit canonical
rows-list byte ceiling (max 1048576; excludes fixed metadata envelope),
ordered coordinate hash, and no partial rows even after late failure.
No persistent trust token, cross-call cache, weakened proof or pruning.
Separate proof/index/query/evaluation units; not complete OS accounting.

Actual local minimal package used exact active source hashes (kernel,
compiler, index, DAG, execution); 17 tests passed in 0.41s. New tests
include 64-point single/batch parity and one replay instrumentation,
reordered batch commitment, every insufficient cumulative budget for
two points, late coefficient/output-byte failure, receipt/claim refusal,
three selection budget refusals, malformed input before replay, repeated
points and whole output. Modified execution blob expected
5bfe734424c1889ccfac1278981fcbae7e2e7288, tests
f9754789395fa5ec77209a25a12f5bf058f0ba06.
Local six-instruction fixture, 64 points, 12 alternating repetitions
per arm (Python 3.13.5): median wall ns singles 66610512, batch 3510698.5;
CPU ns 66615357 vs 3512274. Exact values identical, 320 evaluation
instructions both, canonical rows payload 3909 bytes. Per replay
verification 35, adapter 20, index 46, query 26; singles incur 64
replays, batch one. This is measured in-process small-fixture
amortization, not universal speedup or independent scientific result.
Initial common receipt generated outside both timed arms. New CI
benchmark covers 1/4/16/64 points, reports actual work/time samples and
checks direct rational arithmetic; not yet executed in full checkout.
Remaining: actual CI profile, larger diverse graphs, independent proof,
geometric ranking, bounded multi-query reuse and OS-level containment.
No acceptance gate closed.


### Batch CI evidence and paired coefficient-flattening rank certificates

Discovery run 49375255329 at bec5dc41 passed 681 main + 9 legacy tests,
one external APEDP skip. Downloaded actual artifact 16802485440.
Twelve alternating samples per arm; median wall ns singles/batch:
1 point 296921.5/296741.5, 4 points 1166110/338914.5,
16 points 4763227.5/509293, 64 points 19432304.5/1176014.5.
64-point speedup 16.5239x, identical results and 320 instruction visits.
Each replay charges 35 verification, 20 adapter, 46 index, 26 query
units; 64 vs one replay. Same constructed six-instruction DAG, initial
common receipt outside both timed arms. No independent workload or
general speedup claim. Engineering, Geometry and bridge green; Core
still active at preparation.

Research GSMA-04/TG-04: gsma_rank.py constructs an exact rational
coefficient matrix across a canonical nonempty variable bipartition,
bounded to 2–4 variables and 16 rows/columns. Exact pivot search proposes
a rank-r minor and its inverse. Verification checks B*inverse=I
(rank lower bound) and A=A[:,J]*inverse*A[I,:] (rank upper bound).
Only the conjunction establishes exact matrix rank. A polynomial
flattening rank is not tensor rank/border rank or a computation lower
bound in general. Rank one identifies a separability signal for this
partition; rank above one rules out a single separated product in this
scope, not arbitrary decomposition. No automatic pruning or scheduling
policy yet; existing separability/DAG and proof algorithms unchanged.

Engineering counterpart: distinct certificate checker uses matrix
products and full reconstruction, not the producer's elimination.
Bind canonical input polynomial, dimension and mask; refuse forged
inverse, incorrect rank or changed claim even with recomputed input
hash. Check exact typed indices, witness shape and bounded arithmetic.
Shared counted producer/checker budget and 4096-bit intermediate ceiling;
unencodable rational witnesses, excessive shape and exhausted budgets
return UNRESOLVED. Count model is not comprehensive CPU/OS accounting.
Trusted stable caller inputs required; shared Python rational kernel is
not an independently implemented formal proof system.

Actual local minimal-package pytest: four tests passed in 0.44s,
100 constructed rational matrices of known ranks 1–4, six fixed cases,
forged witness and changed claim controls, all insufficient producer
and verifier budgets on a 2x2 fixture, and four-variable partition
contrast. Local exact kernel blob e087318897faab8fdd97004576f119a892b92074;
new production blob expected 9b5273ee3a1406e0e64088c97df546df73dc2233
and tests 7f81f8c89ffe79f50b7f8326ea6251987200e6ed. Full CI pending.
Next: connect certified ranks to bounded candidate ordering and compare
against cheaper rank-one/support heuristics and stronger conventional
factorization, charging the certificate acquisition/replay cost.
No new branch/PR, no closed research acceptance gate.


### Paired certified rank-informed DAG representation and work accounting

All five exact-head workflows at 44a2ec8f succeeded (Engineering
49377345668, bridge 49377345713, Geometry 49377345813, Discovery
49377345642, Core 49377345686). GSMA-04 first certified rank pilot is
validated, not full tensor-aware attention.

New experimental gsma_rank_dag.py: order variable bipartitions by cheap
support balance, obtain exact certified flattening ranks under a shared
counted budget, order proposed factorizations by r*(m+n) footprint
estimate, reconstruct A=C*(B inverse R) as a sum of products across
disjoint variables, compile and compare actual unique arithmetic DAG
cost, then replay the selected DAG against original polynomial. Expanded
CSE is always a candidate. Untried cuts explicitly deferred; unresolved
rank or bounded-language encoding not treated as false or pruned.
Separate cap on certificate attempts and compiled candidates. Failure
of required final verification emits no selected program. No claim
rank is a lower bound for arbitrary arithmetic or actual runtime.
Engineering fix: charge previously uncharged rational division in
pivot elimination. Shared budget across rank acquisition/checking,
support, proposal, compilation and final replay; no OS bound.
Actual local minimal package pytest: seven tests passed in 0.42s
(4 existing rank tests and 3 new rank-DAG tests), including 30 constructed
rank-at-most-two rational matrices, 7-cut factor fixture, zero/constant/
monomial, exact replay and wrong-claim rejection, deterministic ranking,
deferred cuts, cumulative budget and malformed limits. Exact local kernel
and DAG blobs e087318897faab8fdd97004576f119a892b92074 and
4dad595dc073a130ccb53785a7a10730ec65f53e; changed rank blob
4dc861dd52e6626d9c674ad3da2b96363344109a; new implementation and tests
8d93c4c8e5f8d250f51fd2316ef6d0a4e4c798c7 and
62c4888ddf2630e1133ccdbccd1abceb4eef2965.

Actual local comparison using exact 68 polynomial inputs and recorded
arithmetic costs in prior seven-arm CI artifact 16798232014:
all 68 exact selected DAGs independently replayed; rank-informed 1201
operations vs expanded 1404, fixed Horner 1023, separable 1007, extended
rewrite 981. Rank-informed vs separable 1 win/9 ties/58 losses, vs fixed
8/2/58, vs extended 0/9/59. Total counted work 130170, selected rank-cut
candidate in 65 cases (includes ties with expanded by storage/pin).
Against separable the aggregate cost is 19.27% worse. Retain the negative
result: do not make rank-informed search the default. Same-input
arithmetic comparison only, not matched wall-time comparison. Prior
development cases do not establish independent generalization.
Extend CI benchmark with an eighth rank-informed arm under identical
cap and exact-point checks; full integrated timing and CI pending.
Need stronger conventional low-rank decomposition/optimization
comparators, diverse higher-rank families, and independent verification.
No research acceptance gate closed, no new branch or PR.


### Paired basis-orientation research and verified optional portfolio

At preparation active head 14e31eee integrates certified rank-informed
DAG search and metered pivot divisions; its CI is active. The preceding
44a2ec8f rank-certificate pilot had all five applicable workflows green.
Retain the negative prior rank-vs-separable comparison.

Research: add row-basis orientation (C B^-1)R alongside the original
column-basis C(B^-1 R), same exact certificate, grammar and final replay.
The alternative basis changes arithmetic sharing, not mathematical rank.
On the same 68 prior development polynomials from artifact 16798232014,
actual isolated local comparison completed and replayed all 68 per arm:
column 1201 operations / 130170 counted work; row 1212 / 133426;
optional two-basis portfolio starting from expanded CSE 1170 / 271555
(excludes expanded baseline compilation, includes baseline replay).
Row vs column 20 wins/22 ties/26 losses. Two-basis portfolio vs recorded
separable CSE (1007 operations): 3 wins/7 ties/58 losses. This is still
inferior; do not make either rank method default. Same-input arithmetic
comparison, not matched wall time or independent generalization.

Engineering: new optimize_rank_portfolio accepts caller-supplied pinned
baseline, copies and verifies it against canonical polynomial before
optional trials. Baseline failure exposes no program or trials. Total
counted work includes baseline replay and both optional rank trials;
cap is split deterministically, zero disables trials, unused trial
allowance not redistributed. Retain the verified baseline if optional
trials abstain or do not improve lexicographic arithmetic/storage/pin
score. No assertion of lower total cost; baseline acquisition is external
and must be counted by caller. No persistent trust or OS bounds.
Add row and optional portfolio arms to CI benchmark, ten arms total.
Portfolio benchmark charges prior conventional separable acquisition,
mandatory replay and optional rank attempts in the SAME 100000-unit cap.
Full integrated timings pending. No new default policy.

Actual local minimal package pytest 11 passed in 0.71s, using exact
active kernel/compiler/rank/rank-DAG sources. New four tests cover 40
rank-at-most-two rational matrices in both orientations, exact proof
replay, stronger baseline non-regression, 40 optional budget caps,
baseline budget refusal and forged/false baseline rejection before
optional search. Exact locally tested Git blob IDs:
gsma_rank_dag 268226cf5509dfb353e81d5f90a9fe57c7974b70;
gsma_rank_portfolio 43e0682d0f44568ae32a91a1674c725c3b523b87;
tests ac0975920ecdc4bc1b5208482280d3746d356682.
Full checkout/CI and actual conventional-baseline portfolio timing
pending. Unused budget reallocation, stronger low-rank and rewrite
competitors, general tensor semantics, independent proof and external
frozen families remain open. No new branch/PR, no closed acceptance gate.


### RME1-07 first typed operator transfer and paired proof/resource safeguards

All five workflows at 14e31eee passed. Retrieved actual eight-arm
Discovery artifact 16803458869 (run 49381288644): all eight arms
completed all 68 cases and 4352 exact evaluations per arm. Rank-informed
1201 operations, 839404892 acquisition wall ns, 164279013 evaluation wall
ns, 130170 counted work, 26401 serialized program bytes; separable CSE
1007, 646337132 ns, 141083946 ns, 50797 work, 23333 bytes respectively.
Rank vs separable 1 win/9 ties/58 losses. Retain the negative result.
Advanced sole feature ref to dc0a5bb0 for two-basis portfolio and ten-arm
benchmark. Its exact-head CI must finish before promoting this child.

Existing operator_learning.py learns univariate natural-number recovery
operators with a different domain and Lean monotonicity checks. Do not
duplicate or alter that mechanism. New rme_operator.py admits proposed
rational-polynomial DAG templates (e.g. from existing rank search) after
exact formal-variable proof replay. Typed field Q, 1–4 formal parameters,
1–4 target variables, canonical bounded polynomial arguments. Explicit
substitutions only: no automatic pattern retrieval/unification, no
persistent library, no new proof authority. Direct monomial substitution
independently binds the external target, while a distinct DAG inliner
substitutes actual argument programs with hash-consed sharing. Exact
final target replay required before selecting transfer.

Engineering: operator and application content commitments, replay on
every application, wrong-claim/tampered-rehashed template refusal,
canonical input and arity/domain bounds. Shared total work cap covers
template replay, direct substitution, expanded baseline acquisition and
replay, optional inlining and replay. A smaller optional-transfer cap
cannot discard a valid expanded baseline; required proof failure returns
no program. Operator acquisition/admission outside application must be
counted separately in whole-cost comparisons. No OS containment or
authenticated provenance. Not an independent formal proof kernel.

Actual local minimal package pytest 5 passed in 0.25s (Python 3.13.5);
first run correctly rejected an erroneously expected target in test
fixture, fixed the argument mapping and reran all tests. Exact existing
kernel/compiler hashes e087318897faab8fdd97004576f119a892b92074 and
4dad595dc073a130ccb53785a7a10730ec65f53e; rank source
4dc861dd52e6626d9c674ad3da2b96363344109a and two-basis rank DAG
268226cf5509dfb353e81d5f90a9fe57c7974b70. New tested blobs:
rme_operator d79f31343d179d542241d69ef00641f8f5451b5d;
tests 1b405459a0931bde0566df1d4f26ae4139410513.
50 deliberately constructed square-template applications: all replayed,
expanded CSE aggregate 615 operations, transferred 215, same hand-designed
template 215 (50/50 wins vs expanded; no improvement over equal library).
Application counted work 11717 total = 8104 required + 3613 optional,
excludes prior template acquisition and admission. No matched runtime
or strong conventional factorization claim. Existing rank search also
supplied a four-parameter product template transferred to two variables
with repeated arguments: 6 expanded operations to 2. Negative controls:
93 insufficient mandatory caps, optional caps 0–34, false/rehashed
template, unrelated target, invalid arity/canonical types, cancellation,
constant substitution and non-polynomial domain refusal. Full repository
CI pending. Still need autonomous template discovery/retrieval, stronger
equal-budget competitors, acquisition and amortization measurements,
independent families/checkers and resource isolation. RME1-07 remains
open. No new branch/PR, no closed research acceptance gate.


### RME1-07 finite automatic operator binding and catalog integrity

Research: new rme_retrieval.py enumerates bounded formal-variable bindings
from a default pool of variables, signed variables and translations by
+1/-1, or a caller-declared pool of up to 24 canonical polynomials.
Up to eight pinned operators and 256 binding attempts, interleaved
round-robin across admitted entries. Match by exact monomial substitution,
not finite point agreement; inline only exact matches and verify final
DAG against externally supplied target. Compare actual arithmetic cost,
serialized size and pin. No unrestricted unification or automatic
learning of new operators; library is supplied, not inferred.

Engineering: require external catalog commitment and exact per-entry
content commitments; replay each operator's formal proof before binding.
Rehashed false operators cannot authorize transfer. Mandatory expanded
baseline compiled/replayed first; all optional search uses one capped
budget covering pool preparation, operator replay, substitution and final
candidate replay. Refusals preserve verified baseline, report deferred,
capped, unresolved or exhausted finite pool without claiming global
nonexistence. Canonical field/arity/pool checks, duplicate refusal and
bounded JSON. Parsing, allocation, hashing and other work not fully
metered; no OS bound or authentication claim.

Actual local minimal package pytest: nine passed in 0.38s (five prior
operator tests plus four new tests). Active/prepared exact blobs:
kernel e087318897faab8fdd97004576f119a892b92074, compiler
4dad595dc073a130ccb53785a7a10730ec65f53e, operator
d79f31343d179d542241d69ef00641f8f5451b5d, prior operator test
1b405459a0931bde0566df1d4f26ae4139410513. New tested blobs:
retrieval 25d98cfb050b098284225b04ae5566c1c0b18fe5;
tests 6c18974301190343b5b9e560dbc97ad440e840f8.
Automatic shifts, rational custom pool, missing matches, exact replay,
determinism, required budget refusal, all 81 optional caps 0–80,
rehashed false catalog, duplicates and malformed types tested.

Actual local deliberately constructed nine-case shift grid:
F(x+i,y+j)=(x+i+y+j)^2, i,j in {-1,0,1}. All nine accepted and replayed.
Aggregate arithmetic costs expanded 84, retrieval 26, explicit supplied
binding 30; retrieval improves two cases and ties seven, no losses.
576 binding attempts, 44 exact matches; 30804 counted work retrieval
vs 1843 explicit transfer. Five alternating repetitions per case/arm;
sum of per-case median wall ns 53029322 vs 10450711, ~5.07x slower.
Same supplied square template, different search breadth/information.
Not an equal-search-budget conventional optimization comparison or
independent scientific result. Operator acquisition/admission excluded
from both arms. No speedup claim. Stronger binding inference, multi-entry
fairness tests, independent families, hand-designed equal-search
baseline, full cost comparison and proof/resource isolation remain open.

At preparation, sole branch dc0a5bb0 has Discovery, Engineering, Geometry
and bridge green; Core still running. This candidate follows prepared
557b7e67; preserve current CI head until exact-head workflows pass.
Do not close RME1-07 or ENG-08. No new branches or PRs.


### Owner limitation gate: finite binding correctness and acquisition audit

Owner clarified: resolve correctable limitations of the current
implementation before proceeding to a subsequent research component;
record external blockers separately. Passing CI is not evidence that
no limitations remain. All five workflows at dc0a5bb0 passed, including
Core 49383536151. Review and repair current RME1-07 finite retrieval,
not advance the next research milestone.

Fixed two observable search defects: exact cardinality at max_bindings
no longer produces a spurious capped status (track remaining tuples
per entry); a single unrepresentable substitution or candidate no
longer stops unrelated binding exploration. Distinguish shared local
budget refusal from per-binding representation failure; count unresolved
bindings and preserve incomplete search status rather than certify
nonexistence. Round-robin fairness control with two operators added.

Research performance repair: optional two-point finite-field mismatch
screen (prime 65521), precomputed argument residues/powers. Equal
rational polynomials with denominators invertible modulo p necessarily
have equal residues; a mismatch rejects only that concrete binding.
Noninvertible denominators abstain from screening. Coinciding residues
never accept an identity: every surviving binding uses exact rational
substitution and accepted programs replay against the target. Explicit
screen=False exhaustive comparator. Charge residue construction,
fixed modular exponentiation allowance, powers and modular evaluations
inside shared optional budget. Not an instruction count or OS limit.

Actual isolated local pytest: 13 passed in 0.61s, including nine prior
operator/retrieval tests and four new tests: 50 seeded screened/exhaustive
parity cases and exact-cap boundaries, deliberate modular collision,
noninvertible denominators, per-binding representation refusal with later
valid match, two-entry interleaving and input checks. Tested source blobs:
_rme_binding_screen 4ac5fa40634a62573563d3542954f88aa0c978a4,
rme_retrieval e7435ec5609cd83a03498d9e3b814ad7ab343829,
tests a85a5ba66c0165413347985aa835b04220c21810.
Actual matched benchmark script blob 76926eb4c05f4eb575f9308db20da245787e376c:
eight alternating repetitions on each of nine previous shift cases,
exhaustive/screened: 576/576 bindings, 576/52 exact checks, 0/524
certified modular mismatches, 44/44 exact matches and replays,
26/26 selected arithmetic operations, identical selected program pins.
Counted work 30804/13802; aggregate per-case median wall ns
58765154.5/32314231.0, CPU ns 58777902/32325427.
This is a local constructed fixture, not a universal improvement;
screening can consume more work on dense collisions or small pools.
Include same benchmark in Discovery CI and artifact. Common initial
operator acquisition/admission excluded equally. Independent full-cost
conventional comparisons, stronger argument inference, full OS and
allocation accounting and independent formal verification still open;
do not claim no remaining limitations, close RME1-07, or move to the
next research milestone on this evidence. No new branches or PRs.


### Current RME1-07 limitation repair: exact complement inference

At active head 4a3e12b6 Discovery 49387787417 passed 705 main +9 legacy
tests (one skip). Downloaded actual artifact 16808655211; exhaustive
vs modular-screened retrieval on nine constructed shift cases:
576 vs 52 exact checks, 44/44 exact matches and identical selected
programs (26 arithmetic operations). Counted work 30804 vs 13802,
sum per-case median wall ns 41428129.5 vs 21293699.0. Other Engineering,
Geometry and bridge workflows passed; Core still active at preparation.

Research improvement: for the exact two-argument template (a+b)^2,
derive a rational affine root of the supplied quadratic target using
integer square roots and coefficients, then verify its square exactly.
In Q[x], an integral domain, (a+b)^2=L^2 implies a+b=L or -L.
Index canonical pool polynomials and compute +/-L-a complements.
This rejects only impossible concrete bindings; all surviving bindings
still require independent-of-inlining exact substitution and final DAG
replay. Unsupported/non-affine/nonsquare targets abstain and use existing
modular screening; tiny searches (min(pool cardinality, binding cap)<16)
skip screening setup. No unrestricted solver, no global completeness
claim, and no removal of enumeration or weakening of the baseline.

Engineering: shared optional work cap includes exact root recovery,
lookup keys and complement construction, per-binding lookups and all
replays. Explicit infer=False retains modular-only comparator; screen=False
disables both. Reports distinguish exact complement, modular and no screen.
Threshold is a conservative heuristic, not a proved optimal policy.
No OS or complete bit-complexity limit. Existing proof/fallback preserved.

Actual local minimal-package tests: 16 passed in 0.76s, including prior
13 tests, 2235 exact pairwise lookup/direct-substitution checks (60
six-argument pools and three five-argument controls), rational affine
roots, nonlinear argument cancellation, zero/constant targets, unsupported
targets, small-search bypass, actual modular fallback collision/denominator
controls and nine optional budget caps. Exact source/test/benchmark blobs:
join 94c539af42c04ab09c1cfe74200d85d3afff81f1;
retrieval d42c1f126bab35ba1ea54e09a4a5eb18c0adaec7;
tests 2a42789813f9f1354309944905f99e3d088683c6;
benchmark 31ac3ea26d0323df91db328129a3b8973ea0ab7c.
Actual local three-arm benchmark, eight alternating repetitions per
case, exhaustive/modular/inferred: 576 bindings each, exact checks
576/52/44, matches and replays 44 each, identical program pins and
26 total arithmetic operations. Work 30804/13802/8863. Summed per-case
median wall ns 55996635.5/31694256.5/29403976.5; CPU ns
56002665/31702006.5/29414101.5. Modest measured time improvement over
modular despite counted-work reduction; constructed square family
only, no independent generalization or equal-budget conventional
superiority. Modular remains middle arm in alternating order;
operator acquisition/admission equally excluded. Updated actual CI
benchmark; full integration pending.

Current implementation limitations remain: special-case inference,
general bounded constraint-guided binding, dense/collision-heavy and
larger multi-entry workloads, stronger equal-search conventional
comparators, complete allocation/bit-cost accounting and OS containment.
External independent review and running predecessor CI are blockers,
not substitute names for correctable defects. Remain in RME1-07;
no acceptance gate closure, no new branch or PR.

### GOV09: structured worker child-reaping boundary (2026-12-14)

- Baseline `ce6c70cb13b278af6c1d2dbe1d4889fdbc5fcabb`: the transport rejected SIG_IGN but allowed explicit SIGCHLD handlers to enter posix_spawn. The worker's cleanup and wait4 accounting require exclusive ownership of the child.
- Repair: reject any non-default SIGCHLD disposition before spawning; retain the explicit caller precondition that no concurrent global reaper or signal-disposition change occurs. This is a conservative compatibility boundary, not a complete process isolation guarantee.
- Local isolated transport regression: the new mocked-spawn control failed on the exact original production blobs and passed on the repaired blobs. The full existing fixture, including timeout, CPU, memory, output, malformed request and threaded worker controls, passed (one unittest, Python 3.13.5, 4.288 seconds); py_compile passed. This is a fixture test, not full repository or scientific validation.
- GOV09 remains open. Full exact-head CI and independent review remain required; no new research stage, scientific claim, external governance closure, or branch retirement authorized by this increment.

### GOV09: legacy worker child ownership and core limit (2026-12-14)

- Predecessor `a9efd4878d1c0c133f7969be990cda28e65dabf3`: all five reported PR workflows passed before this increment.
- The legacy callback worker now rejects every non-default SIGCHLD disposition before fork and unconditionally sets RLIMIT_CORE to zero, including without a CPU cap. Caller-side exclusive child-reaping and stable signal-disposition preconditions are explicit; this is not atomic enforcement or an untrusted-code sandbox.
- Exact original production and test blobs matched local retained sources. Revalidated repaired blobs: five fork-guard unittest cases (including two new regressions) and three isolated local resource/ownership controls passed; compilation passed. The three supplementary local fixture cases are not a new repository test file. Full repository CI on the new head remains required.
- GOV09 remains open: protected-data containment, complete resource isolation and child ownership outside the documented caller contract are not established. No new research stage or scientific acceptance claimed.

### GOV09: bounded structured request preparation (2026-12-14)

- Predecessor `0e2d983ee14dcff9a6da87e8f50d4b57ee12bacd`: all five reported PR workflows passed before this increment.
- V2 adds size preflight, incremental JSON encoding into the existing temporary file, periodic deadline checks and a final pre-spawn deadline check. Preserves wire format for stable materialized JSON data. Source and test blobs matched the retained locally tested V2 patch; fresh isolated transport unittest passed (one test method, multiple controls), py_compile passed.
- Earlier local benchmarks found a workload-dependent trade-off: record-heavy serialization remains slower than the original unbounded encoder. Large accepted scalar chunks can still allocate up to the request cap; upstream object construction and parent memory are not hard bounded. Full exact-head CI and representative whole-system performance validation remain required.
- GOV09 remains open: child-reaping ownership outside the documented caller contract, OS resource and filesystem/network containment, and protected-data access controls are not established. No subsequent research stage or scientific gate closed.

### GOV09: scalar streaming, shallow request views and inherited-state containment (2026-12-14)

- Predecessor `7587adc76d3bcb6b11f3d9fc539389387d268987`: all five PR workflows passed before publishing this combined V3–V6 candidate.
- Bounded scalar and integer encoding, shallow structured request assembly, frozen mapping support, explicit ambiguous-key refusal, spawn closefrom/entry fallback, and a minimal explicit worker environment replace the preceding transport behavior. Stable caller-owned inputs remain a precondition. The fixed locale and native thread settings are deliberate; arbitrary inherited environment configuration is no longer supported for the structured worker.
- The synthetic parent-environment regression failed against V5 and passed after the repair. Fresh isolated transport unittest passed (one method covering multiple subprocess controls, 7.849 s); compilation of the three locally retained files and patch whitespace checks passed. The transport, entry and regression blobs match those tested locally. The API change uses the retained V4 patch anchors; full package/scientific integration was not run locally.
- Outstanding: hard parent memory enforcement, complete child ownership beyond the declared caller contract, filesystem/network and protected-label isolation, compatibility of the minimal environment across actual scientific workflows, and representative end-to-end resource accounting. The compatibility FD fallback executes after interpreter startup. This is not a security sandbox, a scientific gate closure, or authority to advance to later stages. Full exact-head CI remains required.

### GOV09: standard descriptor routing and shallow request contract regression (2026-12-14)

- On `ee3268f747fbf64a528cc82bc56b6a60a8326a17`, discovery run 49402374519 failed with 707 passing, one failing and one skipped test. The failing assertion compared a shallow frozen training tuple with an eagerly copied list. The revised test explicitly requires original object identities, serializes with the production bounded encoder, checks the decoded list and reserved-label separation, and dispatches the decoded wire data. Callback rejection and unknown-operation rejection are retained. The corrected scientific integration test requires exact-head CI; it was not run locally.
- A separate actual subprocess regression reproduced descriptor routing failure when standard descriptors were closed before launching the worker. The fix duplicates any spawn action source at fd 0–2 into a noninheritable descriptor above 2 before applying ordered dup2 actions. All seven nonempty combinations of closed standard descriptors passed with native closefrom and with the compatibility fallback on local Linux/Python 3.13.5. Parent descriptor state was preserved. The full isolated transport test passed in 18.757 seconds; py_compile and git diff --check passed. The fixture outer timeout increases from 30 to 60 seconds to accommodate the 14 additional worker launches, without changing production deadlines.
- The full discovery workflow must be rerun. No claim of complete sandboxing, hard parent memory bounds, or atomic child ownership. GOV09 remains open; no research gate advanced. Publishing a known-failure correction may supersede still-running predecessor workflows.

### Parallel research development and benchmark repair (2026-12-14)

- Owner explicitly authorized building RDTE V.2, RME II, Experiment 015B and stages 3–7 alongside current limitation repairs. Development-only candidates permitted; scientific/production promotion, independent review and protected-data gates unchanged. Single existing PR #43.
- At predecessor 07f733a6cb679f9a1c10ebb224369f2ff8592e69, Discovery run 49403322003 passed 708 tests with one external skip, then failed the matched one-shot worker benchmark: the fresh arm did not enable normalized mapping streaming, and the request digest still expected an eagerly copied JSON object. The benchmark now passes normalize_mappings=True and computes the former canonical decoded-wire digest using bounded serialization outside measured worker calls. Local frozen-view digest parity checked against the exact V7 transport source; full benchmark remains unvalidated on this new head.
- Geometric run 49403322231 failed its adaptive comparison: all three shift11/forward repetitions reached the registered three-second CPU limit. Preserve the failed result and the existing budget. Three other geometric jobs passed. This performance regression is open; do not call it an external blocker or relax the protocol to make CI green.
- RDTE V.2 candidate extracts a common monomial from a proven nonzero residual, retains the original counterexample, checks the repaired identity and compares expanded and factored arithmetic DAG costs. Constructed x^2*y+x*y^2 case 5 to 3 operations; proof and synthesis metering 253 units. No general complexity, runtime or empirical claim.
- RME II candidate adds canonical immutable snapshots, append-only transitions, replay of the full retained graph, external trust commitments, monotone node revocation, per-transition and cumulative metering, bounded generation/byte limits and local atomic no-overwrite publication. Full replay and tampered blob refusal tested; actual independent trust, authenticated rollback, crash fault injection, resource isolation and migration remain open.
- 015B first greedy joint row/column generator compares eager full, eager row-only and lazy joint arms. Three bits: all feasible at eight calls, 72/72 one-flip trajectories; raw table inspections full/rows/joint 35/35/71, score evaluations 4025/144/144. Four bits: full 12 calls, 208/208, rows and joint unresolved at 16 calls, 260/272 unique correct trajectories, raw inspections 6435/6435/11186; score evaluations 3972010/31656/31656. Negative result retained: joint is not superior; no full MILP, nonlinear ANF execution, weighted correlated-fault proof or matched total-resource claim yet.
- Seven new local tests and two subtests passed (1.43 s), using exact retrieved production graph, rational kernel, DAG and residual modules with Git blob identities verified. Includes cross-track retention of exact original counterexample and repaired proof across generations. New tests are included in existing Discovery/AXIOM workflow paths. Full installed package and exact-head CI pending. No parent gate closed.

### Parallel increment 02 — 2026-12-14

See [increment 02](parallel_research_increment_02.md). Base 0d879dd passed five of six reported workflows including previously failed Discovery and Geometric; Core active when observed. Historical shift11 CPU-cap failure retained, no budget change. Local GOV-09 setup-error repair, RDTE V.2 verified executable DAG cost, RME II externally pinned ancestry recovery and 015B stronger parity baseline/batched joint search: 10 research tests plus two subtests and the isolated transport fixture passed. The four-bit seven-call parity witness meets the finite packing bound, not a claim of novel mathematics. Batched joint search matches full greedy at 12 calls with more inspections; negative result retained. Full candidate CI and all parent acceptance gates remain open.

### Parallel increment 03 — scoped development

See [increment 03](parallel_research_increment_03.md). Parent limit refusal before allocation, grouped exact residual factoring (6 to 4 arithmetic operations on one constructed expression), two-pass pinned history recovery and weighted parity optimization under one correlated fault domain implemented and locally tested. Four-bit grouped-domain optimum in the declared parity subgrammar: nine operators, cost 23, 272/272 trajectories; the separate-domain optimum fails under that fault model. Thirteen local research tests and two subtests plus the transport fixture passed. Five predecessor workflows passed at first observation; candidate CI remains required. No independent acceptance or transfer claim.

### GOV09: bound result encoding before oversized allocation (2026-12-14)

- Predecessor a885579 passed all six workflows; parallel increment 03 (7360b3b16fe217feca6ff754320be7f3d9913b54) was then published on PR #43 without cancelling predecessor validation.
- The worker previously encoded a full large scalar before checking packet length. Preflight stable JSON results using bounded escaped-string chunks, conservative number/container charges, cycle rejection and the original exact default JSON encoder cap. Preserve packet tag, spaces, escaping and inclusive byte limit. Does not bound original dispatcher result construction, arbitrary subclasses or total child memory.
- Local actual subprocess fixture (production entry/transport, stub dispatcher) passed in 18.490 s, including oversize keys and Unicode and five pre-encoder refusal controls. Compilation and git diff --check passed. Additional ad-hoc seeded controls: 500/500 byte parity, 500/500 exact one-byte-under-cap rejection against the original encoder extracted from the base entry. No claim of whole-package validation.
- Local tracemalloc, preallocated inputs, seven uninstrumented timing repetitions: 4M-character ASCII reject peak 8,002,652 to 3,636 bytes, median 9.866 to 0.008 ms; 1M-emoji (12 MB encoded) reject peak 24,002,468 to 3,572 bytes, 17.611 to 0.009 ms. Small accepted 100-row fixture: peak 6,718 to 9,266 bytes, median 0.238 to 0.457 ms. Added traversal overhead and changed failure precedence for oversized malformed results are explicit trade-offs; no total memory or end-to-end speed claim.
- GOV09 remains open: hard aggregate resource enforcement, filesystem/network containment, protected data and ownership beyond the declared process contract. This candidate is not a new scientific gate or research promotion. Exact-head full CI required.

### RME II: refuse nonregular snapshot files and final-component substitution

- Exact published increment 03 (7360b3b16fe217feca6ff754320be7f3d9913b54) reader accepted a symlink to a valid external snapshot, accepted the symlink as an idempotent persist target, and blocked on a named pipe (actual subprocess terminated by a one-second test timeout). This is a local storage-contract defect, not evidence of access to real protected data.
- Repair: trusted-directory contract retained; lstat refuses nonregular final components; POSIX no-follow/nonblocking open and fstat validate regular type, device/inode identity and byte size before reading; the existing bounded read, hash and canonical decoding still apply. Descriptor closed on success or error. Unsupported open flags fail explicitly. Parent directory/symlink resolution, hard links, arbitrary devices substituted during open, filesystem stalls, hostile writers and authenticated rollback are not solved. No OS sandbox claim.
- Three new tests cover existing symlink/FIFO/directory, persist refusal and cleanup, normal recovery, regular-file replacement, oversized file and symlink/FIFO substitution between lstat and open. All 16 local research tests and two subtests passed (3.29 s) using the existing extracted production graph/rational/DAG/diagnosis subset. Compilation and git diff --check passed. Full installed-package CI remains required.
- This repair is stacked on the locally tested result-preflight candidate aee97acb5321fe607c25a18dab5b91e142e882df. The existing active CI on 7360b3b is preserved until terminal; no new branch or PR. No scientific acceptance gate closed.

### RME II: structural snapshot envelope and persistence fault cleanup (2026-12-14)

- Predecessor 7360b3b passed all six workflows. Previously tested bounded-result and snapshot safe-read commits aee97ac and cc61b46 were then fast-forwarded into the single PR #43.
- Reproduced acceptance of a self-hashed snapshot with impossible zero work; load/persist previously did not validate graph record commitments, canonical ordering, dependencies or revocation membership. Require positive per-transition work, feasible prior cumulative work for generation, canonical unique node records and IDs, known dependencies and revocations. Reuse production node commitment construction. Twelve malformed self-hashed snapshot controls must reject before publication; valid prior snapshot/replay preserved. Structural checks are not proof replay or authenticated history; exact accounting across transitions still requires replay. Additional repeated validation overhead remains unmeasured.
- Reproduced descriptor leak under injected fdopen failure in persist. Explicit descriptor ownership with closefd=False and finally close repairs it. Injected file fsync failure before link leaves no published snapshot; directory fsync failure after link may leave the valid target and still reports failure. Retry with same pin validates existing bytes and resyncs; tests pass. These are exception injection tests, not actual power-loss or storage durability validation.
- All 18 local research tests and two subtests passed (3.26 s) with the retained real production proof-graph subset. Both new regressions failed before repair. Compilation and git diff --check passed. Candidate source and test blobs must match locally tested versions. New-head full CI required; no acceptance gate closed. Authenticated head selection, crash recovery under actual process/power loss, trusted filesystem assumptions, hard resource bounds and independent scientific evaluation remain open.

### RME II: externally pinned checkpoint floor and actual process-exit controls

- The previous recovery API accepted a caller-selected valid old head or alternate valid history by design; it had no separate minimum checkpoint argument. Added optional minimum_head to recover/replay_chain. The checkpoint must appear in the fully replayed ancestry; recovery also checks membership before forward replay. The caller must independently retain, authenticate and keep the checkpoint current. No automatic freshness, trusted external head service, mandatory enforcement on old call sites, or distributed consensus is claimed.
- New regression exercises older valid history, same-generation fork, longer fork, exact checkpoint, valid descendant, invalid checkpoint and retained revocation. Original API fails the new checkpoint-contract test; candidate passes. This is a new bounded anti-rollback guard, not evidence that the earlier externally pinned head was bypassed.
- Actual fresh subprocess exits with os._exit(73) immediately before and after the link publication operation, using the real local snapshot implementation. Both cases recover the externally selected prior head and permit idempotent retry to the new head. The existing persistence code already passed these process-exit controls; they strengthen evidence rather than demonstrate a newly repaired persistence failure. Two abandoned temporary files remain by design, ignored but not reclaimed. No machine power-loss, distributed storage durability or concurrent-safe garbage collection claim.
- All 20 local research tests and two subtests passed (4.57 s) on the retained production mathematical module subset; py_compile and git diff --check passed. Candidate source and test blobs must match locally tested files. The preceding prepared e5a3d146 envelope/persistence repair is retained as parent. Current branch cc61b46 had five passing workflows and Core still active when checked. Full candidate CI and all independent acceptance gates remain open.

### GOV09: honor inherited CPU soft limits in both worker paths (2026-12-15)

- Exact predecessor 6be9068963c12aa1c280a1db242b77ea74d13174 passed all six applicable workflows before this increment.
- Both structured and legacy worker entry points previously reset/unblocked SIGXCPU only when an explicit CPU budget was requested. Actual child probes reproduced the disabled inherited soft-limit signal when the host ignored and blocked SIGXCPU and set RLIMIT_CPU soft=1. The new tests failed on the exact prior source. Reset/unblock the worker signal regardless of explicit cap; leave inherited CPU limits unchanged when there is no requested tighter cap. Parent signal disposition, mask and resource settings remain unchanged.
- Real busy-loop workers now terminate with CPU_LIMIT under the inherited one-second CPU cap, with CPU usage recorded. Full structured subprocess fixture passed (17.028 s); six legacy fork guard tests passed (1.607 s), including the actual native-thread guard. The structured fixture uses a stub scientific dispatcher and actual production entry/transport, not full scientific integration. No pre-interpreter startup, hard-limit-only attribution, arbitrary signal changes inside callbacks, aggregate descendant resource or filesystem/network sandbox claim. Full new-head CI required.
- Single active PR #43, no new branch; no research or parent acceptance gate closed.

### GOV09: apply bounded result preflight to legacy worker (2026-12-15)

- The trusted fork-based worker still used the older JSON iterencode loop, allowing a full oversized scalar allocation before checking the packet cap. The exact predecessor isolation.py and fork-guard test blobs were copied locally, with the published bounded result helper and fork guard. The new subprocess regression failed against the predecessor with WORKER_ERROR when the encoder was instrumented to refuse entry on oversized input.
- Reuse the existing fresh-worker result_packet helper, imported only in the Linux child after resource limits. Preserve the default JSON wire encoding and legacy public error mapping for stable results. Five oversized scalar/key/container/integer cases return RESULT_LIMIT before entering the full encoder. Twelve valid fixtures pass at the inclusive exact byte cap and reject one byte below it. The complete seven-test legacy fork-guard suite passed in 2.073 s, including actual native-thread and inherited CPU-limit controls. py_compile and git diff --check passed.
- This aligns existing stable-JSON preflight behavior across both worker paths. It does not bound callback result construction, arbitrary result subclasses, aggregate memory, filesystem/network permissions, or concurrent process ownership. The fresh helper's extra traversal and additional child-only import have not been independently profiled on representative legacy scientific workloads. Exact candidate CI required; no acceptance checkbox closed.

### GOV09: effective inherited address-space cap and pre-fork deadline (2026-12-15)

- Exact predecessor b49cac1 passed all six workflows; d890c02 (shared bounded result preflight) was then fast-forwarded into PR #43 without interrupting predecessor CI.
- Both worker entry paths checked existing mappings against only the requested address-space cap and skipped the check when the request omitted it. Real isolated child probes with a 64 MiB anonymous mapping and a lower inherited soft RLIMIT_AS reproduced acceptance of already-over-limit mappings with no request cap and a looser explicit cap. Fresh-entry probes exercise limits() inside an isolated child, not a complete fresh exec with inherited mappings (exec replaces those mappings). The repair checks existing virtual address space against the minimum finite inherited soft/hard and requested cap before dispatch; unlimited settings skip the proc read. No request cap leaves inherited resource settings unchanged; explicit requests tighten to the effective limit. Parent limits unchanged in the regression. This is per-process virtual address-space enforcement, not resident memory or aggregate descendant/parent memory enforcement.
- The legacy guard previously could fork even after its native-task inventory consumed the deadline. Deterministic clock and forbidden-fork regression fails before repair, passes with an immediate pre-fork deadline recheck. This does not make the fork syscall itself atomic with the deadline or guarantee preemption of setup.
- Exact base source/test blob hashes were checked against GitHub; both new legacy tests failed before repair. All nine fork guard tests passed (2.207 s), including the four actual child entry memory cases and the pre-fork deadline control. Full structured transport fixture passed (18.499 s), actual entry/transport and stub scientific dispatcher. Compilation and reverse patch/whitespace checks passed. Candidate source and test hashes must match the locally tested versions. New-head CI and representative workload characterization remain required. GOV09, OS sandboxing and all research acceptance gates remain open.

### GOV09/ENG: extract shared result encoder to remove package import cycle (2026-12-15)

- Engineering run 49421205182 on d890c02 failed its required static acyclicity audit. Both checkout and sdist-derived wheels built/installed, with all 15 installed smokes passing in each. The new legacy import of _structured_entry introduced a 13-module packaged static cycle because the entry imports api, which reaches isolation. Preserve the failure; do not waive the acyclic gate. Job 152121797373 records the diagnostic.
- Move the unchanged bounded result_packet function into _result_packet.py, importing only standard-library json. Legacy imports the sibling directly; fresh entry imports it after limits and path setup, before dispatch. Update actual subprocess fixture to copy the new helper and test it directly. Existing internal entry-module helper import is replaced, not a public API change. No new dependency on the scientific package from the encoder itself. setuptools already includes scientia_x package modules; actual installed artifact and full static graph still require CI confirmation.
- Combined with the preceding prepared effective RLIMIT_AS and pre-fork deadline candidate: all nine fork-guard tests passed (2.198 s), full structured subprocess fixture passed (18.380 s) after extraction, compilation passed. The latter uses a stub scientific dispatcher; this is not complete installed-package validation. Source/test blob identities must match the locally tested versions. Because the active head has a confirmed Engineering failure, publish the combined repair rather than wait for all predecessor workflows; remaining executions may be superseded. No scientific acceptance checkbox closed.

### GOV09: retain child cleanup across post-spawn descriptor-close failures (2026-12-15)

- Exact predecessor 2eaa69117cd7013e97c51f552ffa5c4a54515c2e passed all six applicable workflows, including Engineering package acyclicity. Owner requested stage integration, then conditioned proceeding on implementation limitation closure. Keep stage unchanged and continue the existing feature PR.
- Actual posix_spawn subprocess regression closes host fd 0 to require a duplicate, then injects EIO immediately after successfully closing the temporary duplicate following spawn. The predecessor reports UNSUPPORTED instead of WORKER_ERROR and exits before its child cleanup region. This is especially important because the public API treats UNSUPPORTED as pre-execution fallback eligibility. Local fixture cleans up any deliberately reproduced orphan in the test. Move the child ownership finally around spawn and duplicate-stack exit; once a PID has been returned and assigned, post-spawn setup failures report WORKER_ERROR and kill/reap the child with accounting. No claim of atomic ownership across interruption inside spawn or before the PID is assigned, arbitrary competing reapers, escaping descendants or OS filesystem/network sandbox.
- Validate that metrics is a dictionary before setup to prevent a raw post-execution update exception for invalid containers. Two invalid metrics controls forbid allocation and spawn. All structured subprocess fixture controls passed in 16.977 s with exact predecessor source blobs verified; actual production entry, transport and result helper, stub scientific dispatcher. Pre-repair injected-close regression failed (UNSUPPORTED vs WORKER_ERROR). Compilation and git diff --check passed. No full installed-package validation or representative performance claim. Full new-head CI required; no acceptance checkbox closed.

### GOV09: defer trusted site initialization until worker resource setup (2026-12-15)

- Actual predecessor b414fdf transport, entry and test source hashes verified. A new virtual-environment .pth startup fixture demonstrates that python -I still executes installed startup hooks before entry-level resource limits and, without spawn closefrom, before inherited descriptor cleanup. The pre-repair child observed unlimited CPU and address space, core [0,-1], and the synthetic inherited file identity. No actual secret was used.
- Spawn with -I -S; explicitly initialize trusted site configuration after entry limits and request validation, before package imports. The existing descriptor cleanup and stdout redirection precede this step. This retains installed/venv dependency discovery without early .pth execution. Actual hook observed core [0,0], CPU [2,3], address space [268435456,268435456], no inherited fixture file. A one-byte address-space request is rejected before the hook executes. Full structured subprocess fixture plus new virtual-environment regression passed (2 tests, 16.892 s); py_compile and git diff --check passed. Tested exact source hashes required for publication.
- This is startup ordering hardening, not a filesystem/network sandbox. Python bootstrap and initial standard-library imports still precede entry limits. Installed site code is trusted, can alter soft CPU settings and remains executable after setup. Does not establish aggregate memory, descendant containment, atomic spawn ownership or hostile installed-package protection. Full installed scientific workload CI and representative overhead remain required. No parent acceptance checkbox closed. Stage remains unchanged under the owner's conditional instruction.

### RME II: cooperative, bounded reclamation of abandoned temporary snapshots (2026-12-15)

- Exact published predecessor b414fdf3603658032cb386fd184b697d1e296a42 passed all six applicable workflows. Prepared startup candidate 5905186e4ec23cc5bb470ddf36bbebd86dde0f6f is retained as parent; the two increments can be published together without interrupting predecessor validation.
- Earlier actual process-exit tests demonstrated abandoned temporary names, which recovery ignored but could not reclaim safely. New explicit reclaim_temporaries operation uses nonblocking exclusive flock on the trusted stable local directory inode, while persist holds a shared lock from before mkstemp to after cleanup. Concurrent cooperating publishers remain allowed. Reclamation scans at most the declared 1–65536 entries before any deletion, only matches the reserved regular .rme-<8-character> tempfile namespace, never removes content-addressed snapshot names, and syncs the directory after deletion. Busy publishers or reclamation fail immediately with BlockingIOError. No automatic reclamation or deletion of published orphan snapshots.
- Two new actual subprocess tests failed on the exact previous implementation because the operation was missing. Tests now exercise abrupt exit after hard-link publication, removal of only the abandoned temporary link, retained recovery of the published blob, no deletion on scan-budget exhaustion, preservation of unrelated files/symlinks/FIFOs, idempotent retry, active-writer exclusion, concurrent shared publication and refusal to publish while reclamation holds the exclusive lock. Local 22 research tests and two subtests passed (5.92 s) on the real extracted production proof-graph subset. Compilation and whitespace checks passed. Source and test blobs must match locally tested hashes before publication.
- Cooperative local POSIX directory locking only: every writer must run the new protocol, mixed-version writers are unsupported, directory path/inode and reserved namespace must be trusted, and underlying filesystem must support flock. I/O failure during removal or sync can leave partial cleanup. No distributed locks, hostile writer protection, machine power-loss validation, or authenticated head authority established. Full exact candidate CI required. Stage unchanged under the owner condition; no parent acceptance gate closed.

### Consolidated remediation candidate — 2026-12-15

See [consolidated audit and measured results](consolidated_limitation_audit.md). Predecessor 634e4e7 passed all six applicable workflows. Combined GOV09/RME II/RDTE V.2/RD09/015B/Stages 3–7 development increment, exact source hash controls and negative matched search results; 27 research tests plus two subtests, nine legacy and two structured subprocess tests passed locally. API sealed-worker routing and CI test-list/solver/policy requirements added; full package CI remains necessary. Owner condition keeps stage unchanged; no scientific acceptance closure.

### Consolidated increment 02 — exact finite cost proofs and stronger recurrent/worker controls

All six exact-head 373c51b workflows passed. New coordinated candidate: GOV-09 reset standard descriptors after imports and require synchronized seccomp; RME II Ed25519 checkpoint authority epochs and frozen trust history; RDTE V.2 7-to-3 separable example with independently verified DAGs; 015B exact finite ANF cost optima 23/19/23 for declared independent and grouped cases. Combined rerun: 31 research tests + four subtests, nine legacy and three structured tests (seal required). Exact tested hashes verified. See [increment report and remaining closure matrix](consolidated_limitation_increment_02.md). Full new-head CI required; no independent approval or stage merge.

### Consolidated increment 03 — descriptor and authenticated-input consistency

All six exact-head 8dc11cd workflows passed. Three reproduced regressions repaired: unrestricted ordinary writes to result descriptor, stale checkpoint epoch accepted under injected envelope mutation, and inconsistent 015B proof domains after caller-list mutation during solving. 33 research tests + four subtests, nine legacy and three structured tests (seal required) passed locally. Seven exact source/test hashes verified. See [increment 03](consolidated_limitation_increment_03.md). No broader acceptance or stage promotion.

### Consolidated increment 04 — independent verifier cost and commitment consistency

All six exact-head 27f4ad3 workflows passed. Exact predecessor checker hash verified locally. New lower-set grid is sound by the triangular falling-factorial basis; reconstruct pin from executed immutable rows. Four of five new tests failed on predecessor; five pass after repair. Constructed sixth-degree identity uses 210 vs 2401 points, 10710 vs 122451 scalar work, median 4.514 vs 50.161 ms (seven local runs per arm). Focused local subset only; dedicated CI list and prior point-count assertion updated. See [increment 04](consolidated_limitation_increment_04.md). No stage promotion or parent gate closure.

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

### Consolidated increment 19 — matched acquisition evidence harness

RME1-06: add exact-revision three-arm comparison of pre-dedup, pre-streaming and current synthesis, with historical blob checks and unchanged production dependency guard. Fixed constructed controls, common work caps, independent auto-grid proofs, full receipt parity for streaming, and separate rotated timing and Python allocation measurements. Discovery CI fetches the two pinned source revisions and retains the JSON artifact. Local GitHub DNS failure prevents checkout/execution; results are pending CI, not a measured improvement. No parent acceptance checkbox closed.
