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
- A number that is not a number never passes a gate. Limits and thresholds must be finite; a reported resource use of NaN, infinity or a negative value is a violation; the unique decision needs the value `True` from the adapter. Before 7 December 2026 a time limit of NaN never expired and a usage of NaN passed every limit ([check_6bbdc0d.md](check_6bbdc0d.md), second round).
- Keep discovery, model selection, forward testing, and replication data separated.
- Preserve uncertainty, units, provenance, and assumptions as first-class data.
- Optimise multiple resource dimensions explicitly; do not silently trade scientific validity for speed or compactness.
- Compare baselines on identical inputs, hardware, objectives, and budgets.
- Report negative results and failed hypotheses, not just winners.
- Never confuse a program that fits examples with a scientific law or a causal explanation.

## Current implementation boundary

Implemented now: generic scientific lifecycle contracts and evidence gating; generic named resource budgets; QPhase-N resource accounting and the default 61-qubit cap in its ensemble; objective-aware candidate ranking; and explicit non-optimality reporting.

Still required for a genuinely broad scientific platform: independently benchmarked and mature adapters for additional fields, typed data/provenance and unit systems, uncertainty-aware evaluators, validated measurement-error models, experiment-design adapters, external replication integrations, hardware-aware quantum compilation, and controlled baseline comparisons. The eight domain-specific adapters beyond scalar equation discovery remain experimental prototypes; synthetic CI tests verify software behaviour, not discovery performance on real chemistry, ecology, spectroscopy or materials datasets. The architecture shares governance without pretending that one evaluator can validate every science.


## First quantitative science adapter: sparse polynomial equation discovery

The first concrete science adapter is implemented in src/equation_discovery.py. It searches a bounded monomial basis up to a configured degree and term count, with a hard max_basis_terms cap to prevent combinatorial basis construction from exhausting memory. It fits coefficients on the training split and returns symbolic candidate equations. A truncated basis is explicitly recorded as incomplete. It does not claim general physical-law discovery: it is a transparent sparse-regression baseline for scalar response relationships.

The adapter requires distinct data roles:

- training: coefficient fitting and candidate generation only;
- adjudication: independent scalar equation evaluation against a configured normalised-residual threshold, and a check that every term helps;
- stability: refit the fixed symbolic support on separate stability splits and measure coefficient drift, and check on each of those splits that every term helps;
- frozen forward: evaluate the untouched candidate, without refitting, on observations that leave the training range;
- replication: evaluate that same candidate on a separate replication dataset.

Three rules were added on 7 December 2026, after a check with noisy data ([check_6bbdc0d.md](check_6bbdc0d.md), section 7) found that the adapter validated equations that explain nothing:

- **Error relative to spread.** The normalised error is the root-mean-square error divided by the pooled standard deviation of the observations about their own mean (`scientific_search.normalised_rmse`). A model that explains none of the variation scores about one. Before, the error was divided by `max(std(y), mean(|y|))`, and for observations far from zero any model passed: pure noise around 100 validated all 16 candidates. The dynamics, reaction-network, population and materials adapters carried the same function and now use the shared one.
- **Every term must help.** The support without a term is refitted on the training split and scored on held-out data; the term stays only if that score is worse by more than `min_term_rmse_gain` (5% by default). A support with a term that does not help is rejected. Before, a true law was validated together with every superset that added near-zero terms (8 to 172 validated candidates per run in the check). Since the second round of the check the rule is `scientific_search.term_support`, shared by all five fitting adapters, and it runs on the adjudication split and again on every stability split: one held-out split of 30 samples lets a term that does nothing through about once in a hundred cases, three independent splits once in 200,000 simulated cases.
- **The forward test must extrapolate.** At least `min_forward_extrapolation_fraction` of the forward split (20% by default) must have a variable outside the range seen in training, and the error on that part must pass on its own; otherwise the forward stage is `unresolved`. Inside the training range a polynomial can match a square root, a sine or a ratio closely, and in the check such polynomials passed every gate in 19 of 30 runs when no split left that range. Setting the fraction to zero switches the rule off; the evidence record then shows that the forward split did not extrapolate.

