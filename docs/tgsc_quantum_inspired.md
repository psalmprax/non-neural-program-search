# TGSC — quantum-inspired tensor-geometric symbolic computing

**Status: proposed research extension of GICO-X, QPhase, RDTE and RME;
not a new implemented subsystem, universal quantum computer or claim of
quantum advantage.** Recorded 14 December 2026 from the owner's question
about the resemblance between tensor geometry and quantum circuits.
See [tensor geometry comparison](tensor_geometry_vs_transformers.md),
[tensor integration](tensor_geometry_integration.md) and
[ordered TODOs](rdte_rme_todo.md).

## Mathematical relationship

Every finite quantum circuit with specified input states, gates and output
amplitudes can be represented as a tensor network. A state carries tensor
indices, a gate is a tensor with input/output indices, and connecting
indices represents contraction. Quantum amplitudes are complex, and
interference is addition of amplitudes before computing probabilities.

A two-dimensional index can describe a qubit; a nonseparable normalized
state can describe entanglement. Flattening rank across a cut of a pure
bipartite state equals its Schmidt rank over the appropriate complex field.
These connections do not make all tensor networks physical quantum circuits.
Physical realizability requires suitable normalization, unitary/isometric
gates or well-defined quantum channels, measurement semantics, and resource
and success-probability accounting. Arbitrary local linear restriction may
be nonunitary or physically require probabilistic postselection. Never
treat mathematical feasibility of a tensor restriction as deterministic
physical gate realizability.

### Shared-label example

The existing GICO-X resource tensor with binary shared label on three sites is

    T = e0 ⊗ e0 ⊗ e0 + e1 ⊗ e1 ⊗ e1.

Interpreting its entries as amplitudes and normalizing gives the GHZ state

    |GHZ> = (|000> + |111>) / sqrt(2).

For example H on the first qubit followed by CX from the first to second
and second to third prepares this state from |000>. This is a mathematical
example, not a circuit supported end-to-end by the current QPhase language.
Shared-label tensors are not a physical operation that copies arbitrary
unknown quantum states. The no-cloning restriction remains intact.

### Classical simulation and cost

A dense n-qubit pure state needs 2^n complex amplitudes (16*2^n bytes in a
complex128 dense array, excluding overhead). An open-boundary matrix product
state (MPS) with physical dimension 2 and maximum bond dimension D needs
at most 2*n*D^2 entries; the actual count can be smaller at boundaries.
For D=2 this is at most 8*n entries. This compact form is possible exactly
only for states with the required bounded Schmidt ranks; a general state
may require exponential D. A small input description does not guarantee
small intermediate contraction cost. Tensor-network simulation benefits
from favorable width/entanglement structure, not a generic removal of
exponential quantum simulation complexity. Classical interference arithmetic
alone gives no physical quantum speedup.

Tree tensor networks (TTN) and multiscale entanglement renormalization
(MERA) are candidate representations to investigate, not mandatory
architecture or guarantees of compression.

## Current repository inventory

Source and documentation reviewed at 2d9447e5 (descendant of PR #41
head 0063410f); existing tensor geometry inventory is retained.

| Existing component | Scope |
|---|---|
| GICO-X (gico.py, gico_search.py, gico_spectrum.py) | Finite integer-input rational tensor checks, bounded shared-label resource geometry, exact rank profiles and restricted search |
| QPhase (voc_qphase.py, dom_qphase.h, qphase_superopt.py) | Fixed three-qubit packed basis/phase search; X, CX, T, T-dagger; Z3 equivalence referee |
| QPhase-N (qphase_n.py, qphase_n_search.py, qphase_n_ensemble.py, qphase_n_resources.py) | Variable-width packed basis/phase semantics, bounded synthesis and resource-aware proposals, with independent Z3 adjudication |
| AXIOM-X² / RDTE / UMSD | Bounded executable arithmetic, representation and structure discovery |
| PCRG / computational DAG | Exact rational polynomial and arithmetic graph verification, not general complex amplitude semantics |

See [QPhase](qphase.md), [QPhase-N](qphase-n.md),
[QPhase-N search](qphase-n-search.md) and
[computational DAG](rme_i_computational_dag.md).
The current QPhase language has no H gate, arbitrary rotations,
measurement or universal Clifford+T support; packed phase equivalence
does not implement arbitrary superposition simulation. Existing global
phase convention must be preserved unless an explicit new equivalence
contract is adopted and checked. QPhase's current proofs are scoped to
its supported semantics. No MPS/TTN/MERA integration is asserted from
this inventory. Audit before reimplementing.

## Proposed integration

    Mathematical problem / circuit specification
      -> typed tensor/circuit intermediate representation
      -> exact geometry and rank obstructions
      -> symbolic candidate generation and contraction planning
      -> independently checked semantics, resource/cost comparison
      -> verified reusable operator library (gated)
      -> governed recurrent representation discovery (gated)

