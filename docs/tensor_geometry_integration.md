# Tensor-geometric reasoning integration — GICO-X / RDTE / RME

**Baseline:** PR #41, commit 0063410fa7f6968d955e461711670d7b83c9bcbc,
14 December 2026. This is a research plan and source inventory, not a new
implementation or a proof of the complete Euclidean asymptotic spectrum.
The [RDTE V specification](rdte_v.md), [RME roadmap](rme_roadmap.md),
[ordered TODOs](rdte_rme_todo.md) and [progress register](rdte_rme_progress.md)
remain authoritative for sequencing and promotion.

## Verified implementation inventory

| Component | Existing source | Bounded capability | Important limit |
|---|---|---|---|
| Earlier tensor recovery | src/scientia_x/_rdte_tensor.py | Finite tensor arithmetic/recovery | Not asymptotic tensor rank |
| Latent geometry | src/scientia_x/latent_geometry.py | Latent geometric structure proposals | Not general geometry invention |
| Finite information geometry | src/scientia_x/gico.py | Integer planar hull, outward-rounded half-perimeter price times integral bits; conservative width bounds in dimensions 1–8 | No exact general higher-dimensional width or physical resource theorem |
| Tensor obstruction | gico.py | Exact rational flattening ranks across all bipartitions; local linear restriction certificates | Rank profile is necessary, not sufficient, for a restriction |
| Compositional spectrum | src/scientia_x/gico_spectrum.py | Verified leaf profiles, sitewise tensor products/direct sums/powers, bounded archive and replay | Fixed cut ranks are specific spectral points, not the full spectrum; no general tensor rank/subrank oracle |
| Geometric network search | src/scientia_x/gico_search.py | Exact partition DP for binary shared-label equality-map model; finite integer local-map search with optional rank screening | No arbitrary network optimization, exact irrational-price optimum or complete restriction decision procedure |
| Formal arithmetic checks | src/scientia_x/gico_lean.py | Lean check of finite cut-capacity dual implication | Does not formalize all tensor, hull or width theorems |
| Experimental controls | scripts/bench_gico.py; src/test_scientia_x_gico*.py | Constructed finite search and certificate comparisons | No independent scientific superiority or hardware-cost claim |

Source inspection confirmed GICO-X files on PR #41 and earlier tensor/latent
geometry modules on stage (2f50d8f0bc28d233ca5b55ec1adebcdc14f2536d).
GICO-X is not yet on stage. Discovery workflow #92 (49199175123) passed at
the inspected PR head, as did geometry #205 (49199175090), bridge #12
(49199175117), Lean #250 (49199175118) and QPhase #538 (49199175175).
Core #670 (49199175132) was running at inspection. No benchmark was rerun
for this documentation increment. These are software-validation observations,
not confirmation of the proposed tensor-geometric architecture.

## Mathematical distinctions and contracts

For a fixed cut S, flattening rank r_S is additive under sitewise direct
sum, multiplicative under sitewise tensor product and monotone under local
linear restriction. Verified finite composition permits large rank
calculations without materializing the tensor. A violated rank inequality
obstructs a restriction; a passed inequality does not construct a map.
Flattening rank is not general tensor rank or tensor subrank.

Keep exact restriction, degeneration (specified field and limiting/formal
parameter convention), border rank, asymptotic rank/subrank, and geometric
resource price separate in schemas and claims. Treat general computation of
asymptotic quantities as an open research problem: implement certified
bounds, explicit special families and constructive witnesses where justified,
not a purported general exact oracle. State which hypotheses a theorem or
certificate requires. Return UNRESOLVED when no justified decision exists.
Do not infer physical execution lower bounds from a geometric-price model.

## Proposed integration architecture

Reuse existing GICO-X and PCRG rather than duplicate tensor or proof engines.
Introduce typed tensor objects, site/axis conventions, coefficient fields
and exact resource-model declarations at stable package boundaries. A
tensor-aware representation proposer may use verified obstruction evidence
to prune or prioritize transformations. A separately replayed constructive
certificate is required to accept a feasible transformation. The arithmetic
DAG objective must be distinct from tensor-network contraction cost, peak
intermediate storage, geometric price and measured wall/CPU time.

PCRG tensor certificates must bind exact inputs, transformations, geometry
where relevant, rule versions and dependencies. Negative certificates may
exclude only the declared model; successful rank screens must remain
NOT_RULED_OUT. Revocation propagates through dependent knowledge without
changing the mathematical meaning of a previously checked identity.
RME II persistence and recurrence remain gated.

## Ordered tasks and acceptance criteria