On the twelve noisy textbook relations of the check, with forward and replication data from a range 50% wider than training: each of the six polynomial laws is validated alone in 30 of 30 runs, and no polynomial is validated for the six non-polynomial relations in 30 runs. With every split from the training range nothing is validated. On null data nothing is validated. These are synthetic data with 1% noise; they say nothing about performance on measurements.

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


## Additional scientific model adapters

The following three adapters extend the original scalar response-equation baseline. They implement different scientific model families and use validation logic that is not delegated to the proposer. Their tests are synthetic and controlled; this verifies software behavior on known systems, not scientific discovery performance on field data.

### The four fitting adapters on noisy data (7 December 2026)

Until the second round of the check ([check_6bbdc0d.md](check_6bbdc0d.md)) the dynamics, reaction-network, population and materials adapters had only been tested on exact data. Run with noise, none validated anything on a target that depends on nothing or on data from outside its family. But a planted model was always validated together with every candidate that adds a term to it, and the reaction-network adapter validated nothing once its data had any noise. What changed, for all four:

- **Every term must help**, as in the equation adapter above. With the term left out and the rest refitted on the training split, the held-out prediction must get worse by more than `min_term_rmse_gain` for at least one observed variable, and must not get better over all variables together. The rule runs on the adjudication split and on every stability split.
- **What the tolerance means.** `max_normalized_rmse` is a share of the spread of the data: 3% by default, 5% for materials. Noise at or above it leaves little or nothing validated (the planted model in 0, 1 and 2 of 5 runs at 3% noise for dynamics, population and reaction networks; none at 5% and 10%). The adapters do not estimate the noise; a user with noisier data has to raise the tolerance knowingly.

With 1% noise and the default tolerances, over 100 seeds each, the planted vector field, reaction network and interaction graph are each the only candidate validated in 100 of 100 runs. These are synthetic data with independent Gaussian noise and one planted model per adapter.

### Dynamical systems and system identification

`src/dynamics_discovery.py` implements `PolynomialDynamicsAdapter` for autonomous first-order vector fields:

```
dx/dt = f(x)
```

The proposer enumerates bounded sparse polynomial supports and fits all state derivatives jointly. The referee independently evaluates each symbolic monomial term against held-out derivative observations. Stability refits the fixed support on separate samples. Frozen forward and replication gates numerically integrate the candidate with RK4 from unseen initial conditions and compare complete trajectories without refitting. Missing trajectory sets remain unresolved; non-finite integration or excessive rollout error fails validation.

This model family is useful as a starting point for mechanics, system identification, control, and some biological or environmental dynamics. It is limited to autonomous polynomial vector fields with derivative observations; it does not yet infer latent variables, delays, stochastic differential equations, discontinuities, forcing functions, or conserved quantities. Errors are pooled over the state variables, so a state whose derivative varies much less than the others' hardly counts in the residual gate.

### Chemical reaction-network kinetics

`src/reaction_network_discovery.py` implements `MassActionReactionNetworkAdapter`. It searches combinations from an explicitly supplied reaction-channel library and estimates non-negative elementary mass-action rate constants. Each candidate reaction is checked against the supplied elemental composition matrix before search; the independent referee recomputes mass-action rates directly and checks both held-out derivatives and observed elemental balance. Stability refits rate constants on independent concentration data. Frozen forward and replication gates integrate concentration trajectories with RK4 and check non-negative concentrations and elemental conservation.

Two tolerances are kept apart since 7 December 2026. `conservation_tolerance` (1e-9 by default) governs what is exact by construction: the balance of each reaction, the element totals along the model's own trajectories, and how far below zero a concentration may be. `max_normalized_element_imbalance` governs the measured derivatives: for each element, the root-mean-square rate of change of its total, divided by the length of the element's row and by the spread of the derivatives, must stay within the limit; left unset, the limit is the residual tolerance in force. Before, the measured derivatives had to conserve the elements to within `conservation_tolerance`, which no measured data set does, and raising that tolerance also loosened the balance required of the reactions. Measured concentrations below zero are refused, so values that noise takes below zero have to be clipped first.

