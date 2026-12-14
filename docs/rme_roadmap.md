# RME — Recursive Mathematical Evolution (research TODOs)

RME complements RDTE; it does not replace RDTE V.1 validation. Use explicit, typed, replayable mathematical derivations rather than natural-language chain-of-thought or a neural recurrent architecture. Algorithmic recurrence alone is not evidence of recursive self-improvement (RSI).

## Ordered research gates

- [ ] **RME I — Proof-carrying reasoning graph (PCRG).** Typed nodes for assumptions, evidence, candidate hypotheses, transformations, counterexamples, costs, uncertainty, certificates and dependency hashes. Distinguish exact proof, conditional statistical evidence and unresolved hypotheses. Validate graph acyclicity within each generation; replay topologically; reject missing, tampered, cyclic or unverified dependencies. Branch competing hypotheses; preserve failed branches and provenance.
- [ ] **RME II — Persistent recurrent mathematical state.** Versioned immutable snapshots, deterministic transition/replay, atomic persistence, schema migration, authenticated evidence pins, crash recovery, rollback and bounded memory. State transition S(t+1)=Phi(t)(S(t), E(t), O(t)).
- [ ] **RME III — Obstruction-driven reasoning recurrence.** Typed failures, counterexamples, resource failures and nonidentifiability; propose transformations conditioned on failures. Explicit termination, no repeated identical state, bounded work and no holdout-driven retries. Compare against identical-budget nonrecurrent search.
- [ ] **RME IV — Mathematical knowledge consolidation.** Canonicalize equivalent representations, deduplicate certificates, compress reusable subgraphs and operators, record acquisition/replay cost and demonstrate transfer on frozen unseen families. Revocation propagates through dependencies.
- [ ] **RME V — Meta-operator discovery.** Synthesize typed operators from prior verified procedures and obstruction evidence; check domains, preconditions, invariants, totality or explicit partiality, resource costs and independent proofs where applicable. Compare against fixed grammar and equivalent library baselines.
- [ ] **RME VI — Autonomous discovery strategy synthesis.** Learn search policies and experiment choices from development evidence alone; evaluate against strong matched-information and matched-budget baselines, including ablations of failure learning, recurrence and memory.
- [ ] **RME VII — Governed recursive architecture evolution.** Propose Phi(t+1)=Psi(Phi(t), S(t), O(t)) in isolated candidate environments. Immutable external verifier and promotion policy, signed artifacts, explicit approval where required, resource caps, independent holdouts, rollback and no self-modification of evaluation or access controls.
- [ ] **RME VIII — Independent multigeneration RSI evaluation.** Preregister tasks, compute budgets and promotion criteria; frozen externally authored unseen families and negative controls; compare cold and warm starts, matched information and cumulative acquisition, training, proof, persistence, failed attempts and execution costs. Require reproducible net benefit across generations and report regressions, uncertainty and saturation. No claim of general RSI or superiority before independent evidence.

## Four recurrent loops

1. Reasoning: hypothesize, derive, calculate, verify.
2. Obstruction: fail, diagnose, transform, retry within development budgets.
3. Knowledge: discover, verify, compress, retain, reuse.
4. Meta-discovery: evaluate strategy, propose improvement, benchmark, promote or roll back.

All loops must use explicit state, termination conditions and cumulative resource accounting. Holdouts are single-use or externally refreshed; no feedback from final audit labels enters candidate selection. Proof verification and experimental validation remain separate. Existing APEDP governance must not be weakened.

## Integration order

First close RDTE V.1 statistical, optimization, isolation and validation gates. Develop PCRG interfaces against existing RDTE certificates before connecting recurrent controllers. Implement RME I–VIII incrementally; each stage requires tests, independent replay and documented limitations before promotion. These are proposed TODOs, not completed features.

### RME I bounded candidate

See [proof-carrying reasoning graph](rme_i_reasoning_graph.md) for the initial exact polynomial and RDTE moment certificate verifier. RME I is not complete; live trust binding, broader proof rules, independent benchmarking and isolation remain gates.

### RME I residual diagnosis

See [residual diagnosis and signed calibration binding](rme_i_obstruction_reasoning.md). Bounded witness construction and signed evidence binding are candidates, not general discovery or promotion evidence.

### RME I verified representation optimization

See [adaptive representation optimization](rme_i_representation_search.md) for the bounded Horner search, matched fixed-order comparisons, cumulative search work and unresolved scientific gates.

## Active TODOs and progress

The maintained [ordered TODO and acceptance gates](rdte_rme_todo.md) and [progress register](rdte_rme_progress.md) track this roadmap's implementation, validation, limitations and next work after every increment. The roadmap's original gates remain unchanged.

### RME I computational DAG

See [RME1-05 DAG and matched CSE controls](rme_i_computational_dag.md). Stronger fixed-order CSE removes the prior adaptive advantage; DAG-objective search remains an open task.

### Implementation quality track

See [maintainability remediation](codebase_maintainability.md) for ENG-01–09, based on the PR #42 stage review. Preserve existing scientific acceptance gates and use incremental, regression-tested changes.

### Tensor-geometric reasoning integration

See [GICO-X / RDTE / RME tensor geometry](tensor_geometry_integration.md) for TG-01–10, finite certificate integration, tensor-aware DAG search and scoped asymptotic research. Existing engineering and scientific gates remain unchanged.

### Tensor-geometric intelligence and quantum-inspired computation

See [tensor geometry versus transformers](tensor_geometry_vs_transformers.md) (CMP-01–04) and [TGSC quantum-inspired computing](tgsc_quantum_inspired.md) (TGSC-01–10). Reuse GICO-X, QPhase, PCRG and RME; distinguish exact algebraic computation from physical quantum realizability and require matched independent evidence for comparative claims. All existing gates remain unchanged.

### Arithmetic tensor geometry and number theory

See [tensor geometry, matrix multiplication, Schanuel and RH](tensor_geometry_number_theory.md) and [ATG-01–10](arithmetic_tensor_geometry_roadmap.md). Begin with finite independently replayed controls and audit external theorem dependencies before use. Preserve existing engineering, mathematical and governance gates.

### Unified non-neural mathematical intelligence

See [unified architecture and evaluation](unified_mathematical_intelligence.md) for UNI-01–08: shared representation contracts, independently checked translations, whole-system cost selection, operator learning and governed comparative evaluation. These integration criteria reuse existing research tracks and do not change their gates.

## Consolidated project handover

See [project status and remaining work](project_status_and_remaining_work.md) for the dated cross-project inventory of validated, candidate, outstanding and deferred work, original phases, research gate IDs and immediate sequence. The detailed registers and independent acceptance criteria remain authoritative.


### Geometric sparse mathematical attention (GSMA-X)

See [design and acceptance criteria](geometric_sparse_mathematical_attention.md)
and GSMA-01–10 in [TODO](rdte_rme_todo.md). Bounded non-neural selection
experiments are part of RME1-06/UNI-03 and TG-04/05; preserve independent
verification and sound pruning. Persistent recurrence is gated by RME II–V.

## Owner-authorized parallel development (2026-12-14)

The original scientific acceptance and promotion gates remain in force.
RME II development is now permitted in parallel with RDTE V.1 and governance
repairs. The initial content-addressed, append-only recurrent state candidate
replays PCRG proof statuses and externally supplied trust pins, with a bounded
local blob store. See [parallel research development](parallel_research_development.md).
This does not authorize RME III–VIII promotion, protected-label access,
independently authenticated evidence, or automated architecture changes.
