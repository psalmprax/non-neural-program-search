# Check of the 169 commits up to 6bbdc0d (6 and 7 December 2026)

Between 6 December 02:04 and 7 December 01:26 (Berlin time), 169 commits went to `stage`: 65 new files and
15,571 added lines. They add three new areas next to the program-search engines: a quantum-circuit search
(QPhase), a shared "scientific search" runner with nine adapters and chemistry/materials helpers, and a
quantum error-correction module (QEC-X) in three layers. None of it is a registered study. This page is the
check of that work **as it was found** at commit `6bbdc0d`; what was changed afterwards is in the last part,
"After the check".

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

# After the check (7 December 2026)

The owner asked for sections 4, 5 and the equation adapter of section 7 to be repaired and for the older tests
to run in CI. Commits `5abdc4f` (repairs), `f44c290` (CI) and `ddbc08e` (what the first CI run found). The
scripts were run again on the repaired code; outputs are in `results/check_6bbdc0d/after/`. Everything here
is still exploratory.

## The repeated-round loop (`qec_x_temporal.py`, version 0.2.0)

Changed:

- **Blocks.** A round extracts all X-type checks, then all Z-type checks. `verify_extraction_circuit` pulls
  every measured operator back through the circuit, and the builder raises when a measurement is not its
  declared check.
- **Qubit order.** Each check visits its qubits so that the error left by one helper-qubit fault is as light as
  possible modulo the gauge group. For Bacon-Shor that weight is 1 for every check.
- **Scoring.** After the last noisy round the stabilizers are read out ideally (one final detector per check).
  A shot fails when the decoder mispredicts whether the faults flipped a bare logical operator.
- **Detector model.** Faults with the same detectors and the same logical effect are merged (1,550 faults
  become 111 variables for two rounds). A single-fault audit lists the faults no decoder can get right.
- **Decoders.** BP+OSD ranks by the fault priors, takes its solving set from the variables most likely to have
  fired, and searches every explanation by at most two variables exactly. An exact maximum-likelihood table is
  built for small models; it also gives the failure probability without sampling.
- Every result carries the failure probability of one bare qubit idling for the same number of layers.

Measured on the 3x3 code (fault rate p on two-qubit gates, measurement, reset and idling):

| | as found | after |
|---|---|---|
| noiseless round on a code state, probability each check reads +1 | 0.5 for all four | 1.0 for all four |
| measurements that are not their declared check (2x3, 3x3, 3x4, 4x4) | 6 of 6, 8 of 8, 10 of 10, 10 of 12 | 0 at every size |
| single faults no decoder can fix, two rounds | 78 of 1,196 | 0 of 1,550 |
| the same 600-shot run, p = 0.1% | 70 failures, 11.7% | 10 failures, 1.7% (0.9% to 3.0%) |
| the same 600-shot run, p = 0.05% | 33 failures, 5.5% | 2 failures, 0.3% |
| time of that run | 85 s | 2.4 s |

- **Exact table decoder, two rounds.** 1.25% at p = 0.1% and 0.333% at 0.05%, against 3.34% and 1.69% for a bare
  qubit idling for the same 34 layers. Halving p divides the failure probability by 3.4 to 3.9 over the grid
  from 0.2% to 0.0125%. The encoded and the bare qubit fail equally often at p = 0.35% (two rounds) and 0.32%
  (three rounds); below that the code helps. The repaired circuit has 34 layers for two rounds where the
  invalid one had 20, so the bare-qubit figure rose from 2.0%.
- **Monte Carlo against the exact figure.** 20,000 shots, two rounds, the module's sampler. p = 0.1%: table
  decoder 264 failures, 1.32% (1.17% to 1.49%), exact 1.25%; BP+OSD on the same shots 263. p = 0.05%: 72
  failures, 0.36% (0.29% to 0.45%), exact 0.333%; BP+OSD 74.
- **BP+OSD against the table.** All 111 single variables are decoded alike. Of the 6,105 pairs of variables the
  two agree on 5,979; weighted by probability BP+OSD gets 71.98% of double faults right and the table 72.05%.
- **Independent checks.** The state-vector run and the operator pull-back are separate scripts written for the
  check, not the module's own verifier. The single-fault count was also redone with the check's own
  gauge-membership test: 0 of 1,550 and 0 of 2,325.
- **The scoring rule.** On 6,000 sampled shots at fault rates of 0.2% and 0.5% (1,812 of them with two or more
  faults) the shots were also scored the long way: the decoded faults' data errors multiplied onto the final
  data error, failure when the product is not a gauge operator. The two rules agree on every shot, and every
  product commutes with every stabilizer (`after/scoring_crosscheck.json`).