This is a chemistry/biochemistry-specific model, not an unrestricted reaction-discovery engine. The reaction topology must be supplied as a candidate library, and atom counts must be supplied for each species. The current implementation does not parse molecular structures or spectra, discover candidate chemistry from first principles, model charge unless encoded as an additional conserved row, handle reversible thermodynamics automatically, or include enzyme saturation and activity corrections.

### Ecological population dynamics

`src/population_dynamics.py` implements `GeneralizedLotkaVolterraAdapter` for:

```
dN_i/dt = N_i (r_i + sum_j A_ij N_j)
```

It searches bounded interaction supports and fits per-capita growth/interactions. Its separate ecological referee checks held-out derivatives, the extinction boundary condition (zero population cannot spontaneously acquire a non-zero derivative under this model), and optional interaction-sign priors supplied by the researcher. Stability refits the same interaction graph. Forward and replication gates integrate the frozen model and reject negative abundance trajectories or excessive trajectory error.

Where a population is absent, its measured rate of change must be zero to within `boundary_tolerance` (1e-9 by default). With noisy rates and such samples in the data the adapter proposes nothing until the caller raises that tolerance to the size of the noise; this is left as designed and stated by a test.

This is a structured baseline for population/community dynamics, not a general model of ecosystems. It assumes generalized Lotka–Volterra structure and does not infer migration, age structure, spatial effects, environmental forcing, disease compartments, or stochastic ecological processes.

### Spectrum-first fragment and neutral-loss discovery

`src/spectral_discovery.py` implements `SpectralFormulaDiscoveryAdapter`. It starts with a declared precursor elemental inventory and high-resolution MS/MS peaks; no reaction-channel library or product graph is supplied. For each selected peak it enumerates all bounded precursor-subformula assignments within the declared ppm tolerance, charge state and adduct/ion offset. Each hypothesis includes an elemental fragment formula and the complementary neutral-loss formula. The referee independently recomputes exact masses and checks that every fragment and neutral loss conserves the precursor atom inventory. Separate adjudication, stability, frozen-forward and replication spectra are required for promotion; missing or contradictory spectra lead to unresolved or rejected candidates. Formula-assignment enumeration is capped and reports incompleteness.

This is direct spectrum-driven discovery of fragment-composition and neutral-loss hypotheses. It is not a full fragmentation-mechanism reconstruction: many constitutional isomers share an elemental formula and exact mass, and this adapter does not infer a unique bond graph, rearrangement sequence, collision-energy pathway, ionization chemistry or transition state. The independent graph-based adapter above adds bond-edit proposals when reactant and product structures are available. Combining both can narrow hypotheses, but neither result alone establishes a chemically complete mechanism.

### Structure-derived molecular reaction discovery

`src/molecular_discovery.py` implements `MolecularReactionDiscoveryAdapter`. Unlike the mass-action adapter above, it does not require the user to provide a reaction-channel candidate library. It accepts a reactant molecular graph and a product molecular graph (atoms with element/isotope labels and bonds with bond orders), enumerates element/isotope-compatible atom mappings, and derives the implied broken, formed, and bond-order-changed edges. Search is explicitly bounded by atom-mapping and bond-edit limits, and the result reports whether the mapping space was exhausted.

The independent referee reconstructs the mapped product graph from scratch, verifies a complete atom bijection, isotope-resolved elemental balance, supported valence bounds, and exact agreement between the graph transformation and the proposed bond edits. It then predicts simple product fragments by cutting individual product bonds and compares their monoisotopic masses with independently supplied high-resolution MS/MS peaks under an explicit charge/adduct offset and ppm tolerance. Stability, frozen-forward and replication spectra are separate inputs; missing spectra are unresolved and corrupted forward/replication evidence blocks promotion.

This is genuine graph-derived single-step reaction-hypothesis generation from molecular structures, with mass-spectral corroboration. It is not yet a full chemical-mechanism engine: the current interface accepts graph-native structures rather than parsing arbitrary SMILES, MOL/SDF or CIF files; it handles one reactant graph to one product graph; it does not search multi-step intermediate pathways, infer transition states or activation barriers, model solvent/catalyst/electrochemical conditions, simulate isotope envelopes or collision-energy-dependent fragmentation, or discover reaction products from spectra alone. Symmetry-equivalent atom mappings may remain indistinguishable even when the spectrum passes, so the adapter intentionally does not claim uniqueness. The supported element/mass/valence table and single-bond fragment model are explicit prototype limits.

