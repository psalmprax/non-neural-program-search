# Unified non-neural mathematical intelligence — research architecture

**Status: proposed integration and evaluation plan, 14 December 2026.**
Records the discussion of combining tensor geometry, arithmetic geometry,
matrix multiplication, quantum-inspired computation, symbolic discovery,
verification and recurrent learning into a system that might outperform
LLMs on specified STEM tasks. It is not a completed architecture, a proof
of superiority, or an authorization to bypass existing research gates.

Companions: [tensor geometry and number theory](tensor_geometry_number_theory.md),
[ATG roadmap](arithmetic_tensor_geometry_roadmap.md),
[tensor geometry versus transformers](tensor_geometry_vs_transformers.md),
[TGSC](tgsc_quantum_inspired.md), [RME roadmap](rme_roadmap.md),
[engineering remediation](codebase_maintainability.md),
[ordered TODOs](rdte_rme_todo.md) and [progress register](rdte_rme_progress.md).
The preceding ATG discussion and its ten tasks remain intact.

## 1. Research hypothesis and scope

A non-neural system may outperform strong neural, classical symbolic and
hybrid competitors on certain formal mathematics, scientific inference,
algorithm synthesis and optimization tasks if it can discover useful new
representations, exploit sound obstructions, independently verify
constructive solutions and reuse the discoveries at net resource benefit.

Distinguish correctness, solve rate, coverage, cost, transfer and novelty.
A solver that abstains on most tasks is not superior merely because its
accepted outputs are correct. A lower operation count is not necessarily
lower runtime, and a new encoding of a known operator is not necessarily
a new mathematical result. Natural language, perception and broad
unstructured knowledge remain major open capabilities; SEMANTIA-X remains
deferred. No claim of general intelligence, superiority to frontier AI,
or sustained recursive self-improvement is established.

AlphaTensor (Fawzi et al., Nature 2022, DOI 10.1038/s41586-022-05172-4),
AlphaGeometry (Trinh et al., Nature 2024, DOI 10.1038/s41586-023-06747-5)
and graph-width-dependent tensor-network simulation (Markov and Shi,
DOI 10.1137/050644756) motivate specialization and strong comparators.
The first two use neural methods; their achievements are not evidence
that a purely non-neural architecture will outperform them. These are
background references, not a new literature audit or reproduced result.

## 2. Shared architecture rather than disconnected engines

| Capability | Existing track / proposed interface |
|---|---|
| Structural intelligence | GICO-X/TG, ATG, UMSD: tensor, arithmetic and algebraic structures, typed fields, invariants and domain assumptions |
| Computational intelligence | AXIOM-X², computational DAG, NNPS, QPhase/TGSC: executable symbolic arithmetic, circuit and contraction proposals; matrix multiplication as a finite bilinear control |
| Discovery intelligence | RDTE, OMLE, SCIENTIA-X: representation and operator proposals, counterexamples, obstruction-guided search, scientific inference |
| Verification intelligence | PCRG, Lean, independent arithmetic/referee implementations and GOV: separate formal certificates, empirical evidence, external theorem assumptions and unresolved results |
| Evolutionary intelligence | RME II–VIII: bounded persistent state, verified library consolidation, operator and strategy synthesis, governed multigeneration evaluation |

Proposed data/control flow:

    Formal task + typed domain + explicit resource budget
      -> compatible candidate representations
      -> invariant/obstruction screening
      -> bounded constructive search and executable plan
      -> independent proof/evidence replay
      -> cost/quality selection and abstention when necessary
      -> verified reusable knowledge (gated by RME II–V)
      -> governed strategy evaluation (gated by RME VI–VIII)

Use shared types and adapters, not one unbounded universal solver or
another disconnected engine. Preserve coefficient fields, shapes,
axis ordering, partiality, domains, provenance and resource-model
contracts across representation changes. Define which semantic
relationships are certified: exact equivalence, refinement, sound
abstraction, approximation with a bound, or conjectural annotation.
Never infer reversible equivalence from an information-losing mapping.
Keep mathematical feasibility distinct from physical quantum realizability
and geometric information price distinct from hardware costs.

Only compare representations that meet the task's semantic and accuracy
contract. A verified invariant can rule out a candidate in its declared
model, but an inconclusive obstruction cannot justify pruning.
Candidate generation is not trusted proof. Preserve existing
resource limits, immutable verifier rules, independent trust anchors,
protected evaluation and explicit promotion/rollback authority.