Reuse existing GICO-X and QPhase modules; extend stable interfaces rather
than create a disconnected competing engine. TGSC is a working research
label. Keep an unrestricted algebraic tensor mode distinct from a quantum
circuit mode. For the latter, specify coefficient field, global phase
equivalence, ancillas, wire ordering, channels/measurements and resource
semantics. Begin with exact bounded amplitudes for supported gate sets
(e.g. a suitable algebraic extension for H and T), not floating-point
equality masquerading as proof. General approximate simulation requires
explicit error bounds and a separate referee.

## Ordered TGSC tasks and acceptance gates

| ID | Task and dependency | Required evidence |
|---|---|---|
| TGSC-01 | Audit and interface design (ENG-01/02, TG-01) | Revision-pinned inventory of QPhase/GICO-X/PCRG semantics, types, capabilities and limitations; no duplicate implementation or changed production defaults |
| TGSC-02 | Unified typed tensor/circuit IR (TG-02/04) | Shape, axis, field, normalization, phase convention and transformation contracts; deterministic serialization/pins, reject malformed graphs; separate algebraic vs quantum semantics |
| TGSC-03 | Bounded exact quantum amplitude reference semantics (TGSC-02) | Exact algebraic complex arithmetic for a declared gate set; independent dense reference on small circuits; GHZ/Bell/product/interference/cancellation controls, inverse and global-phase checks; explicit unsupported/over-budget outcomes |
| TGSC-04 | Tensor-network lowering and contraction planning (TG-04, RME1-06) | Translate declared circuits, verify amplitudes or operations against independent reference; compare standard contraction orders and report arithmetic, intermediate sizes, peak memory, CPU/wall time and proof overhead |
| TGSC-05 | Structured state representations (TGSC-03/04) | Evaluate MPS and then TTN; investigate MERA only when justified. Bound bond dimensions and truncation errors; exact replay for bounded cases, independent reference and adversarial high-entanglement controls; no silent approximation |
| TGSC-06 | Geometry/obstruction-guided circuit synthesis (TG-05, RME1-07) | Equal-gate-set, information, topology and resource comparisons against cold search and established circuit optimizers; sound pruning, replayed constructive witnesses, separate mathematical vs physically realizable transformations |
| TGSC-07 | Test interference-inspired symbolic search (after TGSC-03) | Define actual non-neural proposal mechanism; compare against ordinary symbolic cancellation/constraint search under equal budgets, count all complex arithmetic and proof work; retain negative results, no assumption of quantum speedup |
| TGSC-08 | Verified operator reuse and recurrent discovery (TG-08; gated by RME II–V) | Typed reusable circuit/tensor operators with proof, dependency, revocation and rollback contracts; transfer on unseen families versus equivalent fixed libraries; development-only feedback |
| TGSC-09 | Independent comparison and resource evaluation (TG-09, CMP-02/04) | Preregister frozen tasks; compare established tensor-network/dense simulators, circuit synthesis and classical symbolic baselines under matched output accuracy and cost. Physical quantum advantage needs a separate hardware-aware protocol and is not inferred from simulator results |
| TGSC-10 | Research novel representations/invariants (gated by TG-10, RME VI–VIII) | Independently verified mathematical novelty or scoped net resource advantage; cumulative acquisition, verification and execution cost, reproducibility and negative controls; no automatic claim of general superiority or RSI |

The central hypothesis is that the engine may discover efficient circuits
and tensor representations guided by geometric obstructions rather than
merely simulate provided circuits. Automated synthesis, tensor networks,
contraction optimization and symbolic cancellation already exist. Novelty
would require a clearly differentiated algorithm and strong comparisons.

## Sequencing and scientific boundaries

Keep engineering characterization ENG-01/02 and current-head validation
first. Work on RME1-06, TG-01 and TGSC-01 as compatible bounded tasks.
Do not start a universal simulator or change the trusted proof kernel
before semantics and resource contracts are established. Begin with
small exact circuits and negative controls; proceed only on demonstrated
correctness and bounded resources. Keep formal verification, empirical
evidence and physical performance claims separate.

Relevant established background includes Markov and Shi's *Simulating
quantum computation by contracting tensor networks* (a graph-width
dependent simulation result), standard tensor-network state representations
and the tensor geometry manuscript already named in RDTE V. These are
research leads, not a fresh literature audit or a replication in this
increment.

All TGSC tasks remain open. No quantum-tensor implementation, new
simulation benchmark, measured advantage or novel mathematical result
was produced in this documentation increment. RDTE V.2, RME II–VIII,
Experiment 015B, stages 3–7 and SEMANTIA-X retain their existing gates.

### Related arithmetic tensor geometry research

See [ATG](arithmetic_tensor_geometry_roadmap.md) for the proposed field/valuation/height interfaces and [mathematical relationships](tensor_geometry_number_theory.md). Arithmetic comparisons and quantum realizability remain distinct; no physical quantum advantage follows from the reported external mathematical results.