### Materials structure/property discovery

`src/materials_discovery.py` implements `MaterialsStructurePropertyAdapter`. It accepts periodic structures as species, fractional coordinates and a 3x3 lattice, computes reproducible composition/geometry descriptors (including atomic-number/electronegativity statistics, covalent-radius statistics, mass density, volume per atom, nearest-neighbour distances and coordination), and enumerates bounded sparse equations for a measured material property.

The target property must declare its unit. Descriptors retain their units in the candidate record; the model fits dimensionless standardized descriptor variables, so each fitted coefficient has the declared target-property unit. The candidate carries a coefficient covariance estimate and residual scale; independent validation checks predictive-interval coverage as well as normalized error. Optional physical bounds on the target are enforced on adjudication, frozen-forward and replication sets. Stability refits the fixed descriptor support rather than allowing a new model to replace the candidate.

Descriptors that are close to each other can stand in for one another. In the noise runs of the check a property planted on the mean atomic number is also matched, within the 5% tolerance, by the pair of mean atomic mass and mean valence electrons, and that pair is validated beside the planted relation on exact data and at 1% noise. The result is then several hypotheses, which is what the data support at that tolerance.

This is structure-derived property-relationship discovery, not merely fitting a supplied feature matrix. It can propose interpretable structure/property hypotheses from crystal structures and measured labels. It does not yet read raw CIF/POSCAR files, perform electronic-structure calculations, infer oxidation states or magnetic order, model defects/surfaces/phonons/finite-temperature effects, or establish causal mechanisms. Its elemental descriptor table is deliberately finite and its nearest-neighbour geometry uses a basic minimum-image approximation; real materials use requires comparison with validated domain baselines, unit conversion/provenance controls, uncertainty calibration, and independent measured datasets.

### Package use

The adapters are importable from `nnps` or their top-level modules:

```python
from nnps import (
    PolynomialDynamicsAdapter,
    MassActionReactionNetworkAdapter,
    GeneralizedLotkaVolterraAdapter,
    ScientificBudget,
    run_scientific_search,
)

result = run_scientific_search(
    PolynomialDynamicsAdapter(max_degree=2, max_terms=3),
    problem,  # separate derivative, stability, forward-trajectory and replication sets
    budget=ScientificBudget(time_limit_seconds=30, max_candidates=2000),
)
```

All adapters set `uniqueness_supported = False`: a bounded model family, supplied reaction library, or finite interaction grammar cannot establish that no alternative scientific explanation exists. A candidate that passes means only that it survived the stated model-specific tests and thresholds. It is not automatically a causal mechanism, universal law, calibrated uncertainty statement, or experimentally confirmed result.

### Remaining field-specific work

Mathematics/quantitative equation fitting, deterministic dynamical systems, elementary reaction kinetics, generalized Lotka–Volterra population dynamics, graph-derived single-step molecular transformations, spectrum-derived fragment/neutral-loss hypotheses, bounded reactant-only multi-step product-pathway generation constrained by MS/MS, and periodic-structure property relationships now have experimental adapters. These remain synthetic-test-validated prototypes; real scientific performance is not established by the current CI suite. Astronomy, climate and Earth-system science, engineering design beyond current ODE/GLV examples, and biomedical research still need field-specific data models, validators and benchmarks. Across chemistry and materials, the remaining decisive gap is real-data and external-calculator validation rather than basic file ingestion. No generic polynomial fit should be treated as a substitute for those domain models.


**Frozen-trajectory input contract:** for each dynamics, chemistry, or population trajectory, the supplied initial state (`x0`, `c0`, or `n0`) must match the first frozen reference observation. Rollouts use that declared initial state and the supplied time grid without refitting. Chemical integrations check intermediate RK4 states as well as final concentrations for non-negativity; the chemical validator checks elemental drift in both simulated and reference trajectories. Population integrations likewise reject negative intermediate abundance states.


### Reactant-only product and mechanism hypothesis discovery

