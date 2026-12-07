# Check of the 169 commits up to 6bbdc0d (6 and 7 December 2026)

Between 6 December 02:04 and 7 December 01:26 (Berlin time), 169 commits went to `stage`: 65 new files and
15,571 added lines. They add three new areas next to the program-search engines: a quantum-circuit search
(QPhase), a shared "scientific search" runner with nine adapters and chemistry/materials helpers, and a
quantum error-correction module (QEC-X) in three layers. None of it is a registered study. This page is the
check of that work **as it was found** at commit `6bbdc0d`; what was changed afterwards is in the two parts
that follow it, "After the check" and "Second round".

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

Not changed in this round: the dynamics, kinetics, population and materials adapters got the new error measure
only. They were not run on noisy data, and they had no term-support or extrapolation rule. The second round,
below, ran them on noise and gave them the term rule.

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

# Second round, the same day: numbers that are not numbers, and noise

The owner asked for the two NaN cases of section 7 to be closed and for the four fitting adapters without a
noise test to get one. Commits `c11703c` (non-finite numbers), `2184445` (the adapters) and `90cf401` (script
and outputs, in `results/check_6bbdc0d/noise/`; `summary.json` there has one line per scenario). Everything
here is exploratory: synthetic data, one planted model per adapter.

## Numbers that are not numbers

Every comparison with NaN is false, so a gate written as "reject when the value is above the limit" lets NaN
through.

- **Budget.** `ScientificBudget` refuses any limit that is not a finite number. A time limit of NaN used to be
  accepted and never expired.
- **Reported usage.** A limited resource that a candidate reports as missing, NaN, infinite, negative or not a
  number is a violation. A usage of NaN used to pass every limit.
- **The unique decision** needs the value `True` from the adapter. `uniqueness_supported` used to be read by its
  truth value, so NaN or the text "no" allowed the decision, and the search summary's `complete` withheld it
  only when it was exactly `False`.
- **Equation adapter.** The gates rewritten in `5abdc4f` compared with `>` and `<`, which a NaN error or
  threshold passes. That fault came in with the first round: the four sibling adapters had the safe form all
  along. The gates are back in that form, and the constructor refuses thresholds that are not finite.

Five tests, all of which fail on `e994cf5`.

## The dynamics, reaction-network, population and materials adapters on noisy data

### What was run

`noise_adapters.py`, the same script on three states of the code: `6bbdc0d` (as found), `e994cf5` (after the
first round, which gave these adapters the new error measure and nothing else) and `2184445` (now). Default
thresholds throughout: a normalised error of at most 3%, and 5% for materials.

| adapter | planted model | candidates |
|---|---|---|
| dynamics | a predator-prey vector field with three terms | every support of up to four terms of degree at most two: 31 |
| reaction network | A -> B -> C | up to three of five balanced reactions |
| population | two competing populations, three interactions | any of the four possible interactions: 16 |
| materials | a property linear in the mean atomic number | one or two of the eleven descriptors that vary in the data: 66 |

- **Noise** is Gaussian with a standard deviation given as a share of the spread of each measured quantity, in
  every split: derivatives, trajectories, properties.
- **Null** is a target that does not depend on the inputs.
- **Other** is data from outside the adapter's family, with 1% noise: predation that saturates, a
  Michaelis-Menten step, a true reaction missing from the library, a population that declines when rare, a
  property curved in its descriptor.
- Five seeds for every scenario. 100 seeds for exact data, 1% noise and null on the three fast adapters. 20
  seeds for 1% noise and null on materials, on the final code only.

### As found

- **Null and other data: sound.** Nothing was validated in any of 1,370 such runs, on any of the three states
  of the code.
- **A planted model never came alone.** Every candidate that adds a term to it was validated with it:

  | | exact data | 1% noise |
  |---|---|---|
  | dynamics, 100 runs | 2 extra per run | 2 extra per run |
  | population, 100 runs | none | 1 extra per run |
  | reaction network, 100 runs | 1 or 2 extra per run | nothing validated at all (next point) |
  | materials, 5 runs | 10 extra per run | 10 extra per run |

  The runner reports this as several hypotheses, which is honest. But each extra one contains a term the data
  do not support. The equation adapter had the same fault before the first round.
- **Reaction network: any noise, nothing validated.** 0 of 100 runs at 1% noise. The adapter required the
  measured derivatives to conserve the elements to within `conservation_tolerance`, 1e-9 by default. Raising
  that tolerance to 0.05 gave the planted network in 100 of 100 runs, alone in 7. But the same number decides
  whether a reaction of the library balances: raised to 1 or more, it admits reactions that do not.
- **Materials at `6bbdc0d`:** 21 candidates validated per run at every noise level up to 10%. That was the old
  error measure (section 7); the first round had already brought it to 13, 12 and 11 per run at 0%, 1% and 3%
  noise and none above.

### What was changed

- **Every term must help**, in all five fitting adapters (`scientific_search.term_support`). The candidate is
  refitted on the training split without the term, and both versions are scored on held-out data. The term
  stays when the version without it is worse by more than `min_term_rmse_gain` (5%) for at least one observed
  variable, and not better over all variables together.
  - The first test is per variable so that a term which matters only for a variable of small spread is not
    lost in the pooled error.
  - The second test was added during this work. Reactions share rate constants across species, so a refit
    without one reaction shifts the other rates. In the test with a reaction that only one batch of data
    supports, that made a species the reaction does not touch look about three times worse without it, while
    the two species it does touch, and the network as a whole, were predicted better without it.
