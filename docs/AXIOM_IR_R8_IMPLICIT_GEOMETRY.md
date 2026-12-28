# AXIOM-IR R8 — nonlinear equation discovery by graded observation geometry

## Research boundary

The previous R7 proof-obligation geometry found relationships inside
constructive proofs. This work transfers the dependency idea to nonlinear
STEM equations in SCIENTIA-X. The engine is non-neural, first-principles
and exact for a declared finite polynomial chart collection. It does not
claim a universal law, a new published physics theorem, physical quantum
advantage, improvement to the 900-qubit DQI target or fault tolerance.
The existing sparse explicit-response and dynamics adapters are unchanged.

## 1. Implicit polynomial geometry

For rational observations x, lift every admitted monomial x^alpha of
degree <= d into an observation matrix. A polynomial relation is a
linear dependence among these columns. There is no designated response
variable, causal ordering, known interaction graph or supplied equation.

For each variable chart of support <= k:

1. Find a modular rank witness (an actual nonsingular original-row minor)
   over a declared prime coprime to all coordinate denominators. A full
   rank minor rules out nonzero rational relations in that observed chart.
2. Recover exact rational kernel vectors from the pivot minor, validating
   their residual on **every** training observation. Retry with full rows
   or another prime when the first screening block is underidentified.
3. Reuse earlier equations and their monomial multiples in the local
   relation quotient, separately at every degree. Only novel generator
   classes are emitted. Rank lower bounds and independently verified
   relation-span dimensions certify the complete observed chart kernels.
4. Adjudicate and forward-test frozen relations and replicate in separate
   disjoint observation blocks. Reject candidates that cease to hold.

An important failed first design retained the full degree-three span but
dropped a genuinely low-degree generator when a cancellation of
higher-degree multiples expressed it. This lost nine degree-three global
relation directions in the rational-curve case. The corrected **graded
quotient** keeps the complete degree filtration. It now recovers all
51 (width 12) or 55 (width 13) observed global curve kernel directions
through degree three. Expanded support from three to four variables then
recovers relations the narrower search could not represent. The original
failed experiment is archived separately.

The independent verifier imports no proposer functions: it rebuilds
monomials recursively, replays the actual modular minors, and verifies
every degree-restricted generated relation space using separately computed
modular coefficient ranks. After optimization it uses one no-pivot
elimination to certify all leading principal minor prefixes and reuses
coordinate powers. On the recorded 12 certificates, results replayed
identically; observed verification time improved 5.09–8.15x (before/after
runs, not interleaved). This is verification acceleration, not a claim
that local search always beats global matrix elimination on wall time.

Finite data cannot identify an unrestricted equation. Local completeness
is explicitly bounded by degree, support and supplied observations.
The full-global dictionary baseline below receives more observations;
local discovery benefits from the declared sparsity prior.

## 2. Exact results, unseen regimes and fresh measurement budget

Known-to-evaluator but hidden-from-proposer laws cover independent
products and rational surfaces, coupled nonlinear equations, rational
curves and synthetic rational vector fields. Random coefficient seeds
and coordinate permutations vary the cases. The oracle constructs the
data and verifies discovered equations by independent SymPy exact
rational substitution; Groebner reduction checks planted-equation
membership in the discovered ideal. No oracle equation is supplied to
the proposer.

| Panel | Result |
|---|---:|
| Original 12 exact cases, after scope expansion | 48/48 planted equations; 12/12 full observed global degree-three spaces |
| Two new 24-coordinate cases, 44 training observations each | 8/8 planted laws |
| Nine fresh cases, fixed chart-size + four observation budget | 36/36 planted laws |
| Total distinct exact cases | 23, 92/92 planted equations |
| Exact continuum identities, including derived relations | 107 |
| Fully independent observation cloud | No admitted relation |
| Confounded observation curve | Apparent relation rejected by intervention |

The fixed fresh budget uses 24 training rows for three-variable charts
(20 monomials) and 39 for four-variable charts (35 monomials), plus 54
separate adjudication/forward/replication rows. In the 12/13-variable
fresh cases the global degree-three comparison actually uses 475/580
training rows, giving **12.18–24.17x fewer fitting observations** for
the declared local sparsity prior. All eight 12/13-coordinate fresh cases
also complete the global observed degree-three kernel when independently
checked on the larger matrix. At 24 coordinates the global dictionary
has 2,925 columns and 24 observations leave 2,901 null directions;
the local chart engine still recovers all four planted relations from
24 rows. Its global relation space is explicitly **not complete** there.

For the three original rational-vector-field cases, recover the rate
from the implicit equation and independently integrate 12 unseen
initial conditions per case with SciPy's solver, 61 outputs per
trajectory. The independently recovered rational rate equals the evaluator
rate exactly; this is a simulated dynamics test, not a laboratory finding.