src/reactant_only_mechanism_discovery.py implements ReactantOnlyMechanismDiscoveryAdapter. This closes a more specific gap than merely mapping a supplied reactant graph to a supplied product graph: **the product graph is not an input**. The proposer starts with reactant graph(s) and generates product-graph hypotheses using a bounded graph-edit grammar:

- cleavage of an existing bond;
- formation of a new bond;
- integer bond-order changes;
- two-bond rearrangements that break and reform bonds across four distinct atoms.

Each candidate preserves the atom and isotope inventory and the formal charge on each atom. The independent referee parses the candidate product graph afresh, checks atom/charge/valence constraints, independently reconstructs the edits, then predicts fragment compositions from product-graph bond cleavages and matches their exact masses against separate MS/MS peak lists. Candidates are streamed to the shared independent referee as soon as they are generated, so the search does not consume its entire wall-clock budget before adjudication begins. Training-spectrum agreement ranks and evaluates proposals; when external energy evidence is compulsory, even weak spectral proposals reach the energy gate and remain unresolved if that evidence is absent. Promotion still requires adjudication, stability, frozen-forward and replication spectra to agree. Both candidate graph count and graph-edit hypothesis generation have hard caps; hitting either cap marks the search incomplete.

This is the strongest current "not just supplied-model optimisation" chemistry example: NNPS proposes possible product connectivity from reactant structures alone and tests those hypotheses against mass-spectral evidence. It does **not** yet infer reaction rates, transition-state geometries, activation energies, solvent/catalyst effects, electron transfer, or multi-step pathways. The graph-native interface still requires the reactant structure to be supplied in the documented format, with explicit hydrogen atoms when hydrogen transfer matters. The supported atom/valence table is finite. MS/MS evidence is a discriminator, not a proof that a pathway is chemically feasible; predicted fragments use a single-bond-cleavage approximation. Real laboratory validation and comparison against cheminformatics/quantum-chemistry systems remain outstanding.


## Extended molecular chemistry and reaction-pathway capabilities

### Molecular input representation

The optional chemistry extra provides RDKit-backed SMILES, MOL-block and SDF readers in src/molecular_io.py. The graph conversion record preserves element, isotope, formal charge, radical electron count, atom-map number, aromaticity, chiral tag, CIP label, bond order, bond stereo/direction and hydrogen metadata. Explicit hydrogens can be materialized before proposing proton-transfer or bond-cleavage operations. Parsing/sanitization failure is an error, not a silently repaired graph.

The original single-step molecular graph mapper remains useful when a product is already known. The new src/reaction_pathway_discovery.py adapter accepts reactant structures as SMILES, MOL-block, SDF, or graph-native inputs; it does not require the product graph or a reaction-channel library. It searches a bounded multi-step graph-edit space. It can propose bond cleavage/reformation, bond-order changes, homolytic/heterolytic intermediates, radical/ion recombination, explicit-H transfers and (when enabled) intramolecular charge redistribution. Total formal charge and isotope-resolved atom inventory are conserved; RDKit sanitization and a separate graph/electron-state referee check each intermediate. Search limits cover atom count, pathway depth, states, candidates and fragment-cut hypotheses. Exhaustion is reported as incomplete, never as uniqueness.

Reaction conditions (source provenance, temperature, pressure, solvent, catalysts, pH and optional electrochemical/photochemical fields) are carried into every candidate. Their presence alone does not constitute a kinetic or thermodynamic calculation.

For collision-induced dissociation, `src/cid_physics.py` adds a reduced, instrument-calibratable harmonic-RRKM model. `fit_cid_energy_calibration` fits an empirical collision-energy to internal-energy distribution and an m/z detector-response curve, requiring independent held-out energy calibrants and detector standards before a calibration receives the `CALIBRATED` status. Instrument model/serial/software, collision gas, pressure, gas temperature, collision-cell residence time, precursor charge, source provenance and valid energy/m/z ranges are bound to that calibration. Extrapolation beyond its calibrated ranges is rejected.

