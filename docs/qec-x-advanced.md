# QEC-X advanced research primitives

This extension adds subsystem-code algebra, a sampled Clifford Pauli-frame noise model, two decoder baselines, finite-size statistical utilities, and a first-pass hardware resource estimator. It does **not** make QEC-X a complete fault-tolerant quantum-computing stack. The original `qec_x` implementation remains available and unchanged; the extension is exposed as `qec_x_advanced` and through `nnps`.

## 1. Subsystem / gauge-code support

`make_subsystem_candidate` accepts a set of +1 Pauli gauge generators. `verify_subsystem_code` constructs the centre of the gauge group using the GF(2) commutation nullspace, tracks phases when multiplying Pauli generators, and independently recomputes:

- gauge rank and centre/stabilizer rank;
- gauge-qubit count (r=(mathrm{rank}(G)-mathrm{rank}(S))/2);
- logical-qubit count (k=n-mathrm{rank}(S)-r);
- exact dressed distance (centralizer of the centre modulo the gauge group);
- exact bare distance (centralizer of the gauge group modulo the centre).

Exact distances are found by increasing-weight Pauli enumeration. State/time exhaustion returns `UNRESOLVED`, never an assumed distance. Supplied gauge generators are assumed to have +1 sign; derived centre signs are tracked. The bounded proposer currently enumerates rectangular Bacon–Shor constructions, not arbitrary subsystem stabilizer or subsystem qLDPC codes.

The reference constructor `bacon_shor_3x3()` is expected to verify as `[[9,1,4,3]]`: nine data qubits, one logical qubit, four gauge qubits and dressed/bare distance three.

```python
from qec_x_advanced import bacon_shor_3x3, verify_subsystem_code

candidate = bacon_shor_3x3()
proof = verify_subsystem_code(
    candidate["gauge_generators"], n_qubits=9,
    max_states=100_000, time_limit_seconds=10,
)
print(proof["code"])
```

## 2. Circuit-level sampled Pauli-frame noise

`CircuitNoiseModel` provides independent per-location probabilities for one-qubit gates, two-qubit gates, idle locations, measurement flips, reset faults, leakage flags and leakage spreading. `simulate_circuit_level_noise` applies sampled faults to a user-provided Clifford circuit with `H`, `S`, `CX`, `IDLE`, `R0`, `R+`, `MZ`, `MX` and explicit `CORRELATED_PAULI` locations. It returns the sampled measurement record, detector parities, final Pauli frame, erasure flags, and a fault-location ledger. Use an explicit seed for reproducibility.

The circuit must include the syndrome-extraction operations and measurement IDs that correspond to the detector definitions supplied by the caller. The simulator is a Pauli-frame sampler, not a full state-vector or stabilizer-tableau simulator. In particular, leakage is an erasure-flag approximation with configurable spread and reset clearing, not qutrit dynamics or leakage-induced coherent/non-Pauli evolution. Correlated faults are currently explicit user-specified Pauli events rather than a calibrated crosstalk model. The simulator does not infer a logical failure probability by itself.

## 3. Decoder baselines

- `decode_css_bp_osd` decodes **one binary CSS component** on an iid binary symmetric channel. It compares three sources of candidates: the belief-propagation hard decision when it reproduces the syndrome, every correction of at most two flips (exact search), and ordered-statistics solutions built from the bits belief propagation rates most likely flipped. The candidate with the fewest flips wins, which is the likeliest error under the stated channel; beliefs only break ties. The result is a minimum-weight correction whenever one of weight two or less exists. Above that it is a heuristic, and it does not account for degeneracy. Invoke it separately for the X- and Z-error components. Its OSD window/order and iteration budget are explicit and returned in the result. It is not a general Pauli decoder for arbitrary non-CSS or subsystem codes. Until 7 December 2026 candidates were ranked by the beliefs themselves, and one of the seven single-qubit errors on the Steane code was decoded into a logical error ([check_6bbdc0d.md](check_6bbdc0d.md), section 4); the test suite now decodes every single-qubit error on the Steane and [[18,2,3]] codes.
- `decode_graphlike_mwpm` performs minimum-weight perfect matching on a supplied graphlike detector model, using `networkx`. A `None` endpoint denotes a boundary. Parallel detector edges are preserved for pathfinding. The model must be graphlike and edge weights must be meaningful for the caller's independent-edge fault model. Install the optional extra with `pip install -e ".[qec]"`.

