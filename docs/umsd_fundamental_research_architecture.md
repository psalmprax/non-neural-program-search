# UMSD-FUNDAMENTAL-001 — Discovery of Generative Mathematical Structures

**Programme:** Universal Mathematical Structure Discovery (UMSD)  
**Objective ID:** `UMSD-FUNDAMENTAL-001`  
**Status:** research architecture proposed; empirical transfer not yet demonstrated  
**Date:** 11 December 2026  
**Governing principle:** mathematical discovery must be earned by reproducible evidence, independent verification, and explicit limits on every claim.

## 1. The fundamental objective

UMSD is intended to investigate whether apparently different mathematical models and scientific phenomena can be understood through a smaller collection of reusable mathematical structures, relations, and generative principles.

The ambition is substantially broader than fitting equations to observed trajectories. UMSD should ultimately be able to:

1. identify mathematical structures in a model or observations;
2. determine when two structures are the same, equivalent, related, or merely similar under an explicitly declared relation;
3. discover structural correspondences across scientific domains;
4. test whether a structure discovered in one domain helps discover or explain structure in another;
5. infer candidate higher-level principles from recurring structures;
6. derive testable consequences, conjectures, or new mathematical objects from those principles; and
7. submit every claim to independent mathematical, computational, and domain-specific scrutiny.

The long-term question is:

> Can a system discover reusable mathematical structures that explain why apparently different scientific systems exhibit related behaviour, and can it identify deeper principles from which some of those structures follow?

This is a research question, not an assumed fact. The programme does **not** assume that one universal equation exists, that all mathematics reduces to one formalism, or that all scientific phenomena share a single mechanism. A meaningful result may be a finite but important collection of reusable structures and verified correspondences.

## 2. What counts as a mathematical structure?

UMSD must not equate mathematical structure with the literal syntax of an equation. The programme should represent and compare several kinds of objects, retaining the information required to make each comparison meaningful.

### 2.1 Structural families

The long-term scope includes:

- **Algebraic:** identities, polynomial and rational relations, ideals, modules, algebraic varieties, rewrite systems, and constraints.
- **Dynamical:** ordinary and partial differential equations, difference equations, flows, transition systems, hybrid systems, and stochastic dynamics.
- **Geometric and topological:** manifolds, metrics, curvature, topology, connectivity, and geometric invariants.
- **Symmetry and transformation:** groups, group actions, equivariance, invariance, coordinate changes, and structure-preserving maps.
- **Invariant and conservation:** conserved quantities, first integrals, balance laws, symplectic or other preserved structures, and constraint manifolds.
- **Relational and combinatorial:** graphs, hypergraphs, networks, incidence structures, motifs, and compositional patterns.
- **Probabilistic:** distributions, conditional independence, stochastic processes, Markov structure, noise models, and information relationships.
- **Operator and computational:** linear/nonlinear operators, spectra, kernels, compositions, discrete operators, circuits, and computational structures.
- **Number-theoretic:** divisibility, congruences, Diophantine relations, arithmetic invariants, and links between algebraic and analytic structure.

These are not to be forced into one untyped universal expression tree. UMSD should use typed representations with family-specific semantics and explicit relations between families.

### 2.2 Levels of structural claims

The following claims must remain distinct:

| Claim | What it establishes | What it does not establish |
|---|---|---|
| Syntactic similarity | Two encodings look alike under a chosen notation. | Mathematical equivalence. |
| Expression identity | Two expressions are equal under declared variables and assumptions. | Equivalence of complete systems. |
| Invariant or motif correspondence | A declared invariant, relation, or substructure is shared. | Equality of the whole models. |
| Transformation equivalence | Objects correspond under a verified map in a declared class. | Physical equivalence unless semantics and domains also agree. |
| Model-semantic compatibility | Units, quantity kinds, assumptions, constraints and variable roles agree under the declared mapping. | Truth of caller-supplied scientific metadata. |
| Cross-domain transfer | Source-domain knowledge improves target-domain discovery over controlled baselines. | Universal applicability. |
| Generative principle | A higher-level rule derives or predicts multiple lower-level structures. | Novelty or significance without independent review. |

