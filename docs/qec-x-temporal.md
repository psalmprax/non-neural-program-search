# QEC-X temporal subsystem circuit loop

This layer runs a repeated-round stabilizer-measurement experiment for CSS subsystem codes: it derives the
stabilizer checks from the gauge group, compiles extraction rounds, derives a fault-to-detector model by
injecting every fault, decodes, and scores logical failures.

**Version 0.3.0 (8 December 2026) extends 0.2.0 with an opt-in noisy terminal
stabilizer-extraction round and a versioned frozen-manifest contract.** Version
0.2.0 replaced 0.1.0, which did not work. The check in
[check_6bbdc0d.md](check_6bbdc0d.md) found four faults in 0.1.0:

1. For every bounded Bacon-Shor size except 2x2 the circuit did not measure its checks. X-type and Z-type checks
   shared layers, and a noiseless round on a code state returned +1 with probability 0.5 for each check of the
   3x3 code. The Pauli-frame simulator cannot see this.
2. The score had no final round and counted every leftover error as a logical failure.
3. The decoder lost single faults that a lookup table decodes correctly.
4. One helper-qubit fault could put a logical operator on the data.

Numbers produced with 0.1.0 describe none of the codes it was run on. Manifest digests include the validator
version, so digests frozen under 0.1.0 no longer match.

## Circuit generation

`build_subsystem_extraction_circuit` supports X-only and Z-only centre generators and gives each one helper
qubit. One round is:

1. reset the X-check helpers in `|+>`;
2. all CNOT gates of the X-type checks (helper is the control);
3. measure those helpers in X and reset the Z-check helpers in `|0>`;
4. all CNOT gates of the Z-type checks (data qubit is the control);
5. measure those helpers in Z.

- **Blocks.** X-type and Z-type checks are never mixed inside a block. Commuting checks of one type can share
  layers freely; mixing the two types is what broke 0.1.0.
- **Validity check.** `verify_extraction_circuit` pulls every measured operator back through the circuit. A valid
  circuit leaves exactly the declared check on the data, and what remains on a helper is absorbed by its reset.
  The builder runs this check and raises if it fails. The test suite also confirms it with an exact state-vector
  run of one noiseless round.