| ID | Priority / dependency | Task | Acceptance evidence |
|---|---|---|---|
| TG-01 | P0, with ENG-01/02 | Inventory GICO-X interfaces, existing tensor code and dependencies | Revision-pinned inventory; no duplicate implementation; define types, fields, axes, canonical pins, cost units, current caps and failure states |
| TG-02 | P1, after TG-01; RME1-09 | Bind finite rank, restriction and cut-capacity certificates to PCRG | Exact replay against source/target pins, tamper/shape/axis controls, rejected false witnesses, NOT_RULED_OUT remains distinct from proof of feasibility, quarantine and bounded work |
| TG-03 | P1; RD-06 | Strengthen geometric width and price certificates | Correct normalization and interval containment; higher-dimensional rigorous bounds, degenerate/rotated/scaled controls, declared dimension/log-dimension assumptions; independent checks, no physical-cost inference |
| TG-04 | P1; RME1-06 | Tensor-aware computational DAG and contraction optimization | Typed contraction plans and shape validation; exact equivalence or explicit abstention; peak intermediate storage and arithmetic counts; compare fixed/factorized/CSE/contraction-order baselines at equal resources |
| TG-05 | P1; RME1-07 | Obstruction-guided tensor representation proposals | Same grammar/information/budget cold and guarded comparisons; rank-compatible infeasible controls; verified witness, no unsound pruning, all acquisition and proof costs counted |
| TG-06 | P1; RD-06/RME1-09 | Expand spectral and asymptotic bounds | Independently checked additive, multiplicative and monotonic invariants on explicit domains; certified upper/lower bounds and unresolved gaps for declared families; do not confuse cut rank with tensor rank |
| TG-07 | P2, after TG-06 review | Degeneration, border rank/subrank and asymptotic transformations | Specify field, parameter and limit semantics; exact algebraic witness checks for restricted families; formal proof obligations, negative controls and abstention; no general decision claim |
| TG-08 | P2, gated by RME II–V | Persistent verified tensor knowledge and operator synthesis | Versioned immutable proof dependencies, reusable typed parameterized operators, revocation and rollback; compare matched libraries and transfer on unseen families; no holdout-driven synthesis |
| TG-09 | P1 protocol design; execution gated by readiness | Strong independent comparisons and resource accounting | Preregister frozen tensor families, known impossibility and feasible controls, standard tensor factorization and network optimization baselines; matched information and cumulative CPU/wall/memory/verification costs; report uncertainty, all failures and negative results |
| TG-10 | P2, gated by RME VI–VIII | Research toward new geometric invariants and representations | Reproducible independently verified net benefit on externally authored tasks; compare conventional methods; require genuine new mathematical result and independent review before novelty or superiority claims |

## Sequencing

1. Resolve repository drift and current-head CI; complete ENG-01/02
   characterization before substantial architectural expansion.
2. Keep the next bounded mathematics task RME1-06 (DAG-aware optimization).
   Incorporate TG-01 inventory and plan TG-02/04 interfaces without widening
   the trusted proof kernel prematurely.
3. Extend finite tensor verification first, then improve geometric bounds and
   matched search controls. Reuse existing resource-isolated worker facilities
   where compatible and retain external deployment gates.
4. Only pursue asymptotic and degeneration extensions through explicitly
   scoped mathematical research with independent proof obligations.
5. Update the TODO and progress registers after each increment. Record exact
   commits, actual tests, counterexamples, failures, budgets, and open gaps.

All TG tasks are open implementation/research work except the inventory
recorded in this document, which is an initial source inspection rather than
completion of TG-01. No claim of full asymptotic spectrum, novel spectral
point, general tensor optimizer, autonomous geometry invention or recursive
self-improvement. RDTE V.2, RME II–VIII, Experiment 015B, the owner's stages
3–7 and deferred SEMANTIA-X retain their existing gates.

## Related research tracks

See [tensor geometry versus transformers](tensor_geometry_vs_transformers.md) for task-specific comparisons and [TGSC quantum-inspired computing](tgsc_quantum_inspired.md) for quantum-circuit connections, typed tensor/circuit semantics and TGSC-01–10. Neither changes current implementation status or the existing TG acceptance criteria.

### Arithmetic extension

The proposed [arithmetic tensor geometry roadmap](arithmetic_tensor_geometry_roadmap.md) extends this finite GICO-X research to explicit number-field, valuation and arithmetic comparison contracts. See [mathematical relationships](tensor_geometry_number_theory.md). No full arithmetic or asymptotic theory is implemented.