A shared formula is not enough. A valid correspondence must account for the relevant variables, units, parameter meanings, domains, boundary and initial conditions, forcing, constraints, and assumptions.

## 3. The research hypotheses — questions to test, not premises

UMSD should investigate multiple possible explanations for recurring mathematical patterns. No one hypothesis is privileged in advance.

- **H1 — coordinate and scale structure:** some cross-domain differences are changes of units, coordinates, state parametrisation, or time scale.
- **H2 — shared algebraic motifs:** different systems may contain reusable interaction terms, factorisations, conservation constraints, or polynomial substructures.
- **H3 — symmetry and invariant structure:** different equations may preserve the same type of invariant, symmetry, or geometric structure even when their trajectories and coefficients differ.
- **H4 — compositional structure:** complex systems may be assembled from recurring smaller components and relations.
- **H5 — universality or coarse-grained structure:** systems with different microscopic descriptions may share higher-level behaviour under specified limiting, scaling, or aggregation procedures.
- **H6 — generative structure:** some families of mathematical objects may be derived from a more fundamental rule, transformation, or construction.

Each hypothesis needs a representation, an admissible relation, a falsification test, and a benchmark. For example, H5 cannot be inferred merely because two fitted curves have similar shapes; the relevant scale, limiting process, assumptions, and observable consequences must be stated.

## 4. Proposed architecture

UMSD should be a federation of typed mathematical discovery and verification components, not one monolithic solver.

### 4.1 Domain and observation adapters

Adapters convert scientific sources into typed inputs and preserve provenance. They must record, where applicable:

- variables and their physical or abstract meanings;
- dimensions, units, scale factors, and time units;
- parameters and whether they are measured, fitted, estimated, or unknown;
- admissible state domains and constraints;
- initial and boundary conditions;
- forcing, interventions, inputs, and experimental regimes;
- sampling frequency, measurement uncertainty, missingness, and preprocessing;
- source publication, dataset version, license, and cryptographic digest.

An adapter must not silently discard assumptions. A closed chemical reactor and an open reactor with inflow or outflow are not interchangeable merely because a simplified equation looks alike.

### 4.2 Multiple proposers

Candidate generators may include exact algebraic methods, sparse regression, symbolic regression, differential-algebraic methods, symmetry/invariant search, graph discovery, Bayesian and evolutionary search, and optional language-model proposers.

Every proposer must declare its grammar, assumptions, budget, seed, stopping rule, and failure modes. Different proposers should be allowed to disagree. No proposer may certify or promote its own candidate.

### 4.3 Typed structural representations

The shared envelope should identify the mathematical family, object type, variables, units, assumptions, domain, parameters, provenance, canonical representation, and evidence. Family-specific representations remain separate where their mathematics differs.

A practical progression is:

1. exact polynomial and rational algebraic objects;
2. polynomial vector fields and invariant families;
3. typed differential operators and PDEs;
4. rational and hybrid dynamical systems;
5. graphs, networks, and compositional systems;
6. probability and stochastic processes;
7. geometric, topological, and operator structures;
8. explicit maps between these families.

A common envelope is an indexing and governance layer, not a claim that every mathematical object can be reduced to the same representation.

### 4.4 Independent mathematical referees

Referees must be separated from candidate generation wherever practical. Depending on the claim, they may use:

- exact rational or algebraic identity checks;
- direct substitution, differentiation, or symbolic residual checks;
- independent rank, null-space, and identifiability calculations;
- exact feasibility and certificate checking;
- interval arithmetic and validated numerics;
- independent solvers and forward simulation;
- proof assistants or theorem provers;
- physical, dimensional, boundary, and conservation checks;
- expert review of the scientific interpretation.

A hash proves which artifact was tested; it does not prove a theorem. A passing numerical fit does not prove an exact symbolic identity. A mathematically correct identity does not prove that the declared physical assumptions describe an actual experiment.