- **Qubit order inside a check.** A fault on a helper after k of its gates leaves the check's Pauli on the
  qubits still to come. For bounded check/group state spaces, the builder uses an exact subset dynamic program
  to minimize the maximum reduced weight of every proper check prefix modulo the same-axis gauge group; it
  minimizes total reduced prefix weight next and uses lexicographic order for deterministic ties. Larger cases
  use a deterministic greedy fallback. The worst reduced prefix weight is reported as
  \`hook_weight_modulo_gauge\`. For Bacon-Shor it is 1 for every check: a Z-type check on two rows visits its
  qubits column by column, so the qubits still to come pair up into gauge operators. A check keeps its order;
  when its next data qubit is busy it waits.
- Idle locations are explicit for data qubits and for helpers between their reset and their measurement.

The initial data block is assumed to be in the +1 code space. Mixed-Pauli checks and general non-CSS gauge
extraction are rejected.

## Detectors, final readout and logical observables

- Each check has one detector per round (its first measurement, then round-to-round parities) and one **final
  detector**: its last measurement compared with an ideal readout of the check on the final data error. This
  stands for a noiseless last round. It is an idealisation, and it is stated in every result.
- `subsystem_bare_logical_operators` returns representatives of the bare logical operators (the Paulis that
  commute with the whole gauge group, modulo the centre). Whether a data error anticommutes with each of them is
  a **logical observable**. An error that commutes with every stabilizer is a gauge operator exactly when all
  observables are zero.

## Detector error model

`build_temporal_detector_error_model` injects every permitted Pauli fault at its circuit location and records
its detector signature, the data error it leaves and the observables it flips.

- Faults with the same signature and the same observables are indistinguishable to any decoder. They are merged
  into one variable (`merged_faults`); faults with no signature and no observable are dropped from the merged
  model. The unmerged ledger stays in `fault_events`.
- `single_fault_audit` counts the single faults no decoder can get right: faults that flip an observable while
  firing no detector, and faults that share a signature with a likelier fault of different logical effect. Their
  total probability is the first-order failure floor. Zero means the circuit tolerates any one fault of the
  noise model.
- Mutually exclusive Pauli alternatives at one location are independent variables in the model. That is a
  second-order approximation of the sampler.
- A hard event cap returns `UNRESOLVED`. Leakage is not a model variable.

## Decoders and scoring

`run_subsystem_circuit_monte_carlo` samples noisy rounds, reads the final detectors, asks the decoder which
observables were flipped and counts a failure when the answer is wrong. Decoders:

- `"BP_OSD"`: `decode_temporal_detector_bp_osd` on the merged model. It compares the belief-propagation answer,
  every explanation by at most two variables (exact search) and ordered-statistics solutions built from the
  variables most likely to have fired. The explanation with the largest prior probability wins.
- `"ML"`: `exact_ml_decoder_table`. The joint distribution of detector record and observables is built exactly
  by one XOR-convolution per variable, and each record is decoded to its likeliest observable value. The table
  also gives the exact failure probability of that decoder under the model, with no sampling. The state count
  is capped (4,194,304 by default); larger models return `UNRESOLVED`.
- `"ML_CATEGORICAL"`: `exact_categorical_ml_decoder_table` groups the unmerged fault events by physical
  circuit location. Exactly one alternative or no fault can occur at each location; independent locations are
  XOR-convolved. This avoids the legacy model's independent-marginal approximation for mutually exclusive
  depolarizing alternatives. It is exact for the finite per-location model supplied by the DEM, not for unmodelled
  leakage, coherent errors or cross-location correlations. The same explicit state cap applies.
- `"MWPM"`: graphlike models only; hyperedges return `UNRESOLVED`.

The optional `flag_mode="staggered"` path is supported end-to-end by
`run_subsystem_circuit_monte_carlo`, the shared CSS candidate evaluator, and
frozen-comparison manifests. The flag mode is hashed into schema-version-2
manifest digests so an unflagged and flagged circuit cannot share a frozen
configuration identity. This remains an experimental flag gadget, not a
general (t)-fault-tolerance proof.

- `exact_categorical_ml_decoder_table` (module `qec_x_categorical`) consumes the
  unmerged `fault_events` ledger and groups alternatives by their physical
  `event_group`. It models one mutually exclusive fault alternative or no fault
  at each location, then combines independent locations. This is the exact
  finite-state decoder table for the supplied per-location categorical model.
  The legacy `exact_ml_decoder_table` above is retained for reproducibility and
  still treats the merged alternatives as independent Bernoulli variables.
  Compare the two explicitly; do not describe the legacy result as categorical-exact.

Every result carries `unencoded_idle_reference`: the failure probability of one bare qubit idling for the same
number of layers at the same idle fault rate. A logical failure rate above it means the code is not helping.

Cases with nonzero leakage rate return `UNRESOLVED`.

## Measured on the 3x3 Bacon-Shor code

Fault rate p for two-qubit gates, measurement, reset and idling. Exact table decoder; `results/check_6bbdc0d/after/temporal.json`.

| p | two rounds: encoded | bare qubit, 34 layers | three rounds: encoded | bare qubit, 51 layers |
|---|---|---|---|---|
| 0.2% | 4.42% | 6.58% | 7.06% | 9.71% |
| 0.1% | 1.25% | 3.34% | 2.05% | 4.97% |
| 0.05% | 0.333% | 1.69% | 0.550% | 2.52% |
| 0.025% | 0.0858% | 0.847% | 0.143% | 1.27% |
| 0.0125% | 0.0218% | 0.424% | 0.0363% | 0.636% |

- Halving the fault rate divides the failure probability by 3.4 to 3.9, approaching the factor 4 of a
  distance-3 scheme.
- No single fault is undetected or ambiguous: 0 of 1,550 (two rounds) and 0 of 2,325 (three rounds).
- Other measured values (break-even fault rate, Monte Carlo against the exact table, BP+OSD against the exact
  table) are in [check_6bbdc0d.md](check_6bbdc0d.md), section "After the check".

These are simulated numbers for one small code under an independent Pauli fault model with an ideal final
readout. They are not a threshold and not a hardware result.

## Frozen matched-baseline gate

`run_frozen_subsystem_comparison` requires candidate and baseline subsystem codes with identical physical and
logical qubit counts, a named baseline reference, a case ID, fixed circuit/noise/decoder settings, shots and
seed, plus the SHA-256 digest from `subsystem_case_manifest_digest`. The comparison is `PASSED` only when the
candidate's Wilson upper bound is strictly below the baseline's Wilson lower bound, `FAILED` for the reverse
strict separation and otherwise `UNRESOLVED`.

The digest makes the tested configuration auditable; it is not itself an external immutable checkpoint. To call
a case pre-registered, preserve the manifest and digest in an independently controlled immutable record before
looking at outcomes.

```python
from qec_x_advanced import bacon_shor_3x3, CircuitNoiseModel
from qec_x_temporal import run_subsystem_circuit_monte_carlo