- **On every held-out split, not on one.** The rule runs on the adjudication split and again on every
  stability split. One small split is not enough: with 60 training and 30 held-out samples, a term that does
  nothing passes one split in 1.07% of 200,000 simulated cases and three splits in 1 of them
  (`term_rule_simulation.py`). The materials problem has splits of that size. With the rule switched off on
  the stability splits (`noise_adapters.py --rule-on-adjudication-only`), three pairs that add a descriptor
  to the planted one are validated in one of the five runs at 1% noise, and three in one of the five at 3%.
  With the rule on every split those candidates pass adjudication and stop at the stability splits, and none
  is validated. For the other three adapters, whose held-out splits have 100 or 120 samples, switching it
  off changes nothing.
- **Reaction network: the data check is its own setting.** `max_normalized_element_imbalance` limits how far
  the measured derivatives are from conserving each element, on the scale of the residual; left unset, it
  equals the residual tolerance in force. `conservation_tolerance` keeps to what is exact by construction: the
  balance of each reaction, the element totals along the model's own trajectories, and how far below zero a
  concentration may be.
- **Settings.** `min_term_rmse_gain` must be a finite non-negative number, in the constructor and when given
  with the problem; otherwise the candidate is left unresolved.

### After

100 runs each unless stated; "alone" means the planted model is the only candidate validated.

| | as found | first round | now |
|---|---|---|---|
| null or other data, runs with anything validated | 0 of 450 | 0 of 450 | 0 of 470 |
| dynamics, 1% noise | planted with 2 extra, every run | the same | planted alone, 100 of 100 |
| population, 1% noise | planted with 1 extra, every run | the same | planted alone, 100 of 100 |
| reaction network, exact data | planted with 1 or 2 extra, every run | the same | planted alone, 100 of 100 |
| reaction network, 1% noise, default tolerances | nothing validated | nothing validated | planted alone, 100 of 100 |
| materials, 1% noise, candidates validated per run (5 runs) | 21 | 12 | 2 |
| validated candidates that add a term to the planted model, all runs | 1,186 in 1,020 runs | 1,071 in 1,020 runs | 0 in 1,040 runs |

Noise at or above the tolerance, five runs each, runs in which the planted model is validated:

| noise | adapter | as found | first round | now |
|---|---|---|---|---|
| 3%, equal to the tolerance | dynamics / population / reaction network | 5 / 3 / 0 | 0 / 1 / 0 | 0 / 1 / 2 |
| 5% and 10% | dynamics, population, reaction network | 0 | 0 | 0 |
| 5% and 10% | materials (tolerance 5%) | 5 of 5, with 20 other candidates | 0 | 0 |

- The equation adapter's twelve-relation results are unchanged by the second round: all 24 rows are identical
  (`noise/equation_laws.json`).
- The measurement on the final code was repeated from an export of commit `2184445` itself; all eight output
  files are identical apart from run times.

### Limits that remain

- **The tolerance is a fixed share of the spread, not an estimate of the noise.** With noise at the
  tolerance the planted model is validated in 0, 1 and 2 of 5 runs, and above it in none. That is the safe
  direction, but a user with noisier data has to raise the tolerance knowingly, and a higher tolerance also
  admits worse models.
- **Materials: a stand-in is validated beside the planted relation.** The pair (mean atomic mass, mean
  valence electrons) matches the property within the 5% tolerance and passes every gate: in 5 of 5 runs on
  exact data and 20 of 20 at 1% noise. A second pair (mean atomic mass, standard deviation of the atomic
  number) passes in 5 of 5 on exact data and 3 of 20 at 1% noise. Both descriptors of each pair help. The
  data cannot tell these from the planted relation at that tolerance, so the result is several hypotheses.
  At 3% noise only the planted relation is validated, in 5 of 5 runs.
- **Errors are pooled over the observed variables.** A variable whose spread is much smaller than the others'
  hardly counts in the residual gate. Unchanged.
- **Population: samples of an absent population.** Where a population is at zero, its measured rate of change
  must be zero to within `boundary_tolerance`, 1e-9 by default. With noisy rates the adapter then proposes
  nothing, in 100 of 100 runs; with the tolerance at 0.05 the planted graph is validated alone in 100 of 100.
  Left as designed, with a test that states it.
- **Negative concentrations and abundances are refused.** Measured values that noise takes below zero have to
  be clipped first; the script does that.
- **One validated candidate is still reported as `INSUFFICIENT_EVIDENCE`.** These adapters set
  `uniqueness_supported = False`, because a bounded family of models cannot show that nothing else fits. The
  decision is then the same as when nothing is validated; the list of validated candidates tells the two
  apart.
- **Four adapters were not part of this:** molecular, spectral, mechanism and pathway. Their tests still use
  exact inputs.
- One planted model per adapter, 5 to 100 seeds, and Gaussian noise that is independent from sample to sample.
  Measured data have correlated noise, drift and outliers.

## Tests and CI

- **37 new tests:** 5 for non-finite numbers, 6 for the shared rule and 26 for the five adapters (noisy data,
  exact data, a null target, noise above the tolerance, a term that only one batch of data supports, and the
  settings). On `e994cf5`, 29 of the 37 fail. The other eight already held: nothing validated on a null target
  and nothing validated above the tolerance, for each of the four adapters.
- The test list of the "Scientific search and QPhase validation" workflow now has 360 tests: the 323 of the
  first round and these 37.
- **State.** On `90cf401`: "Scientific search and QPhase validation" passed with 360 tests, run 47767812886;
  "Core engine tests" passed with 74 passed and 4 skipped, then 30 passed, run 47767812704
  (`noise/ci_and_tests.txt`).

# Left as found, after both rounds

- The QPhase search is unchanged (section 6); its strict operation reader came with `25b4d64`, not from this
  check.
- The molecular, spectral, mechanism and pathway adapters are still tested on exact inputs only. No adapter
  has been run on real data.
- None of the new areas has been compared with an existing tool, and none is a registered study.