### 4.5 Stability, identifiability, and abstention

UMSD must retain multiple candidates when the evidence cannot distinguish them. Its result vocabulary must distinguish at least:

- uniquely supported within the declared model class;
- multiple indistinguishable hypotheses;
- insufficient evidence;
- unresolved because a resource or search budget was exhausted;
- invalid under a verified counterexample or failed proof obligation.

Abstention is a valid result. No forced argmax, ranking, or confidence score may turn an underdetermined problem into a unique discovery.

### 4.6 Equivalence and relation engine

The relation engine must support a hierarchy of explicitly declared relations rather than a single universal notion of similarity.

The current complete-system path verifies polynomial vector fields under a supplied invertible rational linear map. It checks the exact identity

\[
F(Ay)=A G(y)
\]

and separately checks semantic compatibility and admissible state-domain preservation. It verifies a supplied map; it does not discover arbitrary maps or infer scientific meaning.

Affine, nonlinear, time-rescaling, dimension-changing, stochastic, topological, graph, and operator relations require separate mathematical contracts. They must be added one class at a time, with exact or independently checkable witnesses and negative controls.

### 4.7 Evidence ledger and replication

Every candidate and adjudication should preserve immutable or append-only evidence:

- source and data digests;
- grammar, transformations and assumptions;
- candidate and proposer versions;
- compute and arithmetic budgets;
- partition and holdout definition;
- uncertainty and stability results;
- independent referee outputs;
- forward-test configuration and result;
- replication status;
- literature and novelty review status.

Candidate generators must not write directly into trusted evidence or promote themselves. Where SCIENTIA-X's evidence ledger is used, UMSD must respect the boundary between proposal and adjudication.

## 5. Three levels of achievement

### Level A — bounded rediscovery

Recover known mathematical structures from declared models or observations within explicit grammars and resource budgets. Use known answers, independent exact checks, and adversarial negative cases.

Examples include identifying first integrals, polynomial interaction terms, invariant families, or known differential operators.

### Level B — cross-domain structural correspondence and transfer

Find reusable structures in independently sourced systems from genuinely different domains. Verify the appropriate mathematical relation, then test whether source-domain information improves discovery in a held-out target domain.

This is the central near-to-medium-term research objective. Transfer must beat target-only discovery and meaningful baselines under matched budgets.

### Level C — new generative mathematics

Generate conjectures or mathematical structures not already encoded by the inputs or search grammar; search for counterexamples; prove surviving claims where possible; derive new consequences; and obtain independent literature and expert review.

Level C is a high-risk ambition. It must not be claimed before Level A is reliable and Level B produces replicated evidence. The system's own novelty score is not a novelty certificate.

## 6. Current implementation boundary

The existing UMSD work is important mathematical trust infrastructure, but its scope must be described accurately.

The current structural referee path covers polynomial vector fields under a supplied invertible rational linear coordinate map, typed semantic declarations, exact rational polyhedral state domains, and bounded Farkas/Fourier–Motzkin verification. Resource exhaustion is fail-closed and unresolved rather than silently converted into a positive or negative verdict.

The existing PDE work includes a typed differential-polynomial grammar and sparse right-hand-side proposal from precomputed field jets. It does not yet solve the full raw-observation-to-validated-equation problem.

Consequently, the current implementation does **not** yet demonstrate:

- discovery of a cross-domain map from raw empirical observations;
- broad structural matching beyond supported transformation classes;
- empirical cross-domain transfer improvement;
- discovery of a previously unknown reusable scientific law;
- discovery of a foundational mathematical principle that generates multiple domains;
- new mathematics or a universal mathematical theory.

This distinction is central. A trustworthy referee is necessary for discovery, but a trustworthy referee is not itself proof that the system can discover something new.

## 7. Immediate gate sequence — do not reorder

The sequence below governs the next research phase.

### Gate 1 — finish PR #35 automation

**Status on 11 December 2026: complete.**

For head commit `38709ce771d1b2f532029db631d0bfe5cb7bb171`:

- Core engine tests, workflow run #223 (`48686870013`): passed.
- Scientific search and QPhase validation, workflow run #310 (`48686869975`): passed.

The PR remains open. Workflow success means the branch passed those automated checks; it does not equal independent fixture review or empirical validation. Do not merge until the independent review gate is satisfied and the current PR head still has both required checks green.

### Gate 2 — independent human review of synthetic controls

**Status: pending.**

The fixture set `UMSD-FROZEN-XDOMAIN-001` remains `SYNTHETIC_CONTROL_PENDING_HUMAN_REVIEW`. The review must be conducted by a human reviewer independent of the implementation and must examine the equations, units, semantic declarations, domains, counterexamples, expected results, and test-to-claim alignment.

A specific issue must be resolved for POS-001. The fixture describes a conventional population carrying-capacity logistic model and a fraction-valued autocatalytic model, while assigning both the `closed_total_pool` assumption tag. The positive semantic control is defensible only if the population state is explicitly interpreted as occupancy of a finite-capacity pool, with unoccupied capacity included in the fixed total. If that is not the intended scientific interpretation, the assumption tags must differ and the semantic result must be incompatible even though the exact dynamical identity remains true.

The independent reviewer must decide this; the implementation author or the automated test cannot self-approve it. Record reviewer, date, expertise, conflict disclosure, findings, and disposition in a versioned review record. A substantive change after review creates a new fixture version rather than silently changing the reviewed fixture.

### Gate 3 — source and freeze empirical systems from distinct domains

**Status: source audit in progress; no empirical model or dataset is frozen.**  
**Availability audit date:** 11 December 2026.

A system is eligible only when raw observations, provenance, publication, license, units, experimental design, and proposed mathematical model can be independently checked. The target law or coefficients must be hidden from the discovery path while retained in a sealed evaluation record. A public landing page alone is not enough: the actual data files, their structure, and their rights must be inspected before freezing.

#### Candidate registry and availability audit

