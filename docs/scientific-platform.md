# NNPS as a cross-science discovery and optimisation platform

## Mission

NNPS is intended to be a reusable, evidence-first scientific discovery platform, not a quantum-only project. Quantum circuit synthesis is one specialised domain adapter. The same search, proposal, resource-budget, validation, and replication contracts are designed to support many sciences through domain-specific models and referees.

Potential application areas include:

- **Mathematics and computer science:** equation and algorithm discovery, program synthesis, conjecture exploration, symbolic simplification, and verified optimisation.
- **Physics and astronomy:** compact equations, dynamical-system models, simulation surrogates, conservation-law-compatible hypotheses, and analysis pipelines.
- **Chemistry and materials science:** reaction-network hypotheses, molecular or materials property models, structure/property relationships, and experiment-selection proposals.
- **Biology and bioinformatics:** regulatory-network hypotheses, sequence and pathway models, population dynamics, and reproducible analysis programs.
- **Earth, climate and environmental science:** reduced-order models, parameter discovery, forecasting hypotheses, and uncertainty-aware simulation search.
- **Engineering and robotics:** control laws, system identification, scheduling, design-space search, and hardware-constrained optimisation.
- **Biomedical research:** mechanistic and statistical hypotheses, biomarker research, and reproducible computational analyses. The system is not a clinical decision-maker.

These are intended application families, not claims that a validated adapter already exists for every field. The established research record is strongest in program synthesis/search, data-stream modelling, and the experimental QPhase circuit backend. Every new science needs its own empirical evaluation before any performance or discovery claim is made.

## Shared architecture

The platform separates domain-independent search governance from domain-specific scientific meaning:

1. **Problem adapter:** defines the question, observations, units, permissible transformations, boundary conditions, and relevant data provenance.
2. **Proposers:** generate candidate equations, programs, models, algorithms, experiment plans, or circuits. Multiple independent proposers may compete.
3. **Resource governor:** applies hard compute and domain constraints before expensive evaluation (for example memory, run time, number of simulations, maximum circuit width, gate count, or depth).
4. **Independent adjudicator:** checks candidates using a method independent of the proposer. Depending on the domain this may be a formal proof, symbolic equivalence check, dimensional analysis, conservation-law checks, statistical test, simulator, or experimental measurement.
5. **Stability and robustness:** tests sensitivity to seeds, initial conditions, parameter variation, noise, and reasonable modelling choices.
6. **Frozen forward test:** tests on data or conditions not available during proposal and tuning. No post-hoc repair using the forward set.
7. **Replication:** asks an independent pipeline, dataset, simulation, laboratory, or research group to reproduce the result.
8. **Per-run evidence record:** returns candidate IDs and payloads, proposer lineage, resource use, adjudication results, validation-stage evidence, and unresolved questions.

The shared orchestration contract is implemented in src/scientific_search.py and exposed through nnps.run_scientific_search and System.scientific_search. Domain adapters implement ScientificDomainAdapter and return typed candidates, adjudication records, and stage evidence. The runner is deliberately abstention-first:

| Decision | Meaning |
|---|---|
| UNIQUE_SUPPORT | Exactly one candidate passed every required stage and the adapter declares its proposal space complete |
| MULTI_HYPOTHESIS | More than one candidate passed; competing explanations remain supported |
| INSUFFICIENT_EVIDENCE | Some evidence exists, but completeness, adjudication, stability, forward testing, or replication is unresolved |
| NO_VALID_CANDIDATE | The declared complete search produced no candidate that passed validation |

A single successful candidate from an incomplete search is **not** labelled unique. Adapters may also set uniqueness_supported=False to veto uniqueness even when their bounded internal basis was exhaustively enumerated (for example, a polynomial family does not cover every possible scientific law). The runner returns adapter_search_summary and unique_decision_allowed so this decision is auditable. The runner cannot prove that a domain adapter's search space is complete; that declaration must be justified and audited by the adapter. Missing resource measurements fail closed whenever a corresponding resource limit is configured. The current record is returned to the caller; a persistent evidence database, dataset registry, and immutable run-artifact store are not implemented yet and must be added before treating it as a long-lived scientific ledger. Generic memory limits and domain resource figures are checked against adapter-reported usage, not independently measured by the runner. The wall-clock guard checks before and after adapter calls but cannot forcibly interrupt an uncooperative synchronous adapter; adapters and execution workers must enforce their own process-level time and memory limits.

## Quantum as one adapter

