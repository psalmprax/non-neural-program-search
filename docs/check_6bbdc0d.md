# Check of the 169 commits up to 6bbdc0d (6 and 7 December 2026)

Between 6 December 02:04 and 7 December 01:26 (Berlin time), 169 commits went to `stage`: 65 new files and
15,571 added lines. They add three new areas next to the program-search engines: a quantum-circuit search
(QPhase), a shared "scientific search" runner with nine adapters and chemistry/materials helpers, and a
quantum error-correction module (QEC-X) in three layers. None of it is a registered study. This page is the
check of that work **as it was found** at commit `6bbdc0d`.

Everything here is exploratory. No number below is a registered result.

- Scripts: `scripts/check_6bbdc0d/`. Outputs: `results/check_6bbdc0d/`. The scripts ran against `6bbdc0d`;
  later commits change some of the interfaces they call.
- Machine: 2 cores, x86, Python 3.13.18, Z3 5.4.1, RDKit 2026.9.3, ASE 3.30.0, networkx 3.7.

## Summary

| part | what the commits show | what the check found |
|---|---|---|
| existing engines and tests | untouched | true: four existing files edited, no engine file; 108 older tests pass |
| CI | green | green on `6bbdc0d`; it runs only the new tests |
| QEC-X, code parameters | Steane, five-qubit, toric and Bacon-Shor codes verified | all 14 proposed codes and four Bacon-Shor sizes match a brute-force count |
| QEC-X, exact decoders | exact maximum-likelihood failure rates | equal to an independent computation to 14 digits |
| QEC-X, BP+OSD decoder | "decoder baseline" | turns 1 of the 7 single-qubit errors on the Steane code into a logical error |
| QEC-X, repeated-round loop | "first executable subsystem circuit experiment" | for the 3x3 code the circuit does not measure the checks at all: every noiseless outcome is a coin flip |
| the loop's failure rate | "logical failure rate" with Wilson interval | 11.7% at a 0.1% fault rate, against 2.0% for a bare qubit; three separate causes |
| QPhase, proofs | Z3 proof for every result called proved | agrees with direct matrix multiplication on 600 of 600 circuit pairs |
| QPhase, search | bounded search, "no superiority claimed" | finds the minimum up to about 7 gates; at 40 gates it only tidies the input |
| equation adapter | passes exact planted laws | validates all 16 candidates on pure noise around 100; passes wrong forms when no split extrapolates |
| adapter tests | 96 tests | every one uses exact planted answers; none adds noise or reads real data |
| chemistry and materials helpers | file readers, masses, descriptors, RRKM | textbook values reproduced |

## 1. Nothing that existed was changed

- Files edited: `README.md`, `pyproject.toml`, `src/nnps/__init__.py`, `src/nnps/system.py`. No engine file
  (`xe.c`, `sx.c`, `cmx.c`) and no study script was touched.
- Tests: the 78 tests of `test_strings`, `test_cmx`, `test_superopt`, `test_sx`, `test_hybrid_all`, `test_nnps`
  and `test_xe` pass, and so do the 30 of `test_distsearch`, `test_engine3`, `test_oe`, `test_oeg`, `test_run24`,
  `test_side` and `test_study23` (`tests.txt`).
- `import nnps` still works without RDKit, ASE, Z3 or networkx: the new modules import them on use.
- The write-up claims that `psalmprax/science` holds `apedp_dyn/vqc/nnps_proposer.py` and its test on `stage`.
  Both files are there.

## 2. CI

One workflow ("Scientific search and QPhase validation"), one job. On `6bbdc0d` it passed in 52 seconds; the
same 26 test files pass here (244 tests, 15.5 s).

- 133 runs between 6 December 01:06 and 7 December 00:26 UTC: 44 passed (36 pushes, 4 pull requests, 4 review
  runs), 12 failed (one of them at start-up), 77 were cancelled because the next push replaced them. No failure
  after 6 December 22:39 UTC (`ci_runs.json`).
- **Coverage.** The workflow starts only when one of the listed new files changes, and runs only the new tests.
  None of the 108 older tests is in CI.
- **Its benchmarks.** The "exact-depth search-quality benchmark" has three cases of at most two gates. The
  "scaling probe" synthesizes one two-gate circuit at widths 8 to 128.

## 3. QEC-X: what holds

- **Code parameters** (`qec_core.py`). For each of the eight CSS and six stabilizer candidates the proposer
  emits, n, k and d were recomputed by brute force over all vectors or all Paulis. All agree: Steane [[7,1,3]],
  the five-qubit code [[5,1,3]], the hypergraph products [[5,1,2]], [[7,2,2]] (twice), [[10,4,2]], [[18,2,3]]
  and [[24,2,3]] (twice).
