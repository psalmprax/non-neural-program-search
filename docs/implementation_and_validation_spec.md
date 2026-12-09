# NNPS / SCIENTIA-X — Implementation and Validation Specification

**Status:** Engineering specification and research plan  
**Repository:** [`psalmprax/non-neural-program-search`](https://github.com/psalmprax/non-neural-program-search)  
**Working branch inspected:** `work/scientia-x-foundation`  
**Repository boundary:** This document covers NNPS, SCIENTIA-X, its scientific adapters, QPhase and QEC-X. It does **not** specify APEDP implementation work.  
**Specification date:** 9 December 2026

---

## 1. Executive direction

The project should be developed as an evidence-first, predominantly non-neural program-search and scientific-discovery platform. It should not be treated as a collection of unrelated algorithms, nor should every published technique be added merely because it is interesting. Each added mechanism must solve a measured limitation in the current system, have a clearly stated contract, and pass a test that can falsify the reason for adding it.

The intended operating loop is:

1. Describe a task or scientific problem using an explicit language, domain model and training observations.
2. Generate competing candidate programs or scientific hypotheses using independent proposal strategies.
3. Evaluate candidates under explicit execution, memory, wall-time and experiment budgets.
4. Use a guide to order the search, but never let the guide certify its own proposals.
5. Record proposals, lineage, decisions, observations and validation receipts in an immutable, replayable evidence history.
6. Independently check semantics, mathematical constraints and domain-specific validity.
7. Select experiments that distinguish the surviving hypotheses, taking uncertainty and cost into account.
8. Freeze a forward-test set before evaluation; do not use it to repair or tune a candidate.
9. Replicate important findings on independent tasks, data, seeds, implementations or instruments.
10. Feed only approved, independently validated evidence into later search and allocation decisions.

The principal architectural separation is:

- **NNPS** is the program-search and execution engine. It searches over an explicit operation language and can learn non-neural guides from examples and execution traces.
- **SCIENTIA-X** is the independent scientific hypothesis, experiment-design, inference, provenance and validation substrate. It does not certify its own hypotheses.
- **Domain adapters** connect scientific problem families to the shared interfaces. Their likelihood models and verifiers must be independently tested.
- **QPhase and QEC-X** are specialised quantum-domain adapters, not substitutes for the shared platform.
- **APEDP-X remains a separate repository and independent referee.** Any future exchange must be a one-way, versioned evidence package; this specification does not authorize direct imports, shared mutable state or a merged governance system.

The long-term goal is not to claim general intelligence or scientific discovery from synthetic demonstrations. The practical target is a robust system that can search, explain, preserve provenance, propose discriminating experiments and produce reproducible evidence in domains where an operation vocabulary and a meaningful check can be supplied.

## 2. Current baseline: implemented versus not yet established

This section is deliberately included to prevent duplicate work and to stop a roadmap item from being mistaken for an implemented capability.

### 2.1 NNPS program-search foundation already present

The repository already contains a substantial program-synthesis research record, including:

- A working Python search and learning stack with hand-built and generated program features, boosted-tree guides, log-linear and tensor-network experiments, matching-based guidance and learned libraries.
- A C execution/search engine (`src/xe.c`) and Python integration for string/program-by-example tasks.
- A multi-operation language and a set of reproducible studies on small list, string, integer-list, bit-vector and DeepCoder-style program tasks.
- A non-neural self-improvement loop that learns guides and libraries from the system's own solved tasks.
- A state/target relation search line (`distsearch.py`, `genrel.py`, related study scripts) that has produced measured gains in longer-program tasks but is not yet fully integrated into the main `nnps.System` lifecycle.
- A context mixer (`ctxmix.c` / `ctxmix.py`) and sequence-model work, plus a separate body of results and known limitations.
- An early superoptimizer / peephole-rewrite path with bounded searches and proof checks.

The published studies demonstrate useful, measured results, but the open-questions document correctly identifies important limitations: program length, search reachability, choosing among multiple fitting programs, computation cost of guidance, portability, missing arguments/constants and user-authored tasks. These must be handled as explicit engineering and evaluation work rather than obscured by average benchmark scores.

### 2.2 SCIENTIA-X capabilities already present

The current `src/scientia_x/` package includes the following components:

| File / component | Existing responsibility | Important boundary |
|---|---|---|
| `core.py` | Hypothesis archive, categorical likelihoods, Bayesian updates, EIG ranking, SQLite evidence ledger, event replay and hash-chain integrity | Posterior is conditional on caller-supplied hypotheses and likelihoods; it is not proof of truth |
| `uncertainty.py` | Dirichlet uncertainty over categorical likelihood vectors and posterior EIG summaries | Assumes independent Dirichlet vectors and shared categorical outcomes; caller supplies calibration/prior concentrations |
| `lineage.py` | Append-only hypothesis derivation DAG, canonical representation digests and recorded equivalence claims | A canonical JSON digest is not a mathematical equivalence proof; proposer claims remain unverified |
| `proposers.py` | Versioned proposer interface with bounded symbolic enumeration, random sampling and evolutionary search | Initial grammar is restricted; no claim that these proposers are universally effective |
| `verification.py` | Exact rational sparse-polynomial equivalence checker for a limited arithmetic grammar | Does not establish equivalence for arbitrary scientific mechanisms, units or physical domains |
| `memory.py` | Persistent proposal batches, candidate catalogue and independent validation receipts | Persistent history is not yet a complete cross-domain learning system |
| `allocation.py` | Context-scoped Beta-Thompson allocation over proposer IDs, logged decisions and restart/replay | The actual-proposer result is inconclusive; fixed equal allocation remains the default |
| `continuous.py` | Correlated `(mean, log_sigma)` particle beliefs, Gaussian exact/censored likelihoods, Monte Carlo experiment scoring and particle rejuvenation | Approximate particle inference; broader noise models and calibration are not established |
| benchmark modules | Protocol-defined tests for EIG, lookahead planning, likelihood uncertainty, proposer comparisons, allocation, checkpointing and continuous inference | Synthetic software benchmarks do not prove real-science performance |

Adaptive multi-step categorical planning is already implemented as bounded dynamic programming. It must retain the fail-closed budget result: when the configured node cap is exceeded, return an unresolved-budget outcome rather than a partial policy presented as optimal.

The evolutionary checkpoint path preserves state needed for deterministic restart. It must remain problem-bound and configuration-bound. A checkpoint that silently resumes with different grammar, objective, budget semantics or RNG algorithm is invalid.

### 2.3 Scientific and quantum adapters already present

The README currently describes nine experimental scientific adapter families:

1. Scalar polynomial equations.
2. General polynomial dynamics.
3. Mass-action reaction networks.
4. Generalised Lotka–Volterra population dynamics.
5. Graph-derived molecular reaction hypotheses.
6. Spectrum-first MS/MS fragment / neutral-loss discovery.
7. Bounded single-step reactant-only product-graph generation.
8. Multi-step reactant-only reaction-pathway discovery.
9. Periodic-structure materials property discovery.

These are not nine independently validated discoveries. Some have synthetic or planted-model checks, and several do not yet have blind measured-data tests or independent referees that are independent of their proposer tables.

QPhase has a bounded reversible-gate search prototype and proof-gated equivalence for its stated gate language. QEC-X has bounded CSS / subsystem algebra, idealised decoding and temporal circuit functionality, with a limited set of simulated noise models and codes. Their current results do not establish universal quantum compilation, optimality, a threshold, hardware performance or broad qLDPC discovery.

### 2.4 Current CI blocker — first mandatory repair

The latest inspected PR #9 checks for head commit `242bc309ed1d99a4f4e83e1cf26822fbc8506366` completed as follows:

| Workflow | Result | Detail |
|---|---|---|
| Core engine tests, run `48191967904` | **Failed** | 190 passed, 4 skipped, 1 failed |
| Scientific search and QPhase validation, run `48191968037` | Passed | QPhase / QEC-X job passed |

The core failure is specifically:

`test_persistent_archive_updates_hypothesis_and_parameter_posteriors_and_replays`

in `test_scientia_x_continuous.py`. The test writes two observations, closes the SQLite ledger, reopens it, and reconstructs `ContinuousInferenceArchive`. Replay raises:

`scientia_x.core.LedgerIntegrityError: continuous posterior replay mismatch at event 3`

at the state-digest check in `src/scientia_x/continuous.py::_replay_observation`.

**This is the P0 task.** Do not add a new inference model, adapter or search algorithm before this is reproduced, understood and repaired. Do not fix it by weakening the integrity check or suppressing the test. The next steps are specified in Section 8.1.

---

## 3. Design principles and non-negotiable invariants

### 3.1 Proposal is not adjudication

Any proposer—enumerative, evolutionary, random, language-model-assisted, domain-specific or human-supplied—may emit a candidate. It cannot certify its own candidate, alter the verifier, or promote a hypothesis.

A candidate must pass the appropriate independent checks before it can be marked verified. Unsupported cases return `UNRESOLVED`; insufficient evidence returns `INSUFFICIENT_EVIDENCE`. The system must not force a winner through argmax when evidence is weak or hypotheses remain observationally equivalent.

### 3.2 Training, validation and forward-test data are separate

- Training observations may be used for candidate generation, fitting and guide learning.
- Validation observations may be used for declared model selection and calibration, with the protocol stating how often they may be used.
- Forward-test data are frozen, unseen and inaccessible to proposers, allocators and tuning loops until the candidate and protocol are frozen.
- A failed forward test is recorded as a failure. It is not a prompt to tune against that test and rerun it as though it were unseen.

For time-series and experimental data, splits must be chronological or grouped by instrument, specimen, patient, molecule, batch or other shared source as appropriate. Random row splits are not acceptable when rows share a specimen or measurement process.

### 3.3 Search budgets must be comparable and auditable

Every proposal run records at least:

- Problem and grammar digests.
- Proposer ID, version, configuration and RNG algorithm.
- Seed and deterministic work counter.
- Candidate count, unique candidate count and actual interpreter work.
- Wall time, CPU time and peak memory where available.
- Stop reason, including budget exhaustion and failure.
- Candidate provenance and source lineage.

A static AST-node work proxy is useful for deterministic comparisons, but it is not wall-clock or energy. Reports must name the budget actually used. Do not compare one proposer under a candidate cap with another under a CPU-time cap and claim equal resources.

### 3.4 Independent checking has to be real

A verifier that reuses the proposer's exact lookup table, feature cache, assumptions or model implementation is not independent merely because it is in another Python class. Where possible, use a separately implemented checker, an exact symbolic solver, an independently maintained simulator, conservation laws, round-trip properties, dimensional constraints, or a separately calibrated model.

When true independence is not practical, document the shared failure modes and classify the result as provisional.

### 3.5 Evidence history is append-only and replayable

Events must be canonical, versioned and immutable. Replay must reject corrupt data, invalid sequence order, duplicate IDs with conflicting payloads, stale writers and incompatible schemas. Integrity hashes protect the recorded history from silent alteration; they do not prevent a privileged operator from replacing the whole database or rewriting all hashes.

### 3.6 Deterministic failure is preferable to false certainty

The platform must explicitly represent:

- `VERIFIED`, `NOT_EQUIVALENT`, `INVALID` and `UNRESOLVED` verification results.
- `UNIQUE_SUPPORT`, `MULTI_HYPOTHESIS`, `INSUFFICIENT_EVIDENCE` and `NO_VALID_CANDIDATE` scientific evidence states where relevant.
- `UNRESOLVED_SEARCH_BUDGET` when a complete bounded search cannot finish.
- `INCONCLUSIVE` when statistical evidence does not establish a predeclared claim.

No fallback should silently convert an unknown result into a pass.

---

## 4. Target architecture

### 4.1 Layered structure

```text
┌─────────────────────────────────────────────────────────────────────┐
│                    User / CLI / Experiment API                       │
│  task definition • experiment protocol • resource policy • reports   │
└───────────────────────────────┬─────────────────────────────────────┘
                                │ versioned contracts
┌───────────────────────────────▼─────────────────────────────────────┐
│                           Domain adapters                             │
│  strings • lists • equations • dynamics • chemistry • materials      │
│  time series • QPhase • QEC-X • future image/audio operation sets     │
└───────────────┬──────────────────┬──────────────────┬────────────────┘
                │                  │                  │
┌───────────────▼───────┐ ┌────────▼────────┐ ┌───────▼────────────────┐
│ NNPS proposal/search  │ │ SCIENTIA-X      │ │ Independent referees   │
│ C/Rust/Python engine  │ │ hypotheses      │ │ exact/domain checks    │
│ enumerative/evolution │ │ inference/EIG   │ │ dimensional/invariant  │
│ learned non-neural    │ │ planning/lineage│ │ simulator/replication  │
│ guides and libraries  │ │ proposal memory │ │ forward-test evaluator │
└───────────────┬───────┘ └────────┬────────┘ └───────┬────────────────┘
                │                  │                  │
                └──────────────────┴──────────────────┘
                                │ immutable event APIs
┌───────────────────────────────▼─────────────────────────────────────┐
│                  Evidence and artifact infrastructure                │
│ SQLite event ledger • canonical schemas • content digests             │
│ proposal batches • lineage • validation receipts • frozen test IDs    │
│ reproducible run manifests • data registry • benchmark artifacts      │
└───────────────────────────────┬─────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────┐
│                    Governance / monitoring / reports                  │
│ budget enforcement • replay • uncertainty • calibration • audit       │
│ abstention rules • replication status • provenance / limitations       │
└─────────────────────────────────────────────────────────────────────┘
```

### 4.2 Responsibility boundaries

**NNPS owns:**

- Program grammar and interpreter semantics.
- Candidate enumeration, bottom-up composition and search ordering.
- Search guidance, state-to-target scoring, feature synthesis and reusable library actions.
- C/Rust execution acceleration.
- Bounded program rewrite and superoptimization operations.

**SCIENTIA-X owns:**

- Hypothesis identity, prior and likelihood records.
- Experiment prediction, EIG and multi-step planning.
- Bayesian update and parameter uncertainty.
- Hypothesis derivation lineage.
- Proposal history, independent validation receipts and allocation decisions.
- Evidence ledger, replay and run-level provenance.

**Domain adapters own:**

- Data ingestion and schema checks.
- Domain-specific grammar, units, dimensions and physical constraints.
- Mapping from a hypothesis to a predictive distribution for an experiment.
- Declared experiment costs and constraints.
- Independent domain verification or an explicit statement that no independent verifier is available.

**Referees own:**

- Candidate validity and domain-specific equivalence.
- Calibration and residual checks.
- Forward-test adjudication.
- Stability and replication criteria.

No proposer, search scorer or allocator is allowed to bypass the referee layer.

### 4.3 Suggested repository structure

The structure below is an intended extension of the current code, not a claim that all directories already exist. Preserve working file paths while introducing it incrementally; do not undertake a sweeping file move during the CI repair.

```text
src/
  nnps/
    __init__.py
    system.py                  # existing System / Config entry point
    engine.py                  # stable Python-facing engine contract
    search.py                  # proposed common search orchestration
    library.py                 # proposed learned macros/actions and metadata
    guidance.py                # proposed common guide interface and cost accounting
    sequence.py                # existing context-mixer integration
    rust/                      # proposed PyO3/maturin extension source
      Cargo.toml
      src/lib.rs
      src/interpreter.rs
      src/features.rs
      src/search.rs

  scientia_x/
    core.py                    # existing archive / ledger
    continuous.py              # existing particle likelihood path; repair first
    uncertainty.py             # existing categorical likelihood uncertainty
    lineage.py                 # existing derivation DAG
    proposers.py               # existing proposer API and baseline proposers
    verification.py            # existing exact polynomial verifier
    memory.py                  # existing proposal and validation archive
    allocation.py              # existing adaptive proposer allocation
    contracts/                 # proposed shared versioned API definitions
      problems.py
      proposals.py
      experiments.py
      validation.py
    domains/                   # proposed adapter interface and calibrated models
      base.py
      equations.py
      dynamics.py
      chemistry.py
      materials.py
      signals.py
    validation/                # proposed calibration / stability / holdout tools
      calibration.py
      residuals.py
      stability.py
      replication.py
    artifacts/                 # proposed content-addressed run packages
      manifest.py
      registry.py
      export.py

  # Existing research modules currently remain at src/ root; do not move them
  # as part of the CI repair or first integration increment.
  distsearch.py                # existing target/state-guided search line
  genrel.py                    # existing generated state relations
  xe.c / xe.py                 # existing C engine and Python interface
  ctxmix.c / ctxmix.py         # existing context mixer
  qphase_*.py / voc_qphase.py   # existing QPhase modules and vocabulary
  qec_x*.py / constructive_qec*.py  # existing QEC-X modules
  equation_discovery.py        # existing equation adapter family
  dynamics_discovery.py        # existing dynamics adapter family
  reaction_*_discovery.py      # existing chemistry / pathway adapters
  molecular_* / spectral_* / materials_* / population_*

scripts/
  run_scientia_x_*.py           # existing protocol runners
  validate_*.py                # existing / proposed data and run validators

tests or src/test_*.py          # preserve repository's established test layout

docs/
  prereg_*.md                  # one protocol per confirmatory claim
  results_*.md                 # immutable result summaries
  implementation_status.md     # proposed component-to-test status table
```

Keep the current project scripts and stored results intact. Research scripts are part of the evidence record; do not rewrite old runs to make them match a newer implementation.

---

## 5. Workstreams and implementation plan

The phases below are ordered by dependency and expected impact. A later phase starts only when its gate is met. “Implement” means code, tests, protocol and documentation; a module that merely imports is not complete.

## Phase 0 — Restore repository integrity and CI (P0)

### Goal

Establish a trustworthy, reproducible baseline before adding new capabilities.

### Tasks

1. Reproduce the current `continuous.py` replay failure on the same Python version and dependencies as CI.
2. Inspect event sequence 1–3, the registration snapshot, both observation payloads, the posterior-before and posterior-after digests, the full experiment map and the state-digest serializer.
3. Determine whether the defect is caused by an incomplete snapshot, experiment-map restoration, state-update ordering, serialization drift, or another inconsistency. Do not assume the cause until a field-by-field comparison proves it.
4. Separate the two different obligations:
   - **Ledger integrity:** the hash chain and stored canonical payload must validate exactly.
   - **Numerical replay equivalence:** a separately recomputed approximate posterior must agree with the recorded numerical state within a documented tolerance.
5. When replaying a numerically equivalent state, restore the canonical recorded snapshot used to create the event's state digest. Do not hash a newly recomputed state with slightly different floating-point bits and call it the same state.
6. Preserve strict rejection of altered payloads, wrong sequence, wrong event identity, missing experiment IDs, stale writers and changed observations.
7. Add a regression test for the exact two-observation scenario that failed, plus one-event, many-event, cross-experiment, repeated-observation, rejuvenation and interleaved-writer cases.
8. Re-run the entire core workflow and the scientific/QPhase workflow. Confirm skipped tests are expected and record their reasons.
9. Audit the separate evolutionary checkpoint traceback from the earlier local output. The current branch source includes `rng_algorithm` in `EvolutionarySearchCheckpoint.from_dict`; reconcile the exact test path, checked-out SHA and imported module rather than blindly applying the earlier suggested one-line fix.

### Replay algorithm contract

The safe conceptual pattern is:

```python
def replay_observation(state_before, event):
    payload = validate_event_schema_and_identity(event)

    # Recompute independently from the prior state.
    computed = update_continuous_state(
        state_before,
        experiment_id=payload["experiment_id"],
        measurement=decode_measurement(payload["measurement"]),
    )

    # Decode the exact canonical snapshot written by the original process.
    recorded = decode_state_snapshot(payload["state_after"])

    # Allow documented numeric round-off only for numeric model values.
    assert_numerically_equivalent(
        computed, recorded, rel_tol=REPLAY_REL_TOL, abs_tol=REPLAY_ABS_TOL
    )

    # Validate the digest against the recorded canonical representation,
    # not a newly recomputed floating-point representation.
    assert digest(canonical_json(recorded)) == payload["state_digest_after"]

    # Continue with the exact persisted state so the next event starts from
    # the same state the original writer committed.
    return recorded
```

This is a design sketch, not a drop-in patch. Preserve the current schema version or add a carefully versioned migration if the persisted event shape changes. Existing ledgers must either replay correctly or fail with a precise, documented compatibility error; never silently rewrite their history.

### Tests and acceptance

- The presently failing test passes without removing or weakening its assertions.
- A deliberately modified stored state, digest or event order is rejected.
- A tiny floating-point difference accepted by the numerical comparison still restores the original canonical state and makes the next event replay deterministic.
- A materially changed posterior or likelihood state is rejected.
- Stale concurrent writers cannot append or mutate their local committed state.
- All existing NNPS, SCIENTIA-X and QPhase tests pass on the same CI job matrix.

**Gate:** both required CI workflows green on the latest head SHA; no known failures hidden by `continue-on-error`, test exclusion or unreported skips.

## Phase 1 — Integrate the stronger state-aware search into NNPS (P1)

### Why

The repository's own studies found that knowing which operations a solution uses is not enough for longer tasks: operation order and wiring matter. The state/target distance and relation approach improved longer-program tasks, but the main package still does not expose the full method as a standard `System` plan. This is a more direct and measured limitation than adding a new learner family.

### Implement

1. Give the main `nnps` system one stable search-engine interface for top-down and bottom-up strategies.
2. Integrate the existing `distsearch.py` and `genrel.py` code into `System` and `Config` as optional, explicitly planned components. Preserve the old path as a baseline.
3. Add a feature contract for a state relative to the target:
   - type and shape compatibility;
   - equality / elementwise relations;
   - scalar offset, ratio, divisibility and sign relations;
   - list prefix/suffix/subsequence and contiguous-slice relations;
   - pairwise relations between two values and the target;
   - whether a value has been consumed or is still available;
   - partial-program depth and remaining budget.
4. Add a distance-to-target scorer that estimates remaining program cost, not just the next likely operation.
5. Ensure the scorer is charged against search cost. The heuristic must not make an expensive search look cheaper by excluding its own inference time or feature construction.
6. Add a cheaper mode that scores selected states, not every candidate transition. Benchmark the accuracy / CPU trade-off.
7. Add a guide for intermediate execution states at every partial-program depth. Use separate depth-conditioned guide heads where the data supports them.
8. Add a bottom-up interface that ranks which intermediate values to combine first. Use the scorer sparingly—once per unique value or at a defined interval—because the baseline can execute millions of transitions per second.
9. Add a meet-in-the-middle mode that joins compatible forward states and target-relative abstractions. Do not assume inverse operations exist.
10. Add a shortest-program curriculum using certified shortest examples where possible. Record whether a training program is known shortest or merely a fitting witness.

### Proposed search contracts

```python
@dataclass(frozen=True)
class SearchBudget:
    max_evaluations: int
    max_ast_work: int | None = None
    max_wall_seconds: float | None = None
    max_memory_bytes: int | None = None

@dataclass(frozen=True)
class SearchResult:
    status: str                 # FOUND / EXHAUSTED / UNRESOLVED_BUDGET
    candidates: tuple
    unique_states: int
    evaluations: int
    interpreter_work: int
    guide_work: int
    elapsed_seconds: float
    stop_reason: str

class StateGuide(Protocol):
    def score(self, state, target, depth, context) -> float:
        """Lower estimated remaining cost is preferred."""

class SearchEngine(Protocol):
    def search(self, problem, guide, budget: SearchBudget) -> SearchResult: ...
```

The numeric score is a ranking hint, not a correctness certificate. The search must remain complete only where the grammar and budget permit a complete search; otherwise the result must say so.

### More advanced search mechanisms

Implement these as separate, switchable strategies after the integrated state scorer passes:

**A. Abstract pattern database / transfer-matrix heuristic**

- Map concrete execution states to a finite set of target-relative abstract states.
- Estimate transition behaviour of every primitive over the abstract state space.
- Use dynamic programming / transfer matrices to compute a lower-bound or expected remaining-step estimate.
- Validate that any claimed lower bound is admissible. If it is only empirical, label it a ranking score, not a bound.
- Cache pattern databases by grammar digest, abstraction version and target abstraction schema.

**B. Bottom-up composition and learned selection**

- Enumerate values reachable from the examples under the language.
- Deduplicate by semantic value over all examples, retaining proof/provenance of each construction.
- Rank value pairs or partial compositions by the state scorer.
- Do not use the test examples to determine which values to build.

**C. Failure-derived constraints**

- Record counterexamples and failed partial-program conditions.
- Generalise only constraints that are sound for the grammar (or tag them as heuristic).
- A constraint learned from a failed example must not prune a valid candidate without proof or a recorded counterexample scope.
- Test Popper-style failure constraints against a control without learned constraints.

**D. Evolutionary and lexicase proposal strategies**

- Add lexicase selection as an independent proposer, not as a replacement for the existing best-first search.
- Add evolution-strategy mutation over program representations / search priorities as a separate arm.
- Compare against random, tournament evolution and the existing search under the same static-work and wall-clock budgets.

### Tests

- State-guide scores are deterministic under a fixed model, seed and input.
- Every feature is computed without access to hidden program source or held-out outputs.
- Candidate results agree with the current interpreter on generated and adversarial examples.
- A scorer that is disabled or returns equal scores gives the baseline search order.
- Search budgets include guide overhead and terminate exactly at the defined limit.
- Deduplication preserves all distinct provenance paths while eliminating semantically duplicate states.
- If a heuristic claims admissibility, exhaustively verify it on small finite state spaces.
- Reproduce the current study 20–29 baselines before reporting a new gain.
- Fresh tests include 4-, 5-, 6- and 8-line programs where feasible, longer examples, unused inputs, nested operations and two-variable wiring cases.

**Gate:** state-aware search is selectable through normal `nnps.System` configuration, reproduces prior recorded candidate behaviour where applicable, and improves at least one pre-registered fresh task family at equal actual CPU/work budget without materially degrading other families.

## Phase 2 — Accelerate the hot path without changing semantics (P1/P2)

### Why

The Python interpreter, generated-feature execution and search loops are costly. A Rust implementation can increase the usable search horizon, but it also strengthens brute-force baselines. It must preserve exact candidate semantics and ordering before performance is claimed.

### Implement

1. Identify the hot path with profiling rather than porting entire modules by intuition.
2. Keep protocol definitions, guides, training, experiment analysis and orchestration in Python initially.
3. Port the interpreter and value/state representation first, followed by generated feature execution, candidate hashing/deduplication and best-first / bottom-up expansion.
4. Use PyO3 and maturin for a Python extension. Keep C `xe.c` available until the Rust path passes differential tests; do not remove the C baseline prematurely.
5. Use explicit error objects / typed errors for invalid arguments, allocation failure, resource exhaustion and unsupported operations.
6. Ensure integer overflow, string and list semantics, null/missing values and arithmetic corner cases match the Python/C reference.
7. Expose a stable Python interface so the higher-level `nnps.System` does not depend on Rust internals.

### Proposed binding sketch

```rust
#[pyfunction]
fn execute_program(
    py: Python<'_>,
    program: &Bound<'_, PyAny>,
    examples: &Bound<'_, PyAny>,
    max_work: Option<u64>,
) -> PyResult<PyObject> {
    // 1. Parse and validate the versioned program representation.
    // 2. Execute using the reference-compatible typed value semantics.
    // 3. Count interpreter work and enforce limits before allocating further.
    // 4. Return values + structured stop/error information.
    todo!()
}
```

### Tests

- Differential tests: Python, C and Rust engines return the same output, error class, candidate identity and candidate order for fixed tasks.
- Re-run the repository's existing engine parity suite (including the 360-search parity set reported in the README).
- Property-based tests for nested strings/lists, large integers, empty values, division / invalid arithmetic, null handling, malformed ASTs and memory limits.
- Fuzz parser / FFI boundaries; never allow a malformed Python object to cause undefined behaviour or process abort.
- Run CI on Linux x86-64 and ARM64 where a runner exists; WebAssembly only where the module is supported.
- Benchmark candidate throughput and end-to-end solve rate separately. Report wall time, CPU time, memory and work.

**Gate:** exact differential parity on the supported grammar and at least one published, reproducible performance improvement under a matched baseline. If the compiled guide overhead erases the search gain, simplify or reduce guide invocation frequency.

## Phase 3 — Improve reachability and candidate selection (P2)

### Why

The latest program-by-example study shows that choosing among fits is not the central bottleneck by itself. A perfect choice among the eight lightest fits reaches only about 51.7% on the PROSE task set while the engine is about 43.7% and a language model was 76.1%. Therefore ranking fits has a limited ceiling. The system needs to make the correct program reachable in the first place.

### Implement

1. Expand the operation vocabulary where a task family demands it: constants extracted from examples, computed arguments, substring/slice operations, date and null operations, typed arithmetic and conditionals.
2. Add operation families with computed arguments. Example: infer a single `k` for `ADD(x, k)` from examples instead of treating `ADD_1` through `ADD_15` as unrelated operations.
3. Build a typed argument synthesiser that derives candidate constants from training examples only and records how each constant was generated.
4. Add program pieces / macro proposals to the proposer contract. A language model may suggest a piece, but NNPS must type-check, execute and independently verify it.
5. Add a reachability benchmark: for every test problem, report whether any fitting program found in the complete candidate pool is actually correct on the frozen forward set. Separate “not found” from “found but ranked incorrectly.”
6. Build a ranker over shortest fitting programs using prior evidence, grammar priors and disagreement-selected synthetic examples, but do not claim it solves the reachability gap.
7. Add active example acquisition: choose an unlabeled input on which current fitting candidates disagree most, ask for the correct output, then measure against random-row and fixed-order query controls.
8. Compare decision lists with exceptions to same-size decision trees and boosted trees. Keep the more interpretable form only when it has a measured benefit or a user requirement.
9. Add conditional programs / `if-else` only after a typed predicate language and sound execution semantics exist.

### Fit selection sketch

```python
def select_fit(candidates, *, prior, disagreement_inputs, verifier):
    eligible = [c for c in candidates if c.is_training_fit]
    ranked = []
    for candidate in eligible:
        score = prior.log_probability(candidate)
        score += disagreement_inputs.consistency_score(candidate)
        # The ranker does not see frozen forward-test outputs.
        ranked.append((score, candidate))
    return sorted(ranked, key=lambda item: (-item[0], item[1].complexity))
```

Do not treat agreement among candidates as truth: multiple wrong candidates can agree. The ranker must be calibrated on separate tasks and reported against the simple shortest-program / plain-weight baseline.

### Tests

- Constant generation never reads validation or test outputs.
- Computed argument inference returns the same argument under reordered training rows.
- New grammar operators have interpreter, serializer, type, and equivalence tests.
- The ranker is tested on tasks not used for feature/model selection.
- Active-example queries beat random queries under matched interaction count, and are evaluated on a fresh task set.
- Report reachability, selection accuracy and overall forward accuracy separately.

**Gate:** a pre-registered fresh set demonstrates a reproducible gain in the fraction of correct programs found, not merely a better score on candidates already in the pool.

## Phase 4 — Controlled self-improvement and reusable abstractions (P2/P3)

### Already present

The project has feature generation, guide retraining and library growth from found solutions. These should be retained as measured components, not described as an unrestricted self-rewriting system.

### Implement next

1. Combine library-as-actions with the strongest generated-feature guide, while retaining a no-library baseline.
2. Allow the library to grow over more rounds and longer programs, with deduplication, complexity and usage statistics.
3. Use task-aware library retrieval instead of loading every macro into every problem.
4. Generate candidate matching features from the task's operation vocabulary and choose them using training/validation data only.
5. Record all practice tasks, their sampling distribution, their cost and whether they are synthetic, mined or user-provided.
6. Add a budget-normalised self-improvement loop that compares equal total compute rather than equal rounds only.
7. Implement gated self-rewriting only in an isolated branch of the search grammar. The system must prove the rewrite preserves semantics over a finite domain, or use a solver / exhaustive check where the domain permits it. Otherwise label the rewrite heuristic and never use it as a sound pruning rule.
8. Preserve all old models, libraries and checkpoints with immutable version IDs; new training cannot silently overwrite the evidence used by a previous result.

### Tests

- Same task and seed, same library and guide, same search results.
- Library-disabled runs reproduce baseline search behaviour.
- Macro expansion has bounded depth, no recursive cycles and a measurable complexity cost.
- A rewrite is accepted as sound only after an independent equivalence check.
- Any unverified rewrite is prevented from pruning or replacing the original program.
- Ablations isolate guide learning, feature generation, library reuse, practice tasks and their interactions.
- Compare equal-compute final solve rate, not only intermediate learning curves.

**Gate:** the self-improvement loop improves a fresh test pool at a fixed total resource budget; gains must replicate across pools and not arise solely from additional executions.

## Phase 5 — Sequence modelling, drift and structured perception (P3)

### Implement

1. Test `ctxmix.c` on ARM hardware in addition to x86-64 and WebAssembly; compare exact output and bitstream parity.
2. Port the composite side-context features from the Python implementation and verify the integer C path against the float reference.
3. Allow the feature-search system to generate side contexts; keep only those that improve held-out log-loss.
4. Add a time-ordered online adaptation mode for payment / event streams. It must use only data available at the time and log all state changes.
5. Add decision-list and exception-rule evaluation for fraud-like tasks.
6. Add a second real dataset such as a genuinely time-ordered sensor or intrusion dataset, with access permission and a frozen protocol.
7. For time-series classification, provide an explicit signal-operation vocabulary (FFT, filtering, windows, peaks, onset and summary operators) and compare generated features plus trees with ROCKET and a neural baseline on raw series.
8. Treat images/audio as a later extension. First provide a meaningful vocabulary and check; a neural perception encoder may provide objects/tokens, but that hybrid must be labelled as such.

### Tests

- x86-64 / ARM / WASM differential bit-exact tests where intended.
- Streaming evaluation that prevents future observations from influencing past predictions.
- Drift tests with abrupt and gradual changes; report adaptation latency and false alarms.
- Generated side contexts selected on validation must be tested on a new time interval.
- Baselines are trained on the same data windows and compute budget.
- Real-data results include licences, data provenance, missingness and privacy review.

**Gate:** at least one second real dataset or time-series benchmark demonstrates a predeclared improvement over standard baselines without test leakage.

## Phase 6 — Complete the SCIENTIA-X scientific inference and experiment loop (P1/P2)

This phase is distinct from adding more proposers. The goal is to make the current archive, experiment planner and likelihood models reliable enough to support real adapters.

### 6.1 Unified scientific problem and hypothesis contracts

Introduce versioned, immutable domain contracts. Keep `core.py` stable while adapters migrate incrementally.

```python
@dataclass(frozen=True)
class ScientificProblem:
    problem_id: str
    domain_id: str
    schema_version: int
    training_data_digest: str
    variables: tuple[str, ...]
    units: dict[str, str]
    constraints: tuple[str, ...]
    metadata: dict[str, object]

@dataclass(frozen=True)
class ScientificHypothesis:
    hypothesis_id: str
    representation: object
    prior: float
    grammar_digest: str
    provenance: dict[str, object]

@dataclass(frozen=True)
class PredictedOutcome:
    outcome_support: tuple[object, ...]
    probabilities: tuple[float, ...]
    calibration_id: str
    predictive_model_digest: str
```

Contracts must validate finite values, normalized probabilities, stable IDs, units, domain and schema versions. Priors and likelihoods must carry provenance and calibration identifiers.

### 6.2 Expand experiment costs beyond one scalar

Current EIG-per-cost is a useful baseline, but one scalar supplied by an adapter can hide differences between time, money, sample count, compute, instrument availability and destructive experiments.

Implement a `ResourceVector` containing declared resource dimensions and limits. Provide:

- Feasibility filtering against hard caps.
- A configurable scalarisation for a particular protocol, with weights frozen before evaluation.
- Pareto-front reporting for experiments that trade time, cost, sample count and information.
- A clear distinction between resource usage measured after execution and resource estimates used for planning.

Do not call a scalarised ratio globally optimal. Keep the existing EIG-per-cost path as a baseline arm.

### 6.3 Improve categorical and multi-step planning

- Retain the current exact bounded dynamic programme for small categorical problems.
- Add instrumentation for state count, branching factor, memoisation hit rate, memory and node cap.
- Add branch-and-bound or admissible bounds only when their correctness is established.
- Add deterministic cache keys over hypothesis posterior, likelihood model, experiment set, remaining resource vector and planner version.
- Maintain fail-closed behaviour at the node cap.
- Compare against random, fixed schedule, one-step greedy EIG and receding-horizon EIG.

### 6.4 Likelihood uncertainty and calibration

Categorical Dirichlet likelihood uncertainty is implemented, but the code does not autonomously calibrate an adapter. Extend the system with a calibration protocol rather than inventing concentration parameters in the proposer.

Implement:

- Calibration records tied to held-out calibration data and a model digest.
- Reliability diagrams, log score, Brier score and expected calibration error where meaningful.
- Posterior predictive checks and sensitivity to prior concentrations.
- Calibration drift detection when new observations arrive.
- Explicit invalidation / supersession events when a calibration changes.

For continuous models, keep the present correlated `(mean, log_sigma)` particle model as a baseline. Extend in this order:

1. Validate present exact and interval-censored scalar path and replay.
2. Add robust/heavy-tailed likelihood options (for example Student-t) as separate likelihood families.
3. Add multivariate outcomes with correlated residual covariance.
4. Add uncertainty in unknown covariance parameters.
5. Add time-series likelihoods with serial correlation and drift.
6. Add missing-not-at-random / interval / detection-limit censoring only with an explicit observation model.

For each family, add parameter-recovery simulations, posterior coverage, predictive coverage, simulation-based calibration, effective sample size, particle diversity, sensitivity analysis and failure diagnostics. A high ESS alone does not demonstrate posterior accuracy.

### 6.5 Independent transformation verification

Current lineage records derivations and keeps proposer equivalence claims `UNVERIFIED`. The exact polynomial verifier is limited to rational polynomial identities.

Implement an independent verifier registry:

```python
class DomainVerifier(Protocol):
    verifier_id: str
    verifier_version: str

    def verify_equivalence(self, left, right, domain_context) -> VerificationResult:
        ...
```

Add typed outcomes `VERIFIED_EQUIVALENT`, `NOT_EQUIVALENT` and `UNRESOLVED`, plus certificate digest, grammar/domain digest, assumptions, resource cap and verifier provenance. Only an independently run verifier can append a verification receipt. A receipt must not overwrite the original proposer claim.

Extend in this order:

- Polynomial identity under a typed variable and dimension environment.
- Rational functions with explicit denominator non-zero conditions.
- Simple differential / difference equations under stated boundary conditions.
- Conservation and invariant checks for chemistry and dynamics.
- Circuit equivalence for the declared QPhase gate subset.
- Other domain equivalence only when the semantics can be stated and independently checked.

A numerical near-match is not exact equivalence. Report the tolerance, domain and test points, and classify it as numerical evidence.

### 6.6 Closed-loop scientific discovery runner

Build a runner that coordinates the current components without collapsing their responsibilities:

```python
def run_discovery(problem, adapter, proposers, proposal_memory, archive, verifier, policy):
    manifest = freeze_run_manifest(problem, adapter, policy)
    batches = [p.propose(problem, budget=policy.proposal_budget,
                         seed=manifest.seed_for(p.id)) for p in proposers]
    for batch in batches:
        proposal_memory.archive_batch(batch)

    candidates = merge_without_erasing_provenance(batches)
    hypotheses = adapter.to_hypotheses(candidates)
    archive.register_hypotheses(hypotheses)

    preliminary = adapter.check_training_fit(candidates, problem.training_data)
    experiments = adapter.propose_discriminating_experiments(hypotheses, preliminary)
    plan = archive.plan_experiments(experiments, policy.experiment_budget)

    # Actual experimental results are supplied by an authorised experiment runner.
    # The planner itself must not fabricate or silently simulate observations.
    receipts = collect_authorised_observations(plan, adapter, policy)
    for receipt in receipts:
        archive.observe(receipt)

    verification = verifier.verify_candidates(candidates, problem.domain_context)
    forward = frozen_forward_test(candidates, manifest.forward_test_id, verification)
    return assemble_auditable_evidence_package(
        manifest, batches, plan, receipts, verification, forward
    )
```

The function is an orchestration sketch. The final implementation should use explicit typed interfaces, durable event transactions and process/resource isolation. The forward-test function must be callable only by the evaluation service after the manifest and candidate IDs are frozen.

### 6.7 Proposer allocation: no superiority claim until replicated

The existing Beta-Thompson allocator is context-scoped and logs its decisions. The actual-proposer allocation experiment yielded 11 versus 8 forward-test passes over 144 paired tasks, but its paired 95% bootstrap interval included zero. It does not establish superiority.

Therefore:

- Keep fixed equal allocation as the default.
- Preserve the adaptive policy as an experimental arm.
- Preregister a larger fresh-pool replication with the same proposer versions, task strata and resource definitions.
- Include an equal-work baseline, a fixed schedule, random allocation and adaptive allocation.
- Measure reward delay, credit assignment, duplicate candidates, overhead and restart parity.
- Report per-domain and per-task-family effects, not only one aggregate.
- Promote adaptive allocation only if the predeclared criterion passes and the effect replicates.

### Tests

- Exact categorical examples with known posterior and EIG.
- Impossible observations reject without state change.
- Duplicate IDs are idempotent only when payload content is identical.
- Multi-step planner matches brute-force exhaustive search on small cases.
- Node-cap exhaustion returns `UNRESOLVED_SEARCH_BUDGET` and no partial policy.
- Calibration tests recover known probabilities on simulation and expose intentionally miscalibrated adapters.
- Continuous parameter-recovery / posterior-coverage tests under multiple seeds.
- Independent verifier tests include wrong certificates and unsupported grammar.
- End-to-end runner never reads frozen forward data during proposal or allocation.
- Restart/resume is bitwise or contractually equivalent under the declared deterministic model.

**Gate:** all current SCIENTIA-X tests pass; the replay blocker is repaired; new calibration and inference families pass pre-registered simulation-based tests; the closed-loop runner preserves strict separation between proposal, observation, verification and forward test.

## Phase 7 — Make the scientific adapters empirically credible (P2/P3)

### 7.1 Shared adapter lifecycle

Every domain adapter must implement the same sequence:

1. Ingest and validate raw data.
2. Record provenance, licences, schema, units, measurement conditions and digest.
3. Split data into training, calibration/validation and frozen forward-test partitions before model selection.
4. Generate candidate hypotheses using declared grammar/proposers.
5. Fit only parameters allowed by the protocol.
6. Produce predictive distributions, including measurement noise and censoring where appropriate.
7. Propose experiments that distinguish current hypotheses.
8. Independently verify structural / physical constraints.
9. Evaluate on frozen forward data.
10. Replicate on independent data, specimens, instrument batches or implementations.
11. Emit a versioned evidence package and explicit unresolved limitations.

### 7.2 Noise and calibration repair

The current cross-science check identified a central weakness: some adapters use a fixed tolerance (for example, a fixed share of observed spread) rather than estimating noise from the measurement process. Independent Gaussian noise was used in the planted tests, which is not representative of all real measurements.

Implement:

- Replicate-aware noise estimation where replicate measurements exist.
- Heteroscedastic residual models when variance depends on input or measurement scale.
- Robust residual diagnostics for outliers and heavy tails.
- Correlated-error models when points share instrument, specimen, batch or calibration error.
- Grouped/chronological validation splits to avoid shared-error leakage.
- Per-variable scaled residuals so low-variance outputs are not ignored by pooled error.
- A separate “indistinguishable within current measurement resolution” result when two mechanisms cannot be discriminated.

### 7.3 Adapter-specific work

| Adapter | Required implementation / test before a strong scientific claim |
|---|---|
| Scalar polynomial equations | Add non-polynomial proposer strategies and numeric constant fitting; compare against symbolic regression / sparse regression on the same synthetic and public data; test noise calibration and held-out generalisation |
| Polynomial dynamics | Test on independently sourced measured trajectories; handle latent variables, delays, irregular sampling, conserved quantities and correlated errors |
| Mass-action chemistry | Enforce stoichiometry, positivity, conservation and dimensional units; calibrate reaction rates; test against measured kinetics and independent mechanism tools |
| Generalised Lotka–Volterra | Include uncertainty, identifiability and sparse interaction structure; test on measured ecological time series with chronological holdout |
| Molecular reaction graphs | Compare graph hypotheses with independent chemistry software / datasets; validate charge, valence, atom balance, stereochemistry and thermochemical constraints |
| MS/MS spectrum-first discovery | Require instrument-specific calibration, isotope/adduct handling, blind spectra, independent library comparison and replicate spectra; include false discovery controls |
| Single-step product-graph generation | Test atom mapping, product validity and reaction-class generalisation on a blind reaction dataset; account for reaction conditions and uncertainty |
| Multi-step pathway search | Check intermediate stability, mass/charge balance, cycle handling, path uncertainty and independent route validation; compare against established pathway tools |
| Materials discovery | Include uncertainty in descriptors and target measurements; validate on independent structures / sources; use real calculation or experimental evidence; separate near-degenerate descriptor explanations |

No adapter should be promoted solely because it can recover a planted equation from data generated by the same model family.

### Tests

- Each adapter gets a preregistered benchmark with a named comparator.
- Training / validation / forward-test split is generated and frozen before parameter tuning.
- Negative controls include no-signal targets, wrong-family data and variables irrelevant to the true mechanism.
- Noise tests include the nominal model, model mismatch, outliers, drift and correlated noise.
- Report candidate coverage, false discoveries, calibration, predictive error, constraint violations and abstention rate.
- A result must be reproduced by an independent run and, where possible, an independent implementation or dataset.

**Gate:** no cross-science adapter is described as empirically validated until it passes a fresh-data protocol with an independent comparator and an appropriate referee.

## Phase 8 — QPhase and QEC-X validation and extension (P2/P3)

### QPhase

Current bounded CNOT-dihedral-style search is an experimental proposal engine, not a complete quantum compiler.

Implement in order:

1. Correct global-phase equivalence handling. The current referee counts global phase as a difference; this must be fixed and tested before broader claims.
2. Define explicit gate-set profiles and cost functions: gate count, depth, two-qubit count, native-gate cost, connectivity/routing and error-weighted cost.
3. Add more gate families only with exact semantics and independent verifier support.
4. Add measurement, rotations, controlled operations, noise and hardware-specific constraints as separately versioned grammar extensions.
5. Keep equivalence proofs separate from optimality. A Z3-UNSAT equivalence proof does not establish that no shorter circuit exists.
6. Benchmark against established circuit optimizers on the same circuits, gates, hardware model and resource limits.
7. Test circuit-width and scaling limits; return `UNRESOLVED` when the proof budget is exhausted.

Tests:

- Global phase, inverse pairs, commuting transformations and known identities.
- Exact statevector / unitary comparison on small circuits and independent simulator comparison.
- C/Python/Z3 parity for all supported gates.
- Resource-cost accounting and routing estimate tests.
- Registered comparisons against at least one established circuit optimizer.

### QEC-X

Current work includes bounded CSS/subsystem algebra, some non-CSS reference checks, idealised decoding, circuit-noise simulation, BP+OSD / graphlike MWPM baselines and a temporal repeated-round path. The repeated-round work was previously repaired after an earlier circuit-measurement defect. Keep its explicit limitations visible.

Implement in order:

1. Add preparation circuits and noisy final readout rather than relying on idealisations.
2. Implement direct two-qubit gauge-operator measurements for the relevant subsystem family.
3. Add at least a second code distance / size so scaling claims can be tested.
4. Validate detector-model construction and logical observables against an independent simulator.
5. Expand non-CSS, subsystem and qLDPC synthesis only when an independent algebraic verifier exists.
6. Add leakage-aware decoding and correlated/crosstalk noise models.
7. Calibrate noise from published or measured device data; compare decoders at identical noise models and resources.
8. Run threshold / finite-size scaling studies with preregistered code families, decoders, noise channels and failure metrics.
9. Seek independent replication and novelty review before making a discovery claim.

Tests:

- Exhaustive small-code algebra and symplectic commutation.
- Independent circuit simulation and detector-model cross-checks.
- Fault-injection coverage of every circuit location and logical observable.
- Noisy preparation and readout tests.
- Decoder comparisons with equal syndromes, noise and runtime budgets.
- Multiple code distances and noise points with confidence intervals.
- Explicit leakage/crosstalk tests when those models are enabled.

**Gate:** no threshold, scaling, optimality or hardware-readiness claim without multiple sizes, independent simulation and a preregistered comparative study.

## Phase 9 — LLM / external proposer integration under strict isolation (P3)

### Why

The current proposer hooks have been exercised with hand-written seeds and weights, but no real language-model endpoint is integrated. Recent PROSE results also show that a model can be substantially stronger than the current synthesiser on some tasks. The useful experiment is not to let the model replace NNPS; it is to test whether external proposal improves candidate reachability while the search, tests and verifier remain independent.

### Implement

1. Define an optional `ExternalProposer` adapter that receives only the problem statement, approved training examples, operation descriptions and resource budget.
2. Request structured proposals: operations, constants, subprogram pieces, candidate ASTs or test suggestions—not free-form executable code as the default interface.
3. Validate response schema, grammar, types and size before execution.
4. Execute all model-supplied code only in a disposable, unprivileged process/container with CPU, memory, filesystem, network and wall-time restrictions. The current proposal filter is not a security boundary.
5. Do not grant the proposer access to hidden forward-test examples, validation labels beyond the declared protocol, ledger write credentials or verifier implementation internals.
6. Record model/provider/version, prompt/template digest, sampling parameters, token cost, response digest and validation outcomes.
7. Compare four arms: NNPS alone, model proposals alone, model proposals plus NNPS search, and the same model with a fair code-generation-and-test budget.
8. Test whether model output improves **reachability** (whether a correct candidate enters the candidate pool) separately from fit ranking and forward accuracy.
9. Keep an entirely non-neural baseline and report when the hybrid is no longer strictly non-neural.

### Proposer sketch

```python
class ExternalProposer:
    def propose(self, problem, *, training_examples, operation_schema, budget):
        request = build_structured_request(
            problem=problem,
            examples=training_examples,
            operations=operation_schema,
            max_tokens=budget.max_tokens,
        )
        raw = self.client.generate(request)
        parsed = parse_strict_json(raw)
        candidates = [validate_ast(item, operation_schema) for item in parsed["candidates"]]
        return ProposalBatch(
            proposer_id=self.proposer_id,
            candidates=tuple(candidates),
            provenance=make_model_provenance(raw, request, self.config),
        )
```

The actual implementation must use the approved client integration and the repository's existing configuration patterns; this pseudocode intentionally omits credentials and network setup.

### Tests

- Malformed and adversarial model responses cannot escape schema validation.
- No candidate has access to the frozen test set.
- Sandbox escape tests and resource-limit tests.
- Deterministic replay of stored responses without a new model call.
- Model version changes produce a new proposer identity/config digest.
- Compare candidate reachability, unique coverage, verifier pass rate, wall time and token cost.
- Model-produced code is tested against a fair code-writing baseline under the same sandbox and compute budget.

**Gate:** a pre-registered fresh-task result shows a reproducible improvement over NNPS-only search without compromising isolation or evidence integrity.

## Phase 10 — Packaging, deployment and engineering debt (P3)

### Implement

1. Remove development-machine absolute paths. All scripts should derive repository-relative paths or accept explicit data paths.
2. Audit settings and configuration fields; remove, implement or clearly deprecate options that are not read.
3. Check all C allocation / size arithmetic and error paths. Ensure every allocation is checked before dereference and all failure paths release owned memory.
4. Add and verify a clear open-source licence and third-party dependency notices before any commercial distribution.
5. Modernise packaging and pin reproducible dependency sets for benchmark environments.
6. Make benchmark scripts discoverable by stable protocol IDs rather than script numbering that drifts.
7. Generate charts / machine-readable summary tables for the README from immutable result files.
8. Add artifact manifests for every confirmatory run: repository SHA, protocol digest, dependency lock, data digest, seed list, command, machine details, results and interpretation.
9. Keep large external datasets outside Git where required, but provide reproducible acquisition instructions and checksums.
10. Add a small end-to-end install / run / replay smoke test on a clean environment.

### Tests

- Build from a clean clone without local environment paths.
- `pip install .` and editable install both work.
- Wheel / sdist include the required package data and omit private or unlicensed datasets.
- C/Rust memory and allocation tests run under sanitizers where available.
- Benchmark manifests can be replayed and compared with recorded digests.
- Linux x86-64 and ARM test matrix; WASM tests where supported.

**Gate:** reproducible clean installation and an auditable release artifact.

---

## 6. Research foundations and how they should influence implementation

The project uses public research as design input. That does not mean every component is copied from a paper, that all related work was conducted at top AI companies, or that the architecture is a reproduction of one research system. Some work is direct implementation of established mathematics; some is adaptation; some is original engineering; some is an experiment that may be rejected.

| Public work / method | Relevant design lesson | Planned use in NNPS / SCIENTIA-X | What must not be claimed |
|---|---|---|---|
| Dechter et al., *Exploration-Compression* (IJCAI 2013) | Alternate search with compression / reusable abstractions | Guide learning and library growth | Not proof that the combined project is novel or globally self-improving |
| Ellis et al., *DreamCoder* (PLDI 2021) | Jointly improve search guidance and reusable program library | Compare the existing non-neural loop with learned guides and library actions | NNPS does not reproduce DreamCoder's neural guide or claim to exceed it generally |
| Menon et al. (ICML 2013), Euphony (PLDI 2018) | Non-neural learned clues and probabilistic program grammars | Search-guide and grammar priors | These are design precedents, not a provenance claim for every current guide |
| Odena & Sutton, property signatures (ICLR 2020); BUSTLE (ICLR 2021) | Program-derived properties can guide synthesis; intermediate values matter | Generated state features and bottom-up search | NNPS's feature extraction and ranking details differ; performance must be remeasured |
| CrossBeam (ICLR 2022); ExeDec (ICLR 2024) | Execution-guided synthesis and learned search over intermediate values | Candidate/value ranking and state-aware search comparisons | Not evidence that current NNPS solves all problems those systems target |
| Popper (Cropper & Morel, 2021) | Learn constraints from failed candidates | Sound failure-derived pruning where proof conditions permit | Heuristic failure patterns must not be advertised as sound constraints |
| Salimans et al., OpenAI Evolution Strategies (2017) | Derivative-free optimisation can search policy / parameter spaces | Optional evolution-strategy proposer arm | Not evidence that an ES component is already implemented or superior |
| Helmuth & Spector, lexicase selection (2015) | Select programs by performance on cases rather than only aggregate fitness | Independent evolutionary proposer arm | Not a replacement for independent verification |
| Shannon (1948), Lindley (1956), Chaloner & Verdinelli (1995) | Entropy and expected information quantify uncertainty and experiment value | EIG, Bayesian experimental design and multi-step experiment choice | EIG is conditional on the supplied likelihood model; it does not guarantee scientific truth |
| Haber & Stornetta (1991) | Cryptographic chaining can make record alteration detectable | Historical precedent for append-only evidence chaining | SQLite hash chaining is not tamper-proof against a privileged owner replacing the database |
| AlphaTensor (Nature 2022), AlphaDev (Nature 2023) | Algorithm discovery can be assessed with independent correctness and performance checks | Later challenger benchmarks and algorithm-discovery evaluation | They are benchmark inspiration, not direct sources of current code |
| ROCKET and related time-series feature methods | Random / fixed signal transforms can be strong low-cost baselines | Signal vocabulary + generated features against ROCKET and neural models | Does not establish general image/audio understanding |
| Classic pattern-database search | Abstract states and dynamic programming can estimate distance to a goal | Proposed abstract-state transfer-matrix heuristic | A learned estimate is not an admissible lower bound unless proved |

### 6.1 Source provenance classifications

Every new architectural item should be entered into `docs/prior_work.md` using one of these labels:

- **Direct implementation:** the algorithm is implemented as described, with deviations recorded.
- **Adaptation:** the mechanism is changed for this codebase, domain or resource regime.
- **Benchmark inspiration:** the work motivates a comparison or evaluation, not the current implementation.
- **Established mathematical method:** a standard mathematical/statistical operation such as Bayesian updating or entropy.
- **Original engineering:** code structure, integration, APIs, optimisations or workflow created for this project.
- **Unverified lead:** an idea not yet implemented or tested.

Do not claim classified-programme origins. Publicly available papers, patents, declassified reports and source code can be cited with exact provenance. A researcher's employer, security clearance, rumour or association with a government lab does not establish that a component came from classified work. If a public declassified source is used, cite the source itself and identify exactly which method it informs.

---

## 7. Test strategy: software correctness and research validity are different gates

### 7.1 Software correctness gates

These tests answer: “Does the implementation follow its declared contract?”

- Unit tests for deterministic functions, schemas, serializers and invariants.
- Property-based tests for grammar, numeric bounds, idempotency, ordering and invalid inputs.
- Differential tests across Python, C, Rust, Z3 and independent simulators.
- Ledger replay and tamper tests.
- Concurrency and stale-writer tests.
- Checkpoint restart parity tests.
- Resource-limit tests for CPU, memory, wall time, allocations and search nodes.
- Fuzz tests for untrusted ASTs, model proposals and persisted payloads.

### 7.2 Research-validity gates

These tests answer: “Does the method improve the intended scientific/search outcome?”

Every confirmatory study should freeze:

- Hypothesis and pass / fail / inconclusive criteria.
- Training, validation and forward-test data identifiers.
- Task generator or real-data acquisition protocol.
- Baselines and their versions.
- Search grammar, model settings and compute budgets.
- Seed list and sample size.
- Primary metric and uncertainty interval method.
- Multiple-comparison handling where relevant.
- Stopping rule and treatment of failed / unresolved candidates.

Every result report must include negative results, failed runs, missing data, skips, resource use and deviations from protocol.

### 7.3 Required comparison arms

For most NNPS search studies:

1. Blind enumeration / shortest-first baseline.
2. Existing NNPS guide and search.
3. New mechanism enabled.
4. New mechanism ablated or disabled.
5. Strong published or established baseline where a fair runnable implementation exists.
6. Optional neural / LLM baseline when the claim concerns non-neural versus neural or hybrid performance.

For experiment design:

1. Random experiment choice.
2. Fixed predeclared schedule.
3. Greedy one-step EIG.
4. Receding-horizon greedy EIG.
5. Exact bounded multi-step planner.
6. Cost- and uncertainty-aware variants.

For scientific adapters:

1. Known-generating-model recovery where appropriate.
2. No-signal / irrelevant-variable negative controls.
3. Wrong-family / out-of-distribution data.
4. Established domain baseline.
5. Independent verifier / simulator.
6. Frozen real-data or externally generated holdout.

### 7.4 Statistical reporting

- Use paired comparisons when the same tasks are evaluated by multiple arms.
- Report absolute difference and confidence interval, not only percentage improvement.
- Preserve task-level outcomes and seeds; do not report only an average.
- Define practical margins before looking at test results.
- Treat a confidence interval crossing the predeclared null / margin as inconclusive, not as proof of parity or a win.
- Separate exploratory development results from confirmatory results.
- Replicate positive findings with new seeds and, where practical, a new task pool or independent data source.

---

## 8. Execution order and deliverables

### 8.1 Immediate first batch — no new algorithm before this is green

1. Reproduce the `continuous.py` event-3 replay failure.
2. Add field-by-field replay diagnostics in a temporary test helper; do not add nondeterministic debug output to production.
3. Fix canonical snapshot restoration and digest semantics while preserving tamper detection.
4. Add regression coverage for two observations on different experiments and for small numerical perturbations.
5. Re-run the complete core workflow command and QPhase/scientific workflow.
6. Reconcile the earlier evolutionary checkpoint traceback against the exact CI SHA and imported module path.
7. Only then proceed to Phase 1.

**Immediate targeted command:**

```bash
cd src
python -m pytest \
  test_scientia_x_continuous.py::test_persistent_archive_updates_hypothesis_and_parameter_posteriors_and_replays \
  test_scientia_x_continuous.py::test_persistent_archive_replays_across_small_likelihood_roundoff \
  test_scientia_x_continuous.py::test_archive_rejuvenation_is_chronological_persistent_and_replayable \
  -q -rs
```

### 8.2 Required core CI command

Run the exact repository CI test set from `src/` (update it only through a deliberate workflow change):

```bash
cd src
python -m pytest \
  test_xe.py test_sx.py test_strings.py test_cmx.py test_superopt.py \
  test_hybrid_all.py test_nnps.py test_scientia_x.py \
  test_scientia_x_benchmark.py test_scientia_x_adaptive.py \
  test_scientia_x_uncertainty.py test_scientia_x_proposers.py \
  test_scientia_x_verification.py test_scientia_x_memory.py \
  test_scientia_x_allocation.py test_scientia_x_real_allocation.py \
  test_scientia_x_evolutionary_checkpoint.py test_scientia_x_continuous.py \
  -q -rs
```

Then run the broader suite:

```bash
cd src
python -m pytest -q -rs
```

The broader suite may include optional research dependencies or external datasets. Every skip must be expected, documented and distinguishable from a missing CI step.

### 8.3 Scientific and QPhase workflow

Run the workflow's exact commands from the current `.github/workflows` definitions. The inspected CI workflow compiles `src/scientia_x` and the `scripts/run_scientia_x_*.py` runners from the repository root. The core tests run from `src/`. At minimum, use the same working directories:

```bash
# Repository root
python -m compileall -q src/scientia_x \
  scripts/run_scientia_x_benchmark.py \
  scripts/run_scientia_x_adaptive_benchmark.py \
  scripts/run_scientia_x_uncertainty_benchmark.py \
  scripts/run_scientia_x_proposer_benchmark.py \
  scripts/run_scientia_x_allocation_benchmark.py \
  scripts/run_scientia_x_real_allocation_benchmark.py \
  scripts/run_scientia_x_evolutionary_checkpoint_benchmark.py \
  scripts/run_scientia_x_continuous_benchmark.py \
  scripts/run_scientia_x_continuous_rejuvenation_benchmark.py

# From src/; use the exact test list in the workflow for CI parity
cd src
python -m pytest test_scientia_x*.py -q -rs
python -m pytest test_qphase*.py test_qec_x*.py test_constructive_qec*.py -q -rs
```

The QPhase/QEC-X test glob is a local broad check; the authoritative workflow may also invoke benchmark scripts and must be inspected before committing.

### 8.4 Sequence for implementation batches

| Order | Batch | What is delivered | Must pass before next batch |
|---:|---|---|---|
| 0 | CI / replay repair | Deterministic ledger replay and clean CI baseline | Core + scientific/QPhase workflows green |
| 1 | State-aware NNPS integration | `distsearch` / `genrel` accessible through `System`, regression tests and fresh benchmark | Old regressions preserved; new study passes predeclared criteria |
| 2 | Compiled hot path | PyO3/Rust differential engine and performance report | Full semantic parity and reproducible speed test |
| 3 | Reachability and grammar | Computed arguments, candidate reachability, fit ranker, active examples | Fresh tasks show improvement in correct-program coverage |
| 4 | Self-improvement | Library + generated features + budget-matched loop | Equal-compute replicated gain |
| 5 | Sequence / signal work | ARM context mixer, adaptive stream and signal benchmark | Fresh real/time-series validation |
| 6 | SCIENTIA-X inference | Calibration, multidimensional costs, continuous models and closed-loop runner | Simulation-based calibration, replay and integration tests |
| 7 | Real scientific adapters | Independent data and verifiers | Registered real-data study per adapter |
| 8 | QPhase / QEC-X extensions | Expanded semantics, circuits, scaling and external checks | Independent simulator and registered comparative test |
| 9 | LLM proposer | Sandboxed model proposal arm | Isolation tests and pre-registered reachability result |
| 10 | Packaging / release | Clean install, licence, manifests and reproducibility | Clean environment and release checks |

---

## 9. One-PR delivery and change management

The preferred delivery model for the current implementation cycle is **one consolidated PR**, with logical commits inside that PR. Do not open parallel PRs for the same work and do not split the NNPS and SCIENTIA-X scope into unrelated branches. Keep APEDP changes out of this PR.

Recommended commit sequence inside the one PR:

1. `fix(scientia-x): make continuous event replay deterministic`
2. `test(scientia-x): cover replay, tampering and restart edge cases`
3. `feat(nnps): integrate state-aware search into System`
4. `test(nnps): register matched-budget state-search benchmark`
5. `perf(nnps): add Rust engine behind stable Python API`
6. `feat(nnps): add computed-argument and reachability proposals`
7. `feat(scientia-x): add calibrated likelihood and resource contracts`
8. `feat(science): add adapter validation and evidence packages`
9. `test(qphase,qec): add independent simulator and scaling protocols`
10. `docs: publish implementation status and reproducibility manifests`

If the total change becomes too large to review safely, stop at a phase boundary and ask before creating a second PR. Do not silently create more PRs. The working specification can remain the long-lived backlog while each implementation increment is reviewed and tested in the same planned branch, provided repository policy permits that workflow.

### PR completion checklist

- [ ] The head SHA is recorded in the PR description and test report.
- [ ] The failed core workflow is repaired, not bypassed.
- [ ] Both required GitHub Actions workflows pass on the final head SHA.
- [ ] All new tests are included in CI.
- [ ] All protocol changes are preregistered before confirmatory test runs.
- [ ] No held-out data or result has entered model selection.
- [ ] All new code paths have documented budgets and stop reasons.
- [ ] All claimed equivalence / validation results have independent receipts.
- [ ] No APEDP package import, shared database or shared governance path was introduced.
- [ ] `docs/open_questions.md`, `docs/prior_work.md`, the README and test commands are updated.
- [ ] New limitations and negative results are documented.

---

## 10. Definition of done

A work item is not complete merely because the code is merged or a unit test passes. Use these completion states:

| State | Meaning |
|---|---|
| `PLANNED` | Identified in this specification; not implemented |
| `IMPLEMENTED_UNTESTED` | Code exists but the full declared test has not passed |
| `SOFTWARE_VERIFIED` | Contract and regression tests pass; no research-performance claim follows automatically |
| `BENCHMARKED_EXPLORATORY` | Measured on development or exploratory tasks, not confirmatory |
| `CONFIRMATORY_PASS` | Pre-registered criteria passed on fresh held-out tasks/data |
| `REPLICATED` | Confirmatory result reproduced on independent seeds/data/implementation as specified |
| `INCONCLUSIVE` | Available evidence does not settle the registered question |
| `FAILED` | A predeclared criterion was not met |
| `UNRESOLVED` | The method or proof could not complete within its declared limits |

Every feature in the status register should list: code path, owner module, protocol ID, test file, latest tested commit SHA, CI run IDs, evidence artifact and limitations. The report must never use “done” for a feature that is only `IMPLEMENTED_UNTESTED` or `BENCHMARKED_EXPLORATORY`.

### Final target

The desired end state is not “the most algorithms in one repository.” It is a coherent, resource-governed platform in which:

- A fast and tested NNPS search engine can propose and execute candidate programs.
- Independent guides and proposers compete under fair, recorded budgets.
- Search history and scientific evidence are durable and replayable.
- SCIENTIA-X can maintain competing hypotheses, quantify uncertainty and select discriminating experiments.
- Domain adapters express units, noise, constraints and predictive models explicitly.
- Independent referees can verify or reject candidates, and can abstain when evidence is insufficient.
- Frozen forward tests and replication prevent the system from validating itself.
- Optional LLM proposals can improve reachability without becoming the judge or compromising data isolation.
- QPhase / QEC-X claims remain bounded by their formal grammar, simulator and hardware evidence.
- Every source, adaptation, experiment and negative result has traceable provenance.

This is the order in which the system should be built and tested. The first implementation action is the current event-3 continuous replay failure; new architecture work starts only after the baseline is trustworthy.

---

## 11. Repository references inspected for this specification

- [README.md](https://github.com/psalmprax/non-neural-program-search/blob/work/scientia-x-foundation/README.md)
- [docs/open_questions.md](https://github.com/psalmprax/non-neural-program-search/blob/work/scientia-x-foundation/docs/open_questions.md)
- [docs/scientia-x.md](https://github.com/psalmprax/non-neural-program-search/blob/work/scientia-x-foundation/docs/scientia-x.md)
- [docs/scientific-platform.md](https://github.com/psalmprax/non-neural-program-search/blob/work/scientia-x-foundation/docs/scientific-platform.md)
- [docs/prior_work.md](https://github.com/psalmprax/non-neural-program-search/blob/work/scientia-x-foundation/docs/prior_work.md)
- [PR #9](https://github.com/psalmprax/non-neural-program-search/pull/9)
- [Core workflow run 48191967904](https://github.com/psalmprax/non-neural-program-search/actions/runs/48191967904)
- [Scientific / QPhase workflow run 48191968037](https://github.com/psalmprax/non-neural-program-search/actions/runs/48191968037)

The repository documentation is the primary source for existing implementations, study results and acknowledged gaps. The research references are linked in `docs/prior_work.md` and `docs/scientia-x.md`; each new mechanism should be added to that register with a precise description of what it contributes.