A fragmentation channel can be built from a converged, provenance-bearing reactant/transition-state/product quantum-chemistry record. Its threshold includes a harmonic zero-point correction; its RRKM state-counting input uses the reactant and transition-state normal modes, with the single imaginary reaction coordinate excluded. A channel network declares atom-map-resolved broken bonds, retained ion atoms, ion charge and any downstream fragment channels. NNPS derives fragment formula mass from the molecular graph, then predicts competing and sequential ion populations by solving a continuous-time first-order kinetic network with a bounded scaling-and-squaring matrix exponential over the calibrated internal-energy distribution and collision-cell residence time. The detector-response model is only used within the m/z interval spanned by its standards; out-of-range ions are rejected rather than extrapolated. The predicted profile is corrected by the held-out detector-response calibration and scored against observed m/z **and relative intensities**, including penalties for unmatched measured intensity.

The former bounded cut-bond estimator remains available only as an explicitly labelled `bounded_graph_cut_surrogate` with `UNAVAILABLE_UNCALIBRATED` CID status. By default, the multi-step pathway adapter requires calibrated CID for promotion; exploratory use can opt out, but that route cannot satisfy the calibrated-CID referee. This RRKM implementation is materially more physical than a cut-count heuristic, but it is still a reduced harmonic/unimolecular model: it does not explicitly integrate individual ion-neutral collision trajectories, conformer interconversion, non-adiabatic transitions, anharmonic state densities or a full collisional-radiative master equation. Its output is therefore a calibrated RRKM estimate, not a universal first-principles CID simulation.

The optional spectral-physics module convolves natural isotope abundances using RDKit isotope masses, returns a bounded envelope with completeness and omitted-probability accounting, and compares observed isotope peaks by one-to-one matching. A formula assignment or isotope-envelope similarity is supporting evidence, not proof of a unique molecular graph.

### Transition-state and reaction-energy evidence

src/reaction_energy.py validates *external* quantum-chemistry records. A passing transition-state record requires converged reactant, transition-state and product energies at consistent declared theory/solvent/temperature/charge/multiplicity settings, provenance, residual TS force below a configured threshold and exactly one imaginary vibrational mode. Multi-step pathways require one compatible energy triplet per step and continuity between adjacent product/reactant states.

An ASE climbing-image NEB helper still reports a path profile and never equates the largest NEB image with a transition state. The new `refine_ase_neb_transition_state` workflow seeds ASE's dimer minimum-mode search from the NEB path tangent, refines the saddle candidate, and runs an ASE finite-difference Hessian. Certification requires converged dimer refinement, a residual-force threshold, exactly one significant imaginary mode (near-zero numerical modes are ignored using a configurable cutoff), and a minimum overlap between that mode and the NEB reaction coordinate. With complete engine/theory/solvent/charge/multiplicity provenance and an explicit electronic-convergence declaration, it also computes finite-difference endpoint Hessians, rejects reactant or product endpoints with significant imaginary modes, recomputes reactant/refined-TS/product energies, and sends the complete record through the independent TS evidence validator. The resulting record contains the reactant normal modes needed to construct harmonic-RRKM channels. `run_ase_neb_path(..., certify_transition_state=True)` exposes this end-to-end route; only an evidence record that passes the independent validator changes `transition_state_verified` to true. Missing provenance, unconverged endpoints, a non-converged dimer, multiple/no significant imaginary modes or a poorly aligned mode remain unresolved or invalid.

NNPS does not bundle or install ORCA, Gaussian, VASP, Quantum ESPRESSO or a DFT parameterisation. The CI test uses an analytic synthetic double-well calculator to verify the dimer/Hessian mechanics; it is not a real chemical reaction or a DFT benchmark. Actual chemistry still needs a configured electronic-structure calculator and independently reproduced frequencies/energies. Thermal/entropic corrections are not inferred from ASE potential energies; the generated calculator record is electronic energy unless an external calculation explicitly provides validated enthalpy or Gibbs free energy. A pathway remains unresolved when `require_energy_evidence` is true and external records are absent.

### Chemistry limits that remain