- **Exact decoders.** Steane code, independent X and Z errors at 1%: 0.004004133618564554 from the module and
  from an independent enumeration. Five-qubit code, depolarizing 1%: 0.00097795508148 from both.
- **Subsystem codes** (`qec_subsystem_and_decoder.py`). Bacon-Shor 2x2, 2x3, 3x2 and 3x3: logical qubits, gauge
  qubits, stabilizer rank, dressed and bare distance all match a brute-force count; 3x3 is [[9,1,4,3]].
- **Promotion.** `run_qec_discovery` returns `INSUFFICIENT_EVIDENCE` and promotes nothing, as its page says.

## 4. QEC-X: the BP+OSD decoder for CSS codes

`decode_css_bp_osd`, every error of weight 1 and 2, 1% prior (`qec_subsystem_and_decoder.json`):

| code | weight 1: corrected / logical error | weight 2: corrected / logical error |
|---|---|---|
| Steane [[7,1,3]] | 6 / **1** | 3 / 18 |
| toric [[18,2,3]] | 18 / 0 | 135 / 18 |

- A distance-3 code corrects every single error. For an X error on qubit 6 of the Steane code the decoder
  returns the weight-4 pattern {2, 4, 5, 6}; the product is a logical operator.
- **Cause** (`css_decoder_cause.py`). Belief propagation stops after one iteration with that pattern, because
  it happens to reproduce the syndrome. The ordered-statistics step then ranks every candidate by the same
  beliefs, so the belief-propagation answer can never lose. With candidates ranked by the noise model (fewest
  flips) in a scratch copy, all 7 single errors are corrected and nothing else in the table changes except
  that the three "corrected" weight-2 errors, which were side effects of the wrong answer, are gone.
- The step also builds its solving set from the bits it is most sure about, of either sign. Ordered statistics
  decoding takes the bits most likely to be flipped.

## 5. QEC-X: the repeated-round loop

`qec_x_temporal.py` builds repeated rounds of stabilizer measurement for a subsystem code, derives a detector
model by injecting every fault, decodes, and reports a "logical failure rate". For the 3x3 Bacon-Shor code it
has four separate problems.

### 5.1 The circuit does not measure the checks

The builder gives each six-qubit check one helper qubit and schedules all CNOT gates greedily, mixing X-type
and Z-type checks in the same layers.

- **Operator check** (`extraction_validity.py`). Each measured operator was pulled back through the circuit.
  A valid circuit gives the check on the data and nothing else. For 2x2 all measurements are valid. For 2x3,
  3x3, 3x4 and 4x4 the pulled-back operator reaches another helper qubit's reset with the wrong Pauli:
  6 of 6, 8 of 8, 10 of 10 and 10 of 12 measurements.
- **State-vector check** (`extraction_statevector.py`). One noiseless round on a random state inside the code
  space, 13 qubits simulated exactly. Probability that a check reads +1: 1.0 for both checks of 2x2;
  **0.5 for all four checks of 3x3** and all three of 2x3; 0.5, 0.5 and 1.0 for 3x2.
- The module's simulator follows only error frames and assumes noiseless outcomes are fixed, so it cannot see
  this. Every number it reports for these circuits describes a circuit that would return random checks.

The remaining three points take the simulator's picture as given.

### 5.2 The score counts errors a next round would fix

There is no final clean round. A shot counts as a logical failure whenever the data error left after decoding
is not exactly a gauge operator, including single-qubit errors from the last round that no check has seen yet.

### 5.3 The decoder

`decode_temporal_detector_bp_osd` takes about 2.7 s (two rounds) to 5 s (three rounds) for one new syndrome.
Belief propagation did not converge on any of the ten single-fault syndromes that were timed (all 40 iterations
used each time). The fallback searches 211 patterns among 1,196 fault variables, built from the variables it is
most sure about.

### 5.4 One helper-qubit fault reaches two or three data qubits

A Z fault on the helper of a Z-type check spreads to the data qubits that are still to come. With the committed
order these can be two or three qubits of one row, which is a logical operator or one qubit away from it.

### Numbers

Fault rate 0.1% for two-qubit gates, measurement, reset and idling; two rounds; 1,196 possible single faults.

- **Monte Carlo, the module's own estimate** (`temporal_monte_carlo.json`): 70 failures in 600 shots, 11.7%
  (95% interval 9.3% to 14.5%). At half the fault rate: 33 in 600, 5.5%. Halving the noise halves the failures;
  a working distance-3 scheme would quarter them. A bare qubit idling for the same 20 steps fails 2.0%.
- **Every single fault traced** (`temporal_single_faults_r2.json`, `temporal_floor.json`). "Best possible
  decoder": a lookup table that knows every single fault.