QPhase-N is a specialised reversible-circuit backend. src/qphase_n_resources.py provides circuit resource accounting and a default hard ceiling of **61 allocated qubits** for the multi-proposer entry point. It also reports active/logical/ancilla qubits, gate count, two-qubit gate count, estimated depth, T-count, and estimated T-depth. Optional limits constrain gates, two-qubit gates, depth, T-depth, and ancillas.

The quantum resource report also exposes active-wire compaction with an explicit pass-through list; it never silently removes inactive logical input wires. The quantum backend supports only its current X, CX, T, and Tdg abstract gate vocabulary. It does not yet model general universal circuits, measurement, arbitrary rotations, noise, error correction, hardware connectivity, or routing/SWAP overhead. The depth/T-depth values are estimates for the current gate model, not optimal schedules. The lower-level semantic module remains variable-width for research tests; the 61-qubit rule is enforced by the resource-constrained ensemble.

A candidate can be **formally equivalent** without being **optimal**. The multi-proposer output therefore records best-known-not-proven-optimal and the bounded search scope. It must not advertise global optimality unless a future exhaustive or otherwise certified optimality procedure proves it.

## Design rules across every scientific field

- No proposer may certify its own result.
- Unknown, timeout, missing evidence, and exceeded budgets remain unresolved; they are never converted into success.
- Keep discovery, model selection, forward testing, and replication data separated.
- Preserve uncertainty, units, provenance, and assumptions as first-class data.
- Optimise multiple resource dimensions explicitly; do not silently trade scientific validity for speed or compactness.
- Compare baselines on identical inputs, hardware, objectives, and budgets.
- Report negative results and failed hypotheses, not just winners.
- Never confuse a program that fits examples with a scientific law or a causal explanation.

## Current implementation boundary

Implemented now: generic scientific lifecycle contracts and evidence gating; generic named resource budgets; QPhase-N resource accounting and the default 61-qubit cap in its ensemble; objective-aware candidate ranking; and explicit non-optimality reporting.

Still required for a genuinely broad scientific platform: production adapters for individual sciences, typed data/provenance and unit systems, uncertainty-aware evaluators, domain-specific stability and forward-test protocols, experiment-design adapters, replication integrations, hardware-aware quantum compilation, and controlled baseline comparisons. The architecture makes these extensions share a common governance layer without pretending that one evaluator can validate every science.


## First quantitative science adapter: sparse polynomial equation discovery

The first concrete science adapter is implemented in src/equation_discovery.py. It searches a bounded monomial basis up to a configured degree and term count, with a hard max_basis_terms cap to prevent combinatorial basis construction from exhausting memory. It fits coefficients on the training split and returns symbolic candidate equations. A truncated basis is explicitly recorded as incomplete. It does not claim general physical-law discovery: it is a transparent sparse-regression baseline for scalar response relationships.

The adapter requires distinct data roles:

- training: coefficient fitting and candidate generation only;
- adjudication: independent scalar equation evaluation against a configured normalised-residual threshold;
- stability: refit the fixed symbolic support on separate stability splits and measure coefficient drift;
- frozen forward: evaluate the untouched candidate on later/unseen observations without refitting;
- replication: evaluate that same candidate on a separate replication dataset.

Missing adjudication, stability, forward, or replication evidence remains unresolved. A failed stage blocks promotion. Candidate resource records include basis size, term count, and an estimated working-memory footprint. The adapter exposes last_search_summary with basis truncation, candidate-space size, evaluated subsets, and whether the configured subset space was exhausted. The search tracks whether it exhausted its bounded subset space, but callers must not promote it as unique unless the shared framework receives a justified complete-search declaration.

Install and import:

```bash
pip install -e .
```

```python
from equation_discovery import SparsePolynomialEquationAdapter
from scientific_search import ScientificBudget, run_scientific_search

adapter = SparsePolynomialEquationAdapter(max_degree=2, max_terms=3)
result = run_scientific_search(
    adapter,
    problem,  # separate train/adjudication/stability/forward/replication splits
    budget=ScientificBudget(time_limit_seconds=30, max_candidates=2000),
    proposal_space_complete=False,
)
```

The test suite uses known synthetic relationships and corrupted/missing holdouts to test rejection and abstention. Passing those tests demonstrates correct operation on those controlled cases, not discovery of new natural laws or readiness for experimental/clinical use. Future physics, chemistry, biology, and other adapters must supply their own units, invariants, uncertainty models, data provenance, and domain-valid adjudicators.