## 3. Calibrated noisy equations

For additive independent Gaussian errors with known per-coordinate
standard deviations, define corrected monomials by

\[
H_0(y)=1,\quad H_1(y)=y,\quad
H_k(y)=yH_{k-1}(y)-(k-1)\sigma^2H_{k-2}(y).
\]

Then E[H_k(Y)|X=x]=x^k for the declared Gaussian model. Products of
these corrected moments estimate the clean lifted Gram matrix, whose
small eigenvectors propose implicit equations. Finite-sample moment
matrices can be indefinite; no proof is inferred from their eigenvalues.
A bounded primitive-integer coefficient prior rounds candidate directions
to a compact relation. Gradient-scaled residuals independently validate
frozen proposals on disjoint regimes; this is a first-order residual
diagnostic, not an exact statistical confidence interval.

The strict uncorrected TLS and gradient-reweighted IRLS controls use
the same chart search and integer prior. A relaxed lattice mode removes
an overly restrictive singular-gap filter. The Gaussian moment mode
adds noise-deconvolved geometry. Fresh seeds after the strict pilot:

| Absolute calibrated noise SD | TLS / IRLS | Relaxed lattice | Corrected moments |
|---|---:|---:|---:|
| 0.001 | 8/8 | 8/8 | 8/8 |
| 0.005 | 6/8 | 8/8 | 8/8 |
| 0.02 | 4/8 | 6/8 | 8/8 |
| 0.05 | 2/8 | 4/8 | 8/8 |
| Total exact oracle matches | 20/32 | 26/32 | **32/32** |

The noise values are absolute standard deviations in the synthetic
unit-scale coordinates, not universal percentages. No admitted equations
on eight independent null datasets. A further irrational-coefficient
control produces four approximate integer candidates at the larger
noise scales; these cannot be called exact laws. A frozen-coefficient
**precision intervention** uses independently generated replication
observations with calibrated SD 0.001 and the same hidden laws. All four
approximate irrational relations fail; all 32 true small-integer
relations remain admitted. This illustrates how to resolve observational
ambiguity rather than assert certainty from noisy fit.

The noisy prototype searches one relation per minimal variable support
and cannot yet resolve arbitrary overlapping noisy relation spaces,
unknown noise covariance, derivative estimation errors, or arbitrary
coefficient priors. Exact algebraic identity is established only for
these hidden synthetic oracles, not from noisy evidence alone.

## 4. Verification and reproducibility

All 53 scoped regression tests passed, including graded relation
certificates, support bounds, rational bad-prime controls, intervention
rejection, independent noisy binding, and prior equation/dynamics/
invariant tests. The evidence includes compressed exact certificates,
per-case receipts, pre-correction negative results and file hashes.

- [Exact receipts](evidence/axiom-ir-r8-implicit/exact-receipt.json.gz)
- [Expanded scope / 24-coordinate receipts](evidence/axiom-ir-r8-implicit/expansion-receipt.json.gz)
- [Fresh measurement-budget receipts](evidence/axiom-ir-r8-implicit/measurement-receipt.json.gz)
- [Noisy comparison](evidence/axiom-ir-r8-implicit/noise-receipt.json.gz)
- [Precision intervention](evidence/axiom-ir-r8-implicit/precision-receipt.json.gz)
- [Regression tests](evidence/axiom-ir-r8-implicit/local-tests.txt)

From repository root, NumPy/SciPy/SymPy are sufficient for the research
benchmarks; core exact and noisy modules require NumPy only. Decompress
receipts with gzip and compare the raw SHA-256 files for exact bytes.
Commands:

```sh
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1
python scripts/bench_implicit_geometry_r8.py --out docs/evidence/axiom-ir-r8-implicit/exact-receipt.json
python scripts/bench_implicit_geometry_expansion_r8.py --out docs/evidence/axiom-ir-r8-implicit/expansion-receipt.json
python scripts/bench_implicit_geometry_measurement_r8.py --out docs/evidence/axiom-ir-r8-implicit/measurement-receipt.json
python scripts/bench_implicit_geometry_noise_r8.py --out docs/evidence/axiom-ir-r8-implicit/noise-receipt.json
python scripts/bench_implicit_geometry_precision_r8.py --noise docs/evidence/axiom-ir-r8-implicit/noise-receipt.json --out docs/evidence/axiom-ir-r8-implicit/precision-receipt.json
```

Next research: coupled noisy relation quotients, correlated/heterogeneous
noise calibration, derivative inference from raw time series, and
independently authored external scientific benchmarks. Keep all existing
accepted scientific release gates; these implementations remain opt-in.