## 3. Autonomous representation discovery

For a problem P, generate candidates R_1,...,R_m and corresponding
algorithms A_i. Representations may expose different factorization,
symmetry, rank, contraction, arithmetic or algebraic constraints.
A proposed translation must have explicit correctness obligations.

Start with transformations within a fixed, typed grammar and compare
against ordinary CSE, factorization, rewrite/equality-saturation methods
and standard contraction ordering. A later goal is the synthesis of
parameterized, composable operators that were not available as named
library entries before discovery. Specify the starting grammar and
allowed meta-operations, distinguish new library entries from genuinely
new mathematical results, and compare with fixed-library baselines given
the same operator information. Search failure is unresolved, not proof
that no representation exists.

The critical scientific hypothesis is that acquisition through
obstruction-driven or recurrent discovery can construct useful
representations that competing methods cannot construct as efficiently
under the same task and resource constraints. Cheaper discovery of the
same library is an acquisition improvement, not necessarily a stronger
form of mathematical intelligence.

## 4. Learning without neural weight updates

Retain successful proof procedures, exact identities, checked
counterexamples, domain-specific obstruction certificates, parameterized
tensor decompositions, calibrated experimental evidence and measured
strategy outcomes. These are different evidence types, not interchangeable
truth claims. An empirical record cannot become an exact theorem.

For each reusable entry record its types, domain, assumptions,
dependencies, version, proof or evidence scope, construction/replay costs,
size, failure conditions and applicability. Reuse must independently
check preconditions and current dependency validity. Deduplicate equivalent
entries where justified, control memory/relevance and compare cold vs warm
starts including all acquisition costs. Invalidated or revoked evidence
must quarantine dependent knowledge, not silently change a theorem.

Recurrent search must have explicit transitions, termination, no repeat
state loops beyond an allowed policy, bounded resources, and deterministic
replay or recorded randomness. No self-granted axioms, self-modified
evaluation, protected data access or autonomous promotion. Persistence,
strategy synthesis and architecture evolution remain gated.

## 5. Whole-system objective

Given P, candidate representation R, algorithm A, and N subsequent
uses in the declared workload, the proposed scalar objective is

    C_total = C_discover + C_verify + C_store + N * C_execute

subject to independently verified task semantics and resource bounds.
Include failed attempts, translations, index/library maintenance,
certificate replay, external tool calls, training or prior library
construction where applicable. Execution costs may vary by task, in
which case sum over the actual workload rather than multiply a constant.
Account for uncertainty and disclose unknown comparator costs.

Only sum costs in commensurate units (e.g. CPU seconds under the same
measurement conditions). Otherwise use a Pareto comparison over
arithmetic work, time, peak memory, storage, energy where measured,
accuracy, coverage and proof reliability. Do not equate counted search
units, tensor geometric prices and elapsed time.

For constant recurring costs and acquisition difference Delta C, a
candidate with positive recurring savings s becomes strictly cheaper
only when N*s > Delta C. Report the assumptions, sensitivity, and
whether a realistic workload reaches the threshold; do not claim
amortization from theoretical operation counts alone.

Preserve prior negative evidence: on 60 constructed polynomial cases,
adaptive tree-selected DAGs used 963 arithmetic operations versus
953 for best fixed-order Horner+CSE; the per-case minimum was 943.
The earlier tree advantage did not survive the stronger baseline.
See [DAG specification and benchmark](rme_i_computational_dag.md).
RDTE lookup and interpolation controls also remain relevant.

## 6. Capability ladder — not completed milestones

| Level | Capability | Evidence required |
|---|---|---|
| L1 | Solve using existing operators | Exact replay or appropriate empirical validation |
| L2 | Synthesize solutions within a given grammar | Matched search and independently checked constructive witnesses |
| L3 | Discover reusable parameterized operators | Verified domains, substitution checks, comparison against fixed libraries and acquisition/transfer costs |
| L4 | Discover useful new representations | Explicit starting grammar, sound translation and independently measured efficiency/transfer improvement |
| L5 | Discover better discovery strategies | Development-only strategy selection, matched budgets, ablations and independent held-out evaluation |
| L6 | Sustained recursive mathematical improvement | Preregistered multigeneration evaluation, external review, cumulative resource accounting, reproducible net gains and saturation reporting |