Neither decoder is claimed to be competitive on all qLDPC families or fully integrated with the subsystem circuit sampler. Decoder choice must match the detector model and physical noise assumptions.

## 4. Finite-size Monte Carlo and uncertainty

`run_finite_size_sweep` runs a caller-supplied seeded trial callback for each code distance and physical error rate, recording failures, shots, logical failure rates and 95% Wilson score intervals. The callback binds the actual circuit, noise model and decoder. `analyze_finite_size_crossings` interpolates adjacent-distance crossings and samples Jeffreys Beta posteriors to report finite-size crossing uncertainty.

These are reusable statistical utilities, not a threshold result. A credible threshold study still needs several well-separated code distances, sufficiently dense noise sweeps, adequate shots, fixed decoder and circuit definitions, uncertainty/sensitivity analysis, pre-registered exclusions, and a frozen independent forward set. The returned crossing interval is not a thermodynamic-limit confidence interval.

## 5. Hardware cost and connectivity estimates

`estimate_hardware_resources` counts data qubits, measurement ancillas, checks, check weights, interactions, an elementary parallel-depth lower bound and syndrome-round lower bound. With explicit hardware connectivity edges and physical placements, it checks reachability and returns shortest-path summaries and a conservative per-interaction SWAP estimate.

This is a screening estimator, not a joint placement/routing/scheduling optimizer. It does not model crosstalk, calibrated gate times, native-gate synthesis, pulse constraints, measurement latency, ancilla reuse scheduling, thermal constraints, or hardware-specific error correlations. Hardware conclusions require a declared target device and validated device data.

## 6. Shared NNPS scientific-search lifecycle

`QECXAdvancedScientificAdapter` extends the existing QEC-X adapter with bounded rectangular Bacon–Shor subsystem proposals, subsystem adjudication, and invariance checks under gauge-generator permutation and redundant-row insertion. CSS and ordinary stabilizer proposals continue through the existing adapter.

Subsystem circuit-level forward validation intentionally returns `UNRESOLVED` because the subsystem-specific extraction circuit, decoder, calibrated noise case and matched frozen baseline are not yet integrated. Independent replication also remains unresolved in the base adapter. No uniqueness or novelty verdict is enabled.

## Evidence boundary and remaining work

Implemented in this milestone: exact small-instance subsystem algebra and distances; sampled Clifford Pauli-frame gate/measurement/reset/idle/correlated Pauli faults; a clearly labelled leakage-erasure approximation; small-instance CSS BP+OSD and graphlike MWPM baselines; finite-size Monte Carlo confidence intervals and crossing posteriors; abstract check/ancilla/connectivity resource estimates; regression tests and CI integration.

Still outstanding: broad non-CSS/qLDPC/subsystem synthesis; realistic repeated-round detector extraction and code-aware logical-failure scoring; dedicated subsystem decoders; calibrated, device-derived correlated and leakage dynamics; large-scale decoder benchmarks; threshold studies across substantial distance/noise grids; target-device-specific placement, scheduling and native-gate costs; independent implementation/replication; literature novelty and equivalence review; and physical-device experiments. Passing unit tests validates software behavior only. It does not prove a new code, a fault-tolerance threshold, hardware advantage or real-device performance.


## Temporal repeated-round circuit loop

The [QEC-X temporal subsystem circuit loop](qec-x-temporal.md) compiles repeated CSS centre checks in separate X and Z blocks, verifies that the circuit measures those checks, constructs a fault-injected detector error model with logical observables, decodes with BP+OSD or an exact table, and scores failures after an ideal final readout. Its first version (0.1.0) did not measure its checks and was replaced on 7 December 2026 ([check_6bbdc0d.md](check_6bbdc0d.md), section 5). Its limitations include an ideal final readout, no mixed-Pauli subsystem extraction, no leakage decoding, no cross-check against an independent circuit simulator, and an independent-marginal approximation for mutually-exclusive depolarizing alternatives.