| single faults that end in failure, of 1,196 | the module's decoder | best possible decoder |
|---|---|---|
| the module's score | 658 | 513 |
| with an ideal final round | 180 | 78 |

  First-order failure probabilities at 0.1%: 11.3%, 8.2%, 1.9% and 0.57%. The first matches the Monte Carlo.
- Six single faults give a logical error with no detector firing: Z faults on a Z-check helper in the last round
  that leave Z on two qubits of one row.
- Three rounds (1,794 single faults): 728, 540, 244 and 105.

## 6. QPhase

- **Referee** (`qphase_referee.py`). Two circuits over X, CNOT, T and T-dagger are called equal when a Z3
  miter over the packed basis-and-phase word is unsatisfiable. On 600 random pairs (2 to 6 qubits, up to 24
  gates plus rewrites; 222 equal pairs) the verdict equals exact matrix multiplication every time. Four known
  identities are judged correctly, among them a 49-gate circuit that equals the identity.
- **Global phase counts.** X T X and T-dagger differ by a phase factor and are called different. That is safe
  and stricter than physics requires.
- **Search** (`qphase_capability.py`). Random three-qubit targets, six per length, 5 s each. All 98 circuits
  returned as proved equal their target as matrices. On the 20 targets whose minimum is at most 5 gates
  (exhaustive search over 42,048 distinct unitaries) all three engines return the minimum.

| target length | 2 | 4 | 6 | 8 | 12 | 20 | 40 |
|---|---|---|---|---|---|---|---|
| fixed-width engine, solved | 6/6 | 6/6 | 6/6 | 5/6 | 4/6 | 1/6 | 0/6 |
| breadth-first search, solved | 6/6 | 6/6 | 6/6 | 5/6 | 4/6 | 1/6 | 0/6 |
| ensemble, mean gates out | 1.7 | 3.2 | 3.7 | 6.0 | 7.7 | 13.5 | 31.3 |
| a 20-line canceller written for the check | 1.7 | 3.3 | 4.0 | 6.0 | 8.0 | 16.0 | 32.0 |

  Beyond about 7 gates the two search engines stop, and the ensemble returns a locally rewritten copy of its
  input.
- **61 qubits.** An 8-gate circuit on 61 qubits is reduced to 4 gates and proved in 6.4 s; 62 qubits are
  refused, as documented.

## 7. Scientific search

- **Runner.** `run_scientific_search` gates as described. Two fail-open cases: a time limit of NaN is accepted
  and never expires, and a resource usage of NaN passes every limit.
- **Equation adapter** (`equation_laws.py`). Twelve textbook relations, 1% noise, five seeds, degree up to 3,
  default thresholds.

| | six laws inside the polynomial family | six outside it |
|---|---|---|
| all splits from the training range | true form validated in 30 of 30 runs, with 13 to 172 validated candidates per run | some polynomial validated in 19 of 30 runs (pendulum, sine, V/R, relativistic energy) |
| forward and replication from a 50% wider range | 30 of 30, with 8 to 172 candidates | 0 of 30 |

- **Null data.** y independent of x. Zero-mean noise: nothing validated. Noise around 100: all 16 candidates
  validated in five of five runs, for example `y = 100.05 + 0.037*x0*x1 - 0.038*x1^2`. The error is divided by
  `max(std(y), mean(|y|))`, so any model looks exact when y sits far from zero. The same function is copied
  into the dynamics, reaction-network, population and materials adapters.
- **Tests.** The 96 tests of the adapters and helpers use exact planted answers: random numbers are drawn for
  inputs only, never added to a target, and no test reads a data file. The reactant-only chemistry test is a
  four-atom toy whose spectrum is built from the expected product.
- **"Independent referee".** In several adapters the referee is a second loop in the same file over the same
  table (for example `_independent_formula_mass` and `_formula_mass`). An error in the table is shared.

## 8. Chemistry and materials helpers

Spot checks against textbook values (`chem_materials_spot.json`): the 29 monoisotopic masses are within
0.0000054 Da of RDKit's; glucose [M+H]+ M+1/M ratio 0.06856 from the module and from the abundances; silicon
density 2.3290 g/cm3 (2.329), nearest neighbour 2.3517 A, coordination 4; rock salt 2.1636 g/cm3 (2.165),
2.82 A, 6; the RRKM rate for a six-mode test set is within 12% of a direct state count.

## 9. Not checked

The reaction-pathway search, the CID calibration and the ASE transition-state workflow beyond their own tests;
the dynamics, kinetics, population and materials adapters with noisy data; the matching decoder, the finite-size
utilities and the hardware estimates of the advanced QEC layer.