Not changed, and still limits: the final readout is ideal; the data start in the code space without a
preparation circuit; the checks are the six-qubit stabilizers, not the two-qubit gauge operators the code is
usually run with; nothing was compared with an independent circuit simulator; one code at one size.

## The BP+OSD decoder for CSS codes (`decode_css_bp_osd`)

Candidates are ranked by the channel (fewest flips, beliefs only as tie-break), the solving set comes from the
bits most likely flipped, and every correction of at most two flips is searched exactly.

| code | weight 1, as found | weight 1, after | weight 2, after |
|---|---|---|---|
| Steane [[7,1,3]] | 6 corrected, 1 logical error | 7 corrected | 0 corrected, 21 logical errors |
| toric [[18,2,3]] | 18 corrected | 18 corrected | 135 corrected, 18 logical errors |

Every weight-2 error on the Steane code is beyond a distance-3 code, so 21 failures is the right answer there;
the 3 "corrected" in the as-found table were side effects of the wrong single-error answer. On all four
proposed distance-3 codes ([[7,1,3]], [[18,2,3]] and the two [[24,2,3]]) and both error types every single
error is corrected, and on all eight proposed codes no correction is heavier than the error of weight 1 or 2
that caused it (`after/css_decoder_all_codes.json`).

## The equation adapter (`equation_discovery.py`) and the shared error measure

- **Error relative to spread** (`scientific_search.normalised_rmse`), used by the equation, dynamics,
  reaction-network, population and materials adapters: root-mean-square error divided by the pooled standard
  deviation of the observations about their own mean.
- **Every term must help** (equation adapter): a support with a term whose removal does not worsen the
  adjudication error by more than 5% is rejected.
- **The forward test must extrapolate** (equation adapter): at least 20% of the forward split must lie
  outside the training range, and the error there must pass; otherwise the stage is unresolved.

The same twelve relations, 1% noise, five seeds:

| | as found | after |
|---|---|---|
| pure noise around 100 | 16 of 16 candidates validated, 5 of 5 runs | none, 5 of 5 runs |
| six polynomial laws, forward data 50% wider | true form validated with 8 to 172 candidates | true form validated alone, 30 of 30 runs |
| six non-polynomial laws, forward data 50% wider | none validated | none validated |
| every split from the training range | wrong form validated in 19 of 30 runs | nothing validated: the forward test is unresolved |

The second rule also removes validation when the data are good but never leave the training range. That is
intended; `min_forward_extrapolation_fraction = 0` switches the rule off and the evidence record says so.

Not changed: the dynamics, kinetics, population and materials adapters got the new error measure only. They
were not run on noisy data, and they have no term-support or extrapolation rule.

## CI

- **New workflow "Core engine tests"** (`.github/workflows/core.yml`): on every push or pull request to `stage`
  that touches `src/`, `pyproject.toml` or the workflow. It runs the 14 older test files (108 tests).
- **Its first run failed 3 tests** on GitHub's runner (GCC 15.2, Python 3.12) that pass on the machine the
  studies ran on (GCC 13.3, Python 3.13):
  - `oeg.c` did not compile: `oe.c` defines its own `fdiv`, and C23, the default of GCC 15, declares another in
    `math.h`. The six older wrappers now pass `-std=gnu11`, as `xe.py` and `sx.py` already did. The object code of
    `treeval.c`, `relkern.c`, `oe.c`, `tsetlin.c` and `oeg.c` is identical with and without the flag.
  - `ctxmix.c` did not compile: a call before the declaration, refused from GCC 14 on. A prototype was added; one
    instruction changes, on the path taken when an allocation fails.
  - A test of the restricted runner assumed `os` is already imported in a bare interpreter. That is true of
    Python 3.13 and not of 3.12. The test now imports it through the runner's builtins.
- `test_nnps.py::test_synthesize` needed a trained scorer file that is not in the repository; it now skips that
  part when the file is absent. `pandas`, which `banksim.py` and `offline_tabular.py` import, was in no extra
  of `pyproject.toml`; it is now in `studies` and in a new `core-tests` extra.
- **State.** "Core engine tests" on `ddbc08e`: 74 passed and 4 skipped (study-30 files and WebAssembly tools
  that the runner does not have), then 30 passed; run 47745804214. "Scientific search and QPhase validation" on
  `f44c290`: passed; run 47744296972. Its test list has 323 tests here: the 244 of the check, 30 added by the
  repairs and 49 added by commit `25b4d64`, which another session pushed in between.

## Left as found

- The scientific-search runner still accepts a time limit of NaN and lets a resource usage of NaN pass
  (section 7).
- The QPhase search is unchanged (section 6); its strict operation reader came with `25b4d64`, not from this
  check.
- The adapter tests other than the six added for the equation adapter still use exact planted answers. No
  adapter has been run on real data.
- None of the new areas has been compared with an existing tool, and none is a registered study.