Existing bounded experiments support some L1/L2 capabilities; they do not
establish general L3–L6. The levels are capability descriptions, not
a percentage score or a replacement for RME I–VIII acceptance gates.

## 7. Cross-track integration TODOs

UNI identifiers are integration acceptance gates referencing existing
work, not a parallel reimplementation of TG, TGSC, ATG, CMP or RME.
Use a single implementation/test record to satisfy overlapping criteria
where justified. All UNI gates are open.

| ID | Task | Dependencies and measurable acceptance |
|---|---|---|
| UNI-01 | Shared architecture inventory and interface contracts | ENG-01/02, TG-01, TGSC-01, ATG-01: pinned dependency inventory, interface ownership, reuse existing types, define typed task/result/cost/certificate schemas, identify cycles and trust boundaries; no production rewrite yet |
| UNI-02 | Verified cross-representation translation | TG-02/04, TGSC-02, ATG-08, RME1-09: start with a bounded polynomial/tensor/DAG example; exact translation and independent round-trip or semantic replay, reject field/shape/domain mismatch and tampering; no unsupported transformations |
| UNI-03 | Resource-aware representation selection and sound pruning | RME1-06, TG-05, CMP-01/03: matched bounded baseline and geometry/obstruction ablation, independently verify candidates, count full discovery/verification/execution cost and coverage; preserve inconclusive cases and negative results |
| UNI-04 | Reusable operator/representation synthesis | RME1-07, TG-08, TGSC-08, ATG-09: typed parameterized patterns and proof obligations, explicit starting grammar, compare same-library and equal-budget baselines, independent transfer; persistence and broader invention remain gated by the relevant RME stages |
| UNI-05 | Persistent verified knowledge and recurrent learning | RME II–V, GOV: deterministic bounded transitions, versioned certificates, precondition replay, revocation, deduplication, rollback/crash recovery, cold/warm comparison including acquisition; gated |
| UNI-06 | Unified experimental evidence and whole-system resource accounting | RD-03–09, GOV-09/10, CMP-01–03: separate proof/empirical results, measured commensurate costs, failure/abstention reporting, protected independent evaluation, no unsafe access or unbounded execution |
| UNI-07 | Comparative STEM benchmark portfolio | CMP-02/04, TG-09, TGSC-09, ATG-10, RME1-10: preregister frozen tasks, strong CAS/proof-search/tensor/circuit baselines plus tool-augmented neural competitors where relevant; match information, tool access and resource budgets, report paired outcomes, uncertainty and coverage; external evaluation only after readiness |
| UNI-08 | Governed strategy evolution and sustained improvement | RME VI–VIII, TG-10, TGSC-10, ATG-09: independently evaluated new strategies, memory/recurrence/obstruction ablations, cumulative generation costs, negative controls and external review; no autonomous promotion, general RSI or superiority claims without evidence; gated |

## 8. Execution order and stop conditions

Complete INT-04 and ENG-01/02 before substantial architectural expansion.
Carry out UNI-01 with the existing TG/TGSC/ATG inventories. Next bounded
mathematics work remains RME1-06, with UNI-03 criteria and strong
conventional baselines. Test a small vertical slice using existing
capabilities before proposing a broad unified IR. Extend verified
translation only when semantics and resource contracts are established.

If the stronger baseline wins, if verification dominates savings, or if
the representation search cannot generalize beyond its development
families, record the result and address the limitation before expanding.
Do not add subsystems solely because they sound mathematically powerful.
Keep RDTE V.2, RME II–VIII, Experiment 015B, stages 3–7 and SEMANTIA-X
gated as previously documented. Update TODO/progress after each increment.

No source implementation, new benchmark, new theorem, quantum advantage
or LLM superiority was produced in this documentation increment.


## Shared sparse mathematical selection (GSMA-X)

See [GSMA-X](geometric_sparse_mathematical_attention.md), GSMA-01–10 in
[TODO](rdte_rme_todo.md). Treat attention as a shared typed, indexed,
resource-aware selection layer for UNI-03 and RME1-06 rather than a new
engine. Mandatory dependencies, certified exclusions, independent proof
replay, fallback/abstention and full acquisition/verification costs are
required. Persistent recurrent attention remains gated by RME II–V.