result = run_subsystem_circuit_monte_carlo(
    bacon_shor_3x3(), rounds=2, shots=20000,
    noise=CircuitNoiseModel(
        two_qubit_depolarizing=0.001, measurement_flip=0.001,
        reset_error=0.001, idle_depolarizing=0.001,
    ),
    seed=20261207, decoder="ML",
)
print(result["logical_failure_rate"], result["wilson_95_interval"])
print(result["exact_table"]["logical_failure_probability"])
print(result["unencoded_idle_reference"]["failure_probability"])
print(result["detector_error_model"]["single_fault_audit"])
```

## Current boundary

Implemented: centre-derived CSS stabilizer extraction in verified X and Z blocks; hook-aware qubit order;
repeated rounds; explicit idle/reset/measurement/gate fault locations; circuit-derived detector signatures and
logical observables; a merged detector model with a single-fault audit; BP+OSD with exact two-fault search; an
exact table decoder for small models; graphlike-only MWPM dispatch; ideal final readout; seeded finite-shot
failure rates with Wilson intervals and a bare-qubit reference; frozen same-n,k comparison with configuration
digest.

Still outstanding: encoded-state preparation and logical-initialization circuits; direct noisy
data-qubit logical-basis readout; mixed-Pauli and general non-CSS subsystem extraction; measuring the two-qubit
gauge operators instead of the stabilizers; validation against an independent circuit simulator; leakage-aware
detector events and recovery; realistic crosstalk and correlated device noise; decoder benchmarking at larger
distances, where the exact table is out of reach; external immutable pre-registration; statistically powered
distance and noise sweeps; independent implementation and replication; novelty review; and quantum-hardware
experiments. The repeated-round Bacon-Shor simulation is a software research primitive, not evidence that a new
code has been discovered or that any physical threshold has been reached.


## Auditable single-fault ambiguity provenance

The temporal detector model now includes bounded ambiguous_examples and
undetected_examples inside single_fault_audit. Each example links competing
logical explanations to detector IDs and original physical fault records:
circuit location, event group, fault type, qubits, Pauli, placement and
single-fault probability. The full unmerged fault ledger remains available
in the detector model; compact examples are capped and carry explicit
truncation flags.

The merged probability shown for a logical explanation is the effective
independent-marginal probability used by the legacy merged DEM, not a
per-location categorical probability. Do not interpret it as exact for
mutually exclusive alternatives from one depolarizing location. The original
fault-event probabilities are reported separately for provenance.


## Experimental staggered per-CNOT flag extraction

The extraction builder accepts flag_mode="staggered" for an experimental CSS
stabilizer-extraction circuit with overlapping flag intervals. For data CNOT
j, the next flag is coupled to the syndrome ancilla just before the data CNOT;
the preceding flag is uncoupled and measured just after it. A reusable bank
contains one more flag ancilla than the maximum check weight, in addition to
the syndrome ancillas.

The no-fault circuit is checked by the existing Heisenberg operator-pullback
validator, including every flag measurement. The test suite also runs the
circuit at zero physical noise and requires every flag result to be trivial.
The detector model then injects faults at every flag CNOT, data CNOT, reset,
measurement and idle location, and the same single-fault audit reports
undetected or ambiguous alternatives.

This variant is **not** claimed to implement the full Chao-Reichardt
t-fault-tolerant protocol. Their general construction includes initial flag
rounds and a specific correction algorithm; those requirements are not
implemented here. This variant is an independently auditable candidate
gadget, and it earns the status
SINGLE_FAULT_TOLERANT_UNDER_TESTED_MODEL only when the finite injected
single-fault audit finds no undetected or ambiguous logical faults. That
status is not a general distance-t proof, threshold or hardware guarantee.

Design reference: Chao and Reichardt, Flag Fault-Tolerant Error Correction
for any Stabilizer Code, PRX Quantum 1, 010302 (2020),
https://doi.org/10.1103/PRXQuantum.1.010302.


## Terminal-readout modes

The default `final_readout_mode="ideal_stabilizer"` preserves the earlier
experiment contract: after the requested noisy extraction rounds, each final
check is closed by an ideal readout of that check on the terminal data error.

The opt-in `final_readout_mode="noisy_stabilizer_round"` appends one additional
complete syndrome-extraction round, including noisy gates, resets, idles and
check measurements, and removes the ideal final-check detectors. The requested
round count and actual syndrome-round count are reported separately. This is
an extra noisy stabilizer round, **not direct measurement of every data qubit
in a logical basis**. Faults that occur after some checks have been read in
the final round can still be undetected; the single-fault audit reports those
rather than masking them with a perfect final readout.

Both terminal-readout mode and flag mode are included in schema-version-3
frozen comparison digests. Existing ideal-readout results remain reproducible
under the default mode.

