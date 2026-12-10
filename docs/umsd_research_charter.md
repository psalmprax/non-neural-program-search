# UMSD research charter — cross-domain mathematical structure discovery

**Project:** Universal Mathematical Structure Discovery (UMSD)  
**Repository:** [psalmprax/non-neural-program-search](https://github.com/psalmprax/non-neural-program-search)  
**Status:** staged research programme; individual primitives are implemented, but the universal objective remains unproven.  
**Charter date:** 10 December 2026  
**Governing rule:** a mathematical discovery is a claim that must earn evidence, not a label assigned by a proposer.

## 1. The research question

Can a computer system discover, compare, and validate reusable mathematical structures that appear in different scientific disciplines?

The target is broader than equation fitting. UMSD should ultimately investigate structures such as:

- invariants and conservation laws;
- algebraic identities and constraints;
- differential operators and governing equations;
- symmetries and transformation groups;
- geometric and topological relationships;
- graph and network structures;
- probabilistic and stochastic relationships;
- operator, discrete-time, and hybrid-system structures;
- correspondences between mathematical objects that arise in different scientific domains.

The long-term question is whether apparently different systems can be explained, at an appropriate level of abstraction, by the same mathematical structure, or by a small number of reusable structural principles.

This is a research ambition, not an established result. The current code does not demonstrate universal discovery, a universal mathematical language, or new foundational mathematics.

## 2. Three levels of ambition

### Level A — bounded rediscovery

Recover known structures from declared models or observations within explicit grammars and budgets. Examples include polynomial first integrals, reaction–diffusion operators, and exact algebraic identities.

This is the immediate engineering target. Every task must have a known answer or an independently checkable criterion.

### Level B — cross-domain structural correspondence

Identify when structures from different domains are equivalent under a declared class of transformations. Then test whether knowledge from one domain helps discover or validate a structure in a held-out domain.

This is the central research target. Similar-looking equations are not enough: equivalence must be demonstrated under explicit transformations, with units, variable roles, constraints, and boundary assumptions accounted for.

### Level C — genuinely novel mathematics

Generate conjectures or structures that are not already encoded in the input grammar, verify them independently, and establish their significance through proof, counterexample search, or reproducible experiments.

This is the highest-risk goal. It should not be claimed until Levels A and B have produced reliable evidence. Novelty requires literature review and independent mathematical assessment; the system's own confidence score is not a novelty certificate.

## 3. What UMSD is — and is not

UMSD is intended to be a **structure-discovery and structural-comparison layer** across scientific domains.

It is not intended to become:
- one large PDE-fitting package;
- a generic neural network trained to predict trajectories;
- a collection of unrelated domain solvers marketed as a unified theory;
- a symbolic-expression generator that treats syntactic resemblance as equivalence;
- a system that converts numerical fit into exact proof;
- an unrestricted theorem prover or a replacement for human mathematical judgement.

PDEs are one demanding test family. The invariant, algebraic, graph, geometric, probabilistic, and discrete-system families must remain first-class research directions when they have well-defined representations and independent referees.

## 4. Proposed architecture

UMSD should be built as a set of cooperating but separately auditable layers.

### 4.1 Domain adapters

Each domain adapter converts a model or dataset into a typed mathematical input. It records variables, units, parameter meanings, constraints, coordinate conventions, boundary/initial conditions, sampling design, and provenance.

Examples include chemical reaction networks, mechanical systems, electrical circuits, population dynamics, PDE trajectories, graph processes, and stochastic systems.

Adapters must not silently erase domain assumptions. A conserved total in a closed chemical reactor is not automatically a conserved quantity in an open reactor with inflow or outflow.

### 4.2 Multiple proposers

Different algorithms should propose competing candidate structures. Depending on the mathematical family, these may include:

- exact algebraic elimination;
- sparse regression and PDE-FIND/SINDy-style methods;
- symbolic search and rewrite systems;
- differential-algebraic and Gröbner-basis methods;
- symmetry and invariant searches;
- graph/subgraph and relational pattern discovery;
- Bayesian and evolutionary hypothesis proposers;
- LLMs as optional candidate generators, never as referees.

Proposers must expose their search grammar, assumptions, resource budgets, random seeds, and stopping reasons. No single proposer is privileged.

### 4.3 Typed structural representations

A shared structural layer should represent mathematical objects with enough information to compare them without discarding their semantics.

The initial representations are deliberately separate:
- polynomial vector fields and polynomial invariants;
- differential polynomials and typed PDE systems.

Future representations may cover rational functions, algebraic varieties, operators, graphs, probability distributions, discrete transition systems, and geometric objects.

A common envelope may hold type, domain, assumptions, units, variable roles, canonical form, source provenance, and verification evidence. It must not pretend that every object can be reduced to the same untyped expression tree.

### 4.4 Independent referees

A proposer must never certify its own candidate. Referees should be independent of the discovery path wherever practical.

Possible referees include:
- exact rational/algebraic identity checkers;
- direct symbolic differentiation or substitution;
- interval and numerical residual checks;
- rank, identifiability, and uncertainty analysis;
- formal proof assistants such as Lean;
- independent numerical solvers and forward simulation;
- domain-specific physical, dimensional, boundary, and conservation checks.

A cryptographic digest identifies an artifact; it does not prove a theorem.

### 4.5 Stability and identifiability

A candidate that changes under small data perturbations, different trajectories, discretisations, or plausible derivative estimators is not a stable discovery.

The system must distinguish:
- uniquely identified structure within a declared model class;
- multiple indistinguishable hypotheses;
- insufficient evidence;
- exhausted search/resource budgets;
- invalid candidates.

Abstention is a valid result. No argmax or forced winner should turn an ambiguous candidate set into a false unique discovery.

### 4.6 Relation-preserving equivalence before transfer

UMSD must distinguish several increasingly strong claims:

1. **Expression equivalence:** individual expressions match under a declared transformation.
2. **Invariant-family equivalence:** exact invariant subspaces match, even if their supplied bases differ.
3. **Dynamical equivalence:** complete vector fields or transition relations correspond under a declared invertible transformation.
4. **Scientific-model equivalence:** the mathematical correspondence also respects variable meanings, units, admissible states, parameters, constraints, forcing, and boundary/initial assumptions.
5. **Cross-domain transfer:** source-domain knowledge measurably improves target-domain discovery against matched target-only baselines.

These levels must not be collapsed. A common polynomial form or matching invariant family does not alone establish corresponding dynamics or physical equivalence.

Transformations are added one class at a time, with exact or independently checkable witnesses. The first complete-system verifier checks polynomial vector fields under a supplied invertible rational linear map. It verifies the witness; it does not discover the map. Affine/nonlinear maps, time rescaling and dimension-changing transformations require separate contracts and tests.

Transfer experiments come later. They must use frozen target systems, hidden target laws/coefficients, matched compute budgets, negative controls, and independent verification. A claimed transfer benefit must exceed target-only discovery and simple structural baselines.

### 4.7 Evidence and replication

Every candidate should retain:
- exact input/data digests and provenance;
- grammar, assumptions, and transformation class;
- proposer and version;
- resource budget and stop reason;
- training/validation/holdout partition;
- numerical uncertainty and stability results;
- independent referee outputs;
- forward-test setup and result;
- replication status;
- literature/novelty review status.

Evidence records should be append-only where integrated with the SCIENTIA-X ledger. Candidate generators must not write directly into trusted evidence or promote themselves.

## 5. Evidence ladder and claim discipline

UMSD should use an explicit evidence ladder.

| Stage | Permitted claim |
|---|---|
| S0 — proposed | A generator produced a candidate. |
| S1 — syntactically valid | Candidate belongs to the declared typed grammar. |
| S2 — numerically supported | Candidate fits specified observations within a declared error measure. |
| S3 — held-out supported | Candidate predicts untouched data or later-time observations. |
| S4 — stable/identifiable | Candidate support persists under preregistered perturbations and alternatives are distinguishable within the declared model class. |
| S5 — independently verified | A separate symbolic/formal/domain referee verifies the claimed identity or property. |
| S6 — forward validated | An independent solver/experiment confirms consequences on unseen conditions. |
| S7 — replicated | An independent run, dataset, implementation, or group reproduces the result. |
| S8 — novel/significant | Literature review and independent expert assessment support novelty and mathematical/scientific significance. |

These stages are not interchangeable. A high held-out score does not establish an exact identity. An exact identity does not establish physical relevance. A proof of a known theorem does not establish novelty.

## 6. Current implementation baseline

As of 10 December 2026:

| Milestone | Implemented capability | Status and boundary |
|---|---|---|
| UMSD-001 | Exact bounded polynomial first-integral discovery for rational polynomial vector fields, with independent exact verification | Merged into `stage`; synthetic chemical-conversion and oscillator examples plus scoped negative/budget outcomes. |
| UMSD-PDE-001 | Exact rational differential-polynomial grammar, jet multi-indices, total derivatives, typed PDE systems | Merged into `stage`; represents advection–diffusion, logistic reaction–diffusion, and Gray–Scott equations. Not a PDE solver or analytic theorem prover. |
| UMSD-PDE-002 | Sparse PDE right-hand-side proposal from precomputed field jets, train-only STLSQ, held-out testing, identifiability checks | Merged into `stage`; synthetic analytic advection–diffusion tests only. Not yet benchmarked against external PDE-FIND/SINDy baselines. |
| UMSD-STRUCT-001 | Exact polynomial-invariant comparison under variable permutation and nonzero rational global scaling | Merged into `stage`; expression-level equivalence only. |
| UMSD-STRUCT-002 | Exact rational row-space comparison of polynomial invariant families | Merged into `stage` after the corrected core workflow passed. Algebraic invariant-family equivalence only; not physical equivalence. |
| UMSD-STRUCT-003 | Exact verification of complete polynomial vector fields under a supplied invertible rational linear coordinate map | Merged into `stage` after both core and QPhase workflows passed. Verifies a supplied witness; does not discover transformations or establish physical equivalence. |
| UMSD-STRUCT-004 | Bounded proposer over finite monomial rational coordinate maps, with separate exact verification of each proposal | Merged into `stage` as PR #20 after core and QPhase CI passed. Searches only the caller-declared finite scale set and returns unresolved when the complete candidate class exceeds budget. |
| UMSD-STRUCT-005 | Typed semantic model envelope with SI dimensions, quantity-kind identifiers, state/time unit scales and model-context tags | Implemented and merged as PR #21; Core and QPhase CI passed. Reports metadata compatibility only. Equal opaque constraint/admissible-state tags do not prove that the coordinate map preserves the underlying sets. |
| UMSD-STRUCT-006 | Exact transformation-aware preservation check for finite conjunctions of affine half-spaces and equalities | Implemented and merged as PR #22; Core and QPhase CI passed. Uses exact substitution and conservative atom-set matching after STRUCT-003 passes. A separate exact Fourier–Motzkin test oracle was added in PR #23; Core CI passed. It cross-checks false-positive behavior and characterizes conservative rejections. |
| UMSD-STRUCT-007 | Bidirectional Farkas-certificate verification of rational polyhedral domain equivalence | Implemented and merged as PR #24; Core passed all 30 steps and QPhase passed all 17 steps. Requires exact rational multipliers, a common feasible point, and the exact STRUCT-003 dynamical witness. Verifies rather than searches for certificates. |
| UMSD-STRUCT-008 | Bounded exact Farkas multiplier proposer using conic Carathéodory support limits | Implemented and merged as PR #25; Core passed all 30 steps and QPhase passed all 17 steps. Precomputes the full bidirectional support count before enumeration and submits complete proposals to STRUCT-007. |
| UMSD-STRUCT-009 | Exact Fourier–Motzkin polyhedral equivalence with rational counterexample witnesses | Implemented and merged as PR #26; Core passed all 30 steps and QPhase passed all 17 steps. Decides both inclusion directions under STRUCT-003, returns exact rational counterexamples for inequality, and abstains on cumulative row-budget exhaustion. |
| UMSD-STRUCT-010 | Differential cross-validation of the polyhedral referee against an independent FME oracle and Farkas certificates | Implemented on branch `research/umsd-014-polyhedral-crossvalidation`; PR validation pending. Uses 40 deterministic small rational-domain pairs plus positive Farkas and negative interval fixtures. |

The merged PDE discovery module assumes derivative samples are supplied. It does not estimate derivatives from raw data. Its numeric coefficients are hypotheses and must not be passed to exact symbolic verification as if they were proven rational coefficients.

## 7. Immediate implementation sequence

### UMSD-STRUCT-001 — expression-level exact equivalence

Completed and merged. The comparator handles variable permutation and nonzero rational global scaling, with exhaustive-search budget semantics.

### UMSD-STRUCT-002 — invariant-family comparison

Merged into `stage` after the corrected core workflow passed. Compare rational spans rather than pairing arbitrary basis vectors. Exact RREF must make results independent of generator order, redundant generators, basis changes and nonzero row scaling.

### UMSD-STRUCT-003 — complete-system linear conjugacy verification

Merged into `stage` after core and QPhase workflows passed. Check the exact identity
\[
F(Ay)=A G(y)
\]
for a supplied invertible rational matrix \(A\). Return exact residuals for negative cases and unresolved status on resource exhaustion. This is verification, not transformation discovery.

### UMSD-STRUCT-004 — bounded transformation proposers

Implemented and merged as PR #20. The first finite class is monomial rational matrices with exactly one nonzero entry per row and column, selected from a finite caller-supplied set of nonzero rational scales. The full search size `n! * |S|^n` is checked before enumeration. If the class exceeds budget, the proposer returns unresolved with no partial list. Every candidate is passed to the separate STRUCT-003 exact referee. A negative result applies only to the declared finite class; it does not rule out transformations outside that class.

### UMSD-STRUCT-005 — semantic model envelope

Implemented and merged as PR #21. Attach caller-declared quantity kinds, exact SI dimension signatures, positive rational state-unit scales, an independent time-unit scale, and opaque assumption/constraint/forcing/parameter/admissible-state/boundary tags to each state variable and model. Run this gate only after STRUCT-003 has exactly verified the vector-field map. Different domain labels are retained, not equated. It checks dimension and quantity-kind compatibility on every nonzero coordinate-map edge, exact context-tag equality, and identical SI scales for the independent time coordinate because time rescaling is outside STRUCT-003. It reports metadata compatibility only. Equal constraint/admissible-state tags are not proof that the underlying sets are preserved.

### UMSD-STRUCT-006 — transformation-aware constraint and domain check

Implemented and merged as PR #22. Under the same supplied map `x=A*y`, first require the exact STRUCT-003 dynamical identity, then substitute source constraints into target coordinates. The supported fragment is finite conjunctions of rational non-strict affine half-spaces and affine equalities. Inequalities are normalized only by positive rational factors; equalities permit any nonzero rational factor. A pass requires exact equality of normalized atom sets. This is a sound sufficient certificate for the represented conjunctions, but not a complete polyhedral-equivalence algorithm: different or redundant decompositions may return not preserved. It explicitly catches domain reversals such as a sign flip of a nonnegative state. It does not handle strict/nonlinear/disjunctive constraints, combined-constraint derivations, or general Farkas certificates.

### UMSD-STRUCT-007 — Farkas-certified polyhedral domain equivalence

Implemented and merged as PR #24. The verifier requires exact STRUCT-003 dynamics, a common rational feasible point, and explicit nonnegative rational Farkas multipliers proving each inclusion in both directions. Equalities are expanded into pairs of non-strict inequalities. Unlike STRUCT-006's atom matcher, this can certify a destination inequality derived from a combination of source inequalities. Invalid or missing certificates are rejected without claiming non-equivalence. Automatic multiplier search is a separate next milestone and must be budgeted and fail-closed.

### UMSD-STRUCT-008 — bounded exact Farkas multiplier proposer

Implemented and merged as PR #25. Search each destination inequality for a nonnegative rational conic representation from source rows plus one nonnegative slack generator. Use conic Carathéodory to bound supports by `dimension+1`, compute the full forward and reverse candidate count before search, abstain without partial proofs when over budget, and submit all completed multipliers to the independent STRUCT-007 verifier. No certificate found is not itself returned as a domain non-equivalence verdict; counterexample generation remains separate work.

### UMSD-STRUCT-009 — exact polyhedral equivalence and counterexample witnesses

Implemented and merged as PR #26. Under a STRUCT-003-verified map, decide both domain-inclusion directions by exact strict-complement feasibility with Fourier–Motzkin elimination. If an inclusion fails, return a rational state satisfying one domain and violating a row of the other. If both domains are empty, this version can still establish equality. Use a cumulative generated-row budget and return unresolved on exhaustion. The independent method complements STRUCT-007's compact Farkas proof objects and can characterize the cases where STRUCT-006 conservatively rejects different constraint decompositions.

### UMSD-STRUCT-010 — differential polyhedral cross-validation

Implemented on branch `research/umsd-014-polyhedral-crossvalidation`; PR validation pending. Run 40 fixed-seed rational-domain pairs through STRUCT-009 and a separate test-only Fourier–Motzkin oracle, independently check each counterexample state, and cross-check a redundant triangle fixture against exact Farkas certificates. This is a bounded regression campaign rather than a universal correctness proof. Follow it with mutation tests for row elimination, strictness and witness reconstruction, then frozen scientific-model fixtures.

### UMSD-XFER-001 — preregistered cross-domain transfer benchmark

Do not start this as the next milestone. It becomes justified only after the previous equivalence gates are validated. Use frozen source/target systems and hidden target laws/coefficients. Compare:
- target-only discovery at matched compute budget;
- source-informed target discovery;
- structural fingerprints without transfer;
- random/degree-matched mappings;
- domain-specific and symbolic baselines.

Use positive controls with known transformations and negative controls that preserve superficial polynomial features while changing dynamics. Measure exact recovery, false-match rate, unresolved rate, compute cost, and target search improvement. A common expression or invariant-family shape is not a transfer result.

### UMSD-OBS-001 — observations to structures

Develop raw-trajectory/grid to candidate-model estimation with uncertainty. Fix derivative estimation, noise handling, filtering, train/validation/test splits and compute accounting before comparing methods.

### UMSD-PDE-003 — broaden PDE structure

Add variable coefficients, flux/divergence forms, forcing, boundary/initial conditions, conservation laws and stability analysis through typed extensions. Keep weak/distributional solutions and rough coefficients as separate semantic work, not a casual grammar patch.

### UMSD-FORMAL-001 — formal theorem verification

Build reproducible Lean verification adapters for selected public theorem benchmarks such as HYM080/HYM092. Pin source commit, Lean/toolchain versions, imports, build output, theorem statements, and axiom dependencies. Reproduce upstream artifacts before claiming verification.

### UMSD-NOVEL-001 — novel conjectures

Only after earlier gates: generate conjectures not entailed by the current grammar, seek counterexamples, prove surviving candidates, search literature, and obtain independent mathematical review.

## 8. Experimental protocol

Every substantive benchmark must be preregistered before test outcomes are inspected. It must specify:

- problem families and why they represent different domains;
- data provenance, licenses, and frozen data digests;
- source, validation, and target holdouts;
- permitted candidate grammars and transformations;
- all baseline algorithms and equalized budgets;
- noise, resolution, unit and coordinate perturbations;
- stopping rules and unresolved outcomes;
- exact, numerical, and formal verification procedures;
- primary metrics and confidence intervals;
- replication plan and falsification criteria.

At minimum report precision/false-match rate, recall within the declared grammar, target search cost, stability, calibration, unresolved rate, and out-of-domain transfer gain. A system that abstains more often may be preferable to one that confidently emits false equivalences.

## 9. Falsification and scope reduction

The programme should be narrowed if:
- structural matches disappear when units, constraints, boundary conditions, or variable roles are correctly represented;
- cross-domain transfer fails to beat independent discovery and simple baselines on frozen targets;
- false-match rates remain unacceptable under independent verification;
- exact symbolic enumeration is consistently dominated without compensating gains in evidence quality, interpretability, or transfer;
- the common representation requires so many exceptions that it has no meaningful shared structure;
- results depend on planted target laws, leaked labels, or test-informed grammar changes;
- claims of novelty cannot survive literature and independent expert review.

A failed benchmark is useful information. It should remove or narrow a design idea, not be hidden by adding unregistered heuristics.

## 10. Non-goals and explicit uncertainties

UMSD does not assume:
- all science reduces to polynomial equations;
- every domain has a useful shared invariant;
- structural similarity means physical equivalence;
- a finite grammar captures all mathematical objects;
- numerical equation recovery yields proof;
- all mathematically interesting patterns are new;
- a single algorithm should solve every discovery problem.

The project can succeed in a meaningful way by discovering a limited but demonstrably reusable set of mathematical structures, with reliable evidence and measurable cross-domain transfer. Universal coverage is not required for every intermediate result.

## 11. Decision principle

Preserve the long-term ambition, but make each implementation step smaller, falsifiable, and independently checkable.

The defining UMSD result will not be the number of equations it can fit. It will be the quality of the structural correspondences it can discover and the evidence it can provide that those correspondences are real, useful, and transferable.