| Candidate | Scientific domain | Verified public contents and provenance | Readiness and unresolved checks |
|---|---|---|---|
| Experimental predator–prey cycles | Ecology | Blasius et al., *Long-term cyclic persistence in an experimental predator-prey system* (Nature, 2019); dataset DOI [10.6084/m9.figshare.10045976.v1](https://doi.org/10.6084/m9.figshare.10045976.v1). The dataset record identifies ten chemostat experiments, algal prey and rotifer predator measurements plus predator life-stage characteristics, approximately 2,000 measurement days, and CC BY 4.0. The paper's data-availability statement links to Figshare. | **Priority A — accessible empirical candidate.** Retrieve all ten experiment files and verify column schemas, sampling gaps, experiment-specific conditions, and file hashes. Review the published ecological model and determine whether its functional response is within the present polynomial grammar; do not assume it is. |
| Supercapacitor discharge measurements | Electrical/electrochemical engineering | University of Innsbruck, *Supercapacitor Discharge Measurements 25F and 50F DUT-Sets*, Zenodo version 1.0, published 25 March 2026; [DOI 10.5281/zenodo.19221698](https://doi.org/10.5281/zenodo.19221698). The record provides a 78.9 MB downloadable archive of raw CSV discharge logs, with 24 curves from eight 50 F devices and 54 curves from eighteen 25 F devices across six manufacturers and multiple current levels. Data license is CC BY 4.0. The associated paper is identified as *A Standard-Aligned Framework for Voltage-Dependent Supercapacitor Characterization*, DOI [10.1109/OJIA.2026.3675690](https://doi.org/10.1109/OJIA.2026.3675690). | **Priority A — accessible empirical engineering candidate.** Inspect the archive and raw headers, pin dataset version 1.0, hash every file, and separate devices/manufacturers/currents into preregistered train/target/holdout groups. The analysis notebooks remain private, so UMSD must document its own preprocessing and model reconstruction. The governing capacitance/ESR law may be voltage-dependent and not polynomial; exact STRUCT-003 is not automatically applicable. |
| E. coli central-carbon transient measurements | Biochemical engineering / systems biology | KiMoSys EntryID30, [DOI 10.34619/7pa6-va85](https://doi.org/10.34619/7pa6-va85), concerns E. coli K-12 W3110 central-carbon metabolite measurements. The record lists an XLSX workbook and alternative metabolite and cometabolite CSV previews, with a linked Chassagnole et al. (2002) ODE model, BioModels ID [BIOMD0000000051](https://github.com/biomodels/BIOMD0000000051). The record reports mM concentrations, a glucose-fed aerobic chemostat, and manual quench sampling. | **Priority B — promising, with data-governance caveat.** Download and inspect both CSVs and the SBML/COMBINE model, reconcile measured and modelled species, handle asynchronous sampling and metabolite-specific missing values, and independently establish the data license before use. The BioModels model repository lists CC0-1.0 for the model artifact; that must not be assumed to license the separate experimental data. |
| Indomethacin concentration-time observations | Pharmacokinetics | R `datasets::Indometh` documentation describes 66 observations in three columns (subject, time, plasma concentration) for six subjects after intravenous injection. It traces the data to Davidian and Giltinan (1995), originally Kwan et al. (1976), *Kinetics of Indomethacin Absorption, Elimination, and Enterohepatic Circulation in Man*. See [R dataset documentation](https://search.r-project.org/R/refmans/datasets/html/Indometh.html) and DOI [10.1007/BF01063617](https://doi.org/10.1007/BF01063617). | **Priority C — compact model-recovery/control candidate, not primary cross-domain evidence.** Pin the R package version and source artifact, determine redistribution terms, inspect the subject-level data, and avoid random-row splits. Sixty-six observations are too few to support a broad transfer claim on their own. |
| Autocatalytic chemical reaction networks | Chemistry | Kriukov, Huskens and Wong, *Exploring the programmability of autocatalytic chemical reaction networks* (Nature Communications, 2024); 4TU dataset DOI [10.4121/0ef4bcb9-09e0-4a74-9fa1-21d467f951f4](https://doi.org/10.4121/0ef4bcb9-09e0-4a74-9fa1-21d467f951f4). The repository says experimentally obtained measurements are organized in an Origin Project (`.opju`) file; separate CSV exports are available upon request. MATLAB source files generate simulated data. | **Priority D — defer until machine-readable experimental export and rights are verified.** Do not substitute MATLAB-generated simulations for the experimental observations. Obtain the experimental CSVs, readme, assay conditions, and dataset license before selection. |

#### Current shortlisting decision

The predator–prey and supercapacitor collections are the clearest initial candidates for an auditable public-data pipeline because the records identify raw files and an explicit CC BY 4.0 license. They are genuinely different experimental domains, but that does not make them a scientifically appropriate source/target pair automatically. Their mathematical objects and admissible relation must be checked first.

KiMoSys E. coli is a valuable secondary candidate because both experimental metabolite data and an associated ODE model are discoverable, but the experimental-data license and sparse/asynchronous measurement structure remain unresolved. The chemical autocatalysis source may become a strong chemistry candidate once its experimental CSV export is obtained. Indomethacin is better treated as a small pharmacokinetic control or baseline exercise than as a primary transfer target.

#### Freeze requirements

Before any candidate becomes a frozen empirical benchmark, record:

1. exact dataset version, source URL/DOI, retrieval date, license and attribution;
2. archive and per-file cryptographic digests;
3. raw schemas, units, sampling schedule, missingness, measurement uncertainty and experiment/device/subject IDs;
4. publication model, assumptions, parameters and independent provenance for those assumptions;
5. the transformation/relation class UMSD is actually able to test;
6. sealed target truth, coefficients or model-selection record and a reproducible holdout split.

This registry remains a shortlist, not a frozen benchmark. Candidate order can change only through a documented pre-registration amendment before outcomes are examined. Do not quietly replace inaccessible or unsuitable data after preregistration.

### Gate 4 — preregister UMSD-XFER-001

**Status: not started; blocked on Gate 2 and Gate 3.**

The preregistration must identify in advance:

- the primary source and target systems and why they represent distinct domains;
- the exact structural object or substructure being transferred;
- what is known, hidden, and sealed from the discovery process;
- the permitted mathematical grammar and transformation class;
- data partitions and prevention of subject, device, trajectory, and parameter leakage;
- preprocessing, noise treatment, derivative estimation and parameter estimation;
- source-informed and target-only algorithms;
- established domain-specific and symbolic baselines;
- equalized compute, model-size, sample and stopping budgets;
- positive and negative controls;
- primary metrics, uncertainty intervals, exclusions and stopping rules;
- exact/numerical/formal referees and forward validation;
- reproducibility, licensing and replication requirements.

The primary comparison must be source-informed target discovery versus target-only discovery at matched budgets. Additional baselines should include a structural-fingerprint/no-transfer method, a shuffled or irrelevant-source placebo, random/degree-matched structural priors where applicable, and relevant established methods such as SINDy/STLSQ, PySR or domain-specific model-discovery tools.

Do not choose target examples or tune the grammar after viewing target outcomes. If the task requires a relation that current code cannot represent, either build and independently test that relation before the preregistration or define a narrower, implementable benchmark. Do not describe a numerical approximation as exact equivalence.

### Gate 5 — execute and independently assess transfer

**Status: not started; blocked on Gate 4.**

At minimum report:

- exact structural recovery or term/substructure recovery under a preregistered canonicalization;
- target held-out predictive performance where prediction is part of the task;
- target sample efficiency and search/compute cost;
- false-match rate on negative controls;
- stability under noise, sampling and coordinate/unit perturbations;
- uncertainty and abstention rates;
- independent referee pass/fail/unresolved outcomes;
- performance against every preregistered baseline;
- confidence intervals and replication results.

A transfer claim is justified only if source information improves the primary target-discovery outcome over target-only discovery and relevant baselines without an unacceptable increase in false matches. A single favourable example is not enough. Report negative or inconclusive results as results; do not rescue them with post hoc heuristics.

## 8. Required benchmark design principles

### 8.1 Separate full-system equivalence from reusable substructure transfer

Not every useful cross-domain relation is equivalence of complete vector fields. XFER-001 must say whether it tests:

- complete-system equivalence;
- a shared invariant or symmetry;
- a repeated algebraic/network motif;
- a shared operator or component;
- a universality/coarse-graining relation; or
- a generative construction.

These are different benchmark tasks with different proof obligations. The present exact linear-conjugacy gate is appropriate only for the first category within its supported scope.

### 8.2 Keep inference and proof separate

Data-driven parameter estimates are generally uncertain real-valued quantities. They must not be rounded to rationals and then presented as exact scientific facts. Use a staged procedure:

1. infer a candidate with uncertainty from observations;
2. test it on untouched observations and new conditions;
3. establish parameter identifiability and stability;
4. only then test exact identities under a clearly stated symbolic/rational model, if appropriate;
5. report the exact mathematical claim separately from the empirical evidence supporting the model.

### 8.3 Match budgets and prevent leakage

Source-informed and target-only methods must receive matched target data, compute, model capacity, and stopping opportunities. The source-informed method may use the declared source artifact but must not receive target parameters, labels, fitted target equations, or target-derived grammar edits. Use held-out subjects/devices/experiments where possible, not random rows from the same trajectory alone.

### 8.4 Treat domain assumptions as testable metadata

Units, quantity kinds, open/closed conditions, forcing, boundary conditions, and state domains must have provenance. A metadata checker can show that declarations are internally compatible; it cannot establish that the experiment satisfied them. Domain review is part of the evidence, not an optional narrative afterthought.

## 9. Research decision rules and falsification

UMSD should narrow or reject a proposed structure when:

- the correspondence disappears after units, state domains, boundary conditions, or variable roles are correctly represented;
- source information fails to outperform target-only discovery or simple baselines;
- matches are common in negative controls or depend on a loose transformation class;
- the result is unstable under reasonable perturbations or alternative estimators;
- the shared representation needs so many exceptions that the claimed common structure has no predictive value;
- the result depends on test leakage, planted examples, or post hoc grammar changes;
- the result cannot be independently checked or reproduced.

A failed transfer experiment is not a failure of the research process. It is evidence that a hypothesised correspondence is absent, weak, or not useful under the tested conditions.

## 10. Repository housekeeping and current status

- PR #35 (`UMSD: add versioned synthetic cross-domain control fixtures`) has both required workflows green as of 11 December 2026: Core run #223 and Scientific search/QPhase run #310. The PR remains open pending independent human review.
- `UMSD-FROZEN-XDOMAIN-001` remains a synthetic regression calibration set. It is not empirical validation, independent discovery, transfer evidence, or proof of new mathematics.
- Branch `research/umsd-017-farkas-arithmetic-budgets` was created while checking the Farkas-budget work. It is identical to `stage` (zero commits ahead and zero behind) and contains no additional implementation to merge.
- PR #32, #33 and #34 hardened the exact structural/domain referee and resource-abstention behaviour. This is foundational trust infrastructure, not a demonstrated scientific transfer result.

## 11. Claim discipline

Until empirical models have been independently sourced, frozen and tested under a preregistered protocol, UMSD may claim that it has implemented and tested specified exact mathematical referees on constructed controls. It may not claim cross-domain discovery, transfer improvement, empirical universality, or new foundational mathematics.

The research ambition remains broad. The execution remains narrow, staged, falsifiable, and evidence-led.

## 12. References and candidate data sources

1. Blasius, B., Rudolf, L., Weithoff, G., Gaedke, U. & Fussmann, G. F. (2019). *Long-term cyclic persistence in an experimental predator-prey system*. Nature. Dataset DOI: [10.6084/m9.figshare.10045976.v1](https://doi.org/10.6084/m9.figshare.10045976.v1).
2. Kriukov, D. V., Huskens, J. & Wong, A. S. Y. (2024). *Exploring the programmability of autocatalytic chemical reaction networks*. Nature Communications 15, 8289. Dataset DOI: [10.4121/0ef4bcb9-09e0-4a74-9fa1-21d467f951f4](https://doi.org/10.4121/0ef4bcb9-09e0-4a74-9fa1-21d467f951f4).
3. Kwan, K. C., Breault, G. O., Umbenhauer, E. R., McMahon, F. G. & Duggan, D. E. (1976). *Kinetics of Indomethacin Absorption, Elimination, and Enterohepatic Circulation in Man*. Journal of Pharmacokinetics and Biopharmaceutics 4, 255–280. DOI: [10.1007/BF01063617](https://doi.org/10.1007/BF01063617). Data documentation: [R datasets::Indometh](https://stat.ethz.ch/R-manual/R-devel/library/datasets/html/Indometh.html).
4. Hanschek, A. J. et al. (2026). *Supercapacitor Discharge Measurements 25F and 50F DUT-Sets*. Zenodo, version 1.0, CC BY 4.0. [10.5281/zenodo.19221698](https://doi.org/10.5281/zenodo.19221698). Associated paper: *A Standard-Aligned Framework for Voltage-Dependent Supercapacitor Characterization*, [10.1109/OJIA.2026.3675690](https://doi.org/10.1109/OJIA.2026.3675690).
5. Chassagnole, C. et al. (2002). *Dynamic modeling of the central carbon metabolism of Escherichia coli*. Biotechnology and Bioengineering. Experimental data: KiMoSys Data EntryID 30, [10.34619/7pa6-va85](https://doi.org/10.34619/7pa6-va85); associated model: BioModels [BIOMD0000000051](https://github.com/biomodels/BIOMD0000000051). Treat the experimental-data license and model-artifact license as separate questions.

---
**Decision:** Preserve the foundational UMSD ambition, but do not move from synthetic referee controls to claims of empirical transfer until every gate above has passed.
