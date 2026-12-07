# QEC-X temporal subsystem circuit loop

This layer closes the first executable subsystem circuit experiment for CSS subsystem codes. It derives stabilizer-centre checks from the gauge group, compiles repeated extraction rounds, derives a fault-to-detector error model by deterministic single-fault injection, decodes time-resolved detector records, and scores the residual data Pauli modulo the gauge group.

## Circuit generation

`build_subsystem_extraction_circuit` currently supports X-only and Z-only centre generators. It allocates one ancilla per independent centre generator, prepares X-check ancillas in `|+`, Z-check ancillas in `|0>`, applies orientation-appropriate CNOTs, and measures in the matching basis. The CNOT schedule is greedily edge-coloured so no qubit participates in two CNOTs in one layer. It inserts explicit reset, measurement, and idle locations and builds temporal detectors from the first measurement and subsequent round-to-round measurement parities.

The initial data block is assumed to be in the +1 code space. The compiler does not yet prepare encoded states or model a complete initialization circuit. Mixed-Pauli (Y-containing) checks and general non-CSS gauge extraction are rejected rather than approximated.

## Circuit-derived detector error model

`build_temporal_detector_error_model` injects every permitted Pauli fault at the exact operation location in an otherwise noiseless circuit. It reruns the circuit and records each fault's space-time detector signature and final data Pauli frame. This creates a binary detector matrix with heterogeneous event priors corresponding to the declared one-qubit, two-qubit, idle, reset, measurement, and explicit correlated-Pauli channels. For BP+OSD, the mutually exclusive Pauli alternatives at one depolarizing location are currently represented as independent Bernoulli variables with their marginal probabilities. This is a rare-fault approximation, not the exact categorical likelihood for a depolarizing gate; event groups are retained in the ledger so a later grouped-factor decoder can replace it.

This method is transparent and testable, but it can be computationally expensive as circuit size and fault locations grow. A hard event cap returns `UNRESOLVED`. Explicit correlated Pauli operations are included as event variables. Leakage is not yet a detector-model variable.

## Decoder and logical-failure scoring

`decode_temporal_detector_bp_osd` runs sum-product belief propagation with heterogeneous fault priors and bounded reliability-ordered statistics post-processing on the circuit-derived detector matrix. The Monte Carlo runner can also request graphlike MWPM, but MWPM returns `UNRESOLVED` for hyperedge detector events or unsupported priors.

`run_subsystem_circuit_monte_carlo` performs repeated noisy rounds, decodes detector records, applies the decoded fault-frame contributions to the final data Pauli, and declares success only when the residual belongs to the full gauge group. The result includes shot count, logical failures, a Wilson 95% interval, seed, detector-model size, and limitations.

The leakage flag sampler remains available in the prior layer, but this temporal decoder refuses to score cases with nonzero leakage rate or leakage spread. Such cases return `UNRESOLVED`; they are not silently treated as correctable Pauli faults.

## Frozen matched-baseline gate

`run_frozen_subsystem_comparison` requires candidate and baseline subsystem codes with identical physical and logical qubit counts, a named baseline reference, a case ID, fixed circuit/noise/decoder settings, shots and seed, plus the SHA-256 digest from `subsystem_case_manifest_digest`. The comparison is marked `PASSED` only when the candidate's Wilson upper bound is strictly below the baseline's Wilson lower bound. It is `FAILED` for the reverse strict separation and otherwise `UNRESOLVED`.

The digest makes the tested configuration auditable; it is not itself an external immutable checkpoint. To call a case pre-registered, preserve the manifest and digest in an independently controlled immutable record before looking at outcomes. The comparison is finite-shot simulated evidence, not a threshold estimate or hardware result.

```python
from qec_x_advanced import bacon_shor_3x3, CircuitNoiseModel
from qec_x_temporal import (
    build_subsystem_extraction_circuit,
    run_subsystem_circuit_monte_carlo,
)

code = bacon_shor_3x3()
extraction = build_subsystem_extraction_circuit(
    code["gauge_generators"], n_data_qubits=9, rounds=3
)
result = run_subsystem_circuit_monte_carlo(
    code, rounds=3, shots=100,
    noise=CircuitNoiseModel(
        two_qubit_depolarizing=0.001,
        measurement_flip=0.001,
        reset_error=0.0005,
        idle_depolarizing=0.0002,
    ),
    seed=20261207,
    decoder="BP_OSD",
)
print(result["logical_failure_rate"], result["wilson_95_interval"])
```

## Current boundary

Implemented: centre-derived CSS stabilizer extraction for subsystem candidates; repeated rounds; explicit idle/reset/measurement/gate fault locations; circuit-derived temporal detector signatures; heterogeneous BP+OSD; graphlike-only MWPM dispatch; gauge-equivalence logical scoring; seeded finite-shot failure rates and Wilson intervals; frozen same-n,k reference comparison with configuration digest.

Still outstanding: encoded-state preparation and logical-initialization circuits; mixed-Pauli and general non-CSS subsystem extraction; hook-aware extraction schedule optimization and detector validation against an independent simulator; leakage-aware detector events and recovery; realistic crosstalk and correlated device noise; decoder tuning and benchmarking at larger distances; external immutable pre-registration; multiple statistically powered distance/noise sweeps; independent implementation/replication; novelty review; and quantum-hardware experiments. The current repeated-round Bacon–Shor simulation is a software research primitive, not evidence that a new QEC code has been discovered or that any physical threshold has been reached.