The new pathway grammar is bounded and intentionally transparent. It is not a universal chemical reaction grammar and does not guarantee that each graph edit is kinetically accessible. The RRKM CID route requires the investigator to supply a complete competing-channel network and independent QM frequency/barrier records; it does not yet discover every fragmentation channel automatically. The energy-transfer calibration is empirical and instrument/session-specific, and CI fixtures are synthetic rather than laboratory calibration evidence. Full collision dynamics, conformer interconversion, anharmonic/non-adiabatic effects, solvent/catalyst effects from first principles and electrode kinetics remain outside this model. Real chemical use still requires blinded MS/MS datasets over multiple collision energies, independently held-out calibration and validation samples, instrument-to-instrument transfer studies, and comparison against experimental CID simulators and configured quantum-chemistry baselines.

## Extended materials structure/property capabilities

The optional materials extra provides ASE-backed CIF and POSCAR/VASP text readers in src/materials_io.py. They produce a stable NNPS schema containing species, fractional coordinates, lattice and periodicity, with available oxidation-state, occupancy, surface/defect and magnetic-moment metadata retained when present.

src/materials_features.py is now used directly by MaterialsStructurePropertyAdapter. It keeps the original thirteen features in their original positions and adds explicit context-availability features for oxidation states, magnetic moments, defects, surfaces, phonon frequencies, temperature and vacancy concentration. Element masses/atomic numbers/covalent radii can be obtained from ASE for symbols outside the local descriptor table; missing electronegativity/valence descriptors are marked through coverage features rather than fabricated. Minimum-image distances use ASE's robust geometry routine when available, with a bounded 3-D closest-lattice-vector fallback; large or highly skewed image searches fail with a clear ASE requirement.

src/ase_calculations.py is a provenance-preserving bridge to a researcher-supplied ASE calculator. It records total/per-atom energy, forces, maximum force, optional stress, declared units and convergence/provenance metadata. It can run an installed interatomic-potential or electronic-structure calculator supplied by the caller; it does not choose a calculator or claim DFT results on its own.

Oxidation, magnetism, defects, surfaces, phonons and finite-temperature properties are only populated when their source data is actually provided. The descriptor model remains a sparse interpretable baseline. It is not a charge-density model, interatomic potential, phonon solver or defect-formation-energy calculation.

## What code changes cannot establish

The file adapters, graph search, descriptor and calculator interfaces close several implementation gaps, but they cannot substitute for measurements. No real-world chemistry/materials validation claim is made from synthetic tests. A scientifically credible next stage must run blind, versioned real MS/MS and measured materials datasets, publish data provenance/splits, compare against established baselines on identical inputs, and replicate with an independent measurement or calculation pipeline. Quantum-chemistry evidence is only as trustworthy as its engine, method, basis, convergence, solvation and provenance.


## Quantum error-correction adapter: QEC-X

The separate QEC-X module in src/qec_x.py implements an initial bounded CSS and general-stabilizer search. Its proposer generates Steane/Hamming CSS and small hypergraph-product families plus a non-CSS five-qubit perfect stabilizer reference and general-Pauli encodings of small CSS candidates. Independent referees recompute CSS GF(2) commutation/rank/distance and general binary-symplectic commutation/rank/distance. The stabilizer referee also performs phase-aware row reduction to reject dependent +1 generators that imply -I. Exact distance uses increasing-weight exhaustive search with explicit state/time budgets; budget exhaustion returns UNRESOLVED. Candidate records are content-addressed and no code is automatically promoted.

QEC-X includes exact maximum-likelihood decoding for CSS iid X/Z data errors and for general iid depolarizing data errors, each assuming perfect syndrome measurement. These are finite-size model evaluations, not threshold results or practical-decoder benchmarks. QECXScientificAdapter exposes QEC-X through the shared System.scientific_search lifecycle: mathematical adjudication and equivalent-presentation invariance are checked, forward evaluation requires pre-registered same-n,k baseline cases, and independent replication remains UNRESOLVED because a separate verifier/decoder is not yet implemented. It does not yet model circuit-level gate/measurement faults, leakage, coherent or correlated noise, repeated syndrome rounds, decoder implementation overhead, hardware layout, or routing. The bounded constructor family remains incomplete, so uniqueness is disabled.

See docs/qec-x.md for the precise mathematical definitions, use, tests, and remaining validation gates. QEC-X and QPhase-N remain distinct adapters: circuit equivalence does not establish error-correction capability, and a valid CSS code does not establish an efficient fault-tolerant circuit implementation.
