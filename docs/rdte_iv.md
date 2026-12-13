# RDTE IV · Hidden structure discovery

RDTE IV asks two questions. Does a reproducible change of slope explain an
ordered sweep? Can an observed covariance pattern be explained with only
local relationships, or is a shared factor useful? These are distinct tests.
The published susceptibility measurements are individual sweeps. They are
never treated as simultaneous sensor observations.

## Reproduce

Use the project's core test dependencies including SciPy. Both measurement
archives are [included with attribution](../data/rdte_iv/NOTICE.md). The
runner works offline.

```bash
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python scripts/bench_rdte_iv.py > rdte-iv.json
python -m pytest -q src/test_scientia_x_hidden_structure.py \
  src/test_scientia_x_latent_geometry.py src/test_scientia_x_transition_challenges.py \
  src/test_scientia_x_witness_data.py
```

The report contains fit and replay timings, fit counts, process peak RSS,
source checksums, model coefficients, controls and held-out predictions.
One local run of the full benchmark consumed 28.1 CPU seconds and 28.4 wall
seconds with a process peak of about 91 MiB. Timing starts after imports and
ends before serialization. The numerical worker shares the caller's process.
Input and fit limits do not impose an operating-system memory or time cap.

## Detecting a turn

```python
from scientia_x.hidden_structure import assess, replay
from scientia_x.witness_data import load

data = load("data/rdte_iv")
rows = data["sample1"]
train = rows[::2]
test = rows[1::2]
report = assess(train, test)
assert replay(train, test, report, report["digest"])
```

Input rows are strictly ordered coordinate, value and positive uncertainty
triples. Training accepts 16–128 rows. A disjoint evaluation needs at least
four interior observations. A candidate needs at least two evaluation points
on either side for acceptance. Keep the report digest separately. Replay
checks the observations, settings and deterministic result including the
fit count. Timings are intentionally excluded. Floating point replay assumes
the same numerical environment.

The training search fits smooth polynomials, reciprocal and rounded profiles
against continuous curves with linear, quadratic or saturating branches.
It tries observed coordinates and midpoints, retaining support on each side.
Scaled SVD solves use three robust passes with capped uncertainty weights.
A 48,000-fit allowance counts each candidate on every pass and fold.
Rank-deficient fits are discarded. Turning points require opposing slopes
and visible excursions. Slope mode instead permits a change of steepness.

Selection requires a win in three of four internal folds, over 20% aggregate
error improvement against the smooth rival, and knot spread within three
median sample gaps. The knot range describes fold sensitivity. A frozen
submission must also beat its smooth rival by over 10% and meet an absolute
error check relative to noise or response range. These are engineering
thresholds. No confidence level or thermodynamic classification is implied.

## Experimental evidence

[Takahashi et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC13423850/) report
a transition near 260 mK. The [data deposit](https://doi.org/10.5281/zenodo.15114443)
includes two susceptibility traces, one scaled by the authors. Both archives
are checked against fixed SHA-256 and published MD5 values. The same Sample 1
appears in both files. The loader counts it once and uses only the extended
data series for the noise exponent to avoid overlapping observations.

| Sweep | Observed maximum | Fitted knot | Fold range | Passed outer folds |
| --- | ---: | ---: | ---: | ---: |
| Sample 1 | 260 mK | 270 mK | 265–270 mK | 5/5 |
| Sample 3, scaled | 250 mK | 255 mK | 250–255 mK | 5/5 |

The fitted knot and the sampled maximum are different estimates. The separate
power-index slope search abstained on all three traces. It did not independently
confirm a common breakpoint.

Each of five interleaved outer folds keeps the endpoints in training. Each
of the 51 interior observations is predicted once. Mean absolute errors use
the published susceptibility scale of 10⁻³ SI.

| Prediction method | Sample 1 | Sample 3, scaled |
| --- | ---: | ---: |
| Global SCIENTIA-X science fit | 0.3465 | 0.3658 |
| Smooth rival | 0.2402 | 0.2709 |
| Joined curve | 0.1065 | 0.1299 |
| Linear interpolation | 0.0245 | 0.0221 |
| Shape-preserving cubic interpolation | 0.0106 | 0.0109 |

Interpolation is the best point predictor here. The joined model supplies
an explicit, testable transition estimate. The study is retrospective and
shares conditions and calibration across observations. It is not a new
replication experiment.

### Competing response models

`witness_models.propose_response` searches a reciprocal background plus
amplitude over shifted temperature, an activated response with exponential
suppression, and a response attenuated below the selected knot by a fitted
power of the temperature ratio. The last family is available only if a
transition passed training checks. Parameters are fitted on the source
sweep. Leave-one-out errors are conditional on the given nonlinear grid,
weights and knot. Only then does `transfer` evaluate the other whole sweep
on common support. No destination-side parameter is fitted.

| Frozen transfer | Reciprocal | Activated | Selected attenuation | Linear interpolation |
| --- | ---: | ---: | ---: | ---: |
| Sample 1 to 3, 51 points | 1.362 | 1.063 | 0.542 | 0.329 |
| Sample 3 to 1, 53 points | 1.464 | 1.099 | 0.632 | 0.324 |

These are phenomenological alternatives. Agreement does not uniquely establish
a spin liquid or a particle mediator. The acquisition helper ranks offered
temperatures by the squared smallest pairwise difference, normalized by a
noise and model-error floor and divided by declared cost. Both sweeps ranked
a gap near 70 mK first under equal costs. This is a proposed discriminator
between the fitted curves. No new measurement was acquired.

## Covariance geometry and limitations

`latent_geometry.analyze(training, holdout, edges)` operates on separate
time-by-channel matrices of stationary innovations. It checks training drift,
duplicate observations, geometry rank and sign connectivity before comparing
independent, edge-local, shared factor and combined models. Non-neighbor
covariances constrain the factor products. The residual covariance must be
positive semidefinite. Only one selected model reaches the last block.
A supplied measured common input can veto a latent interpretation.
An unobserved common input remains indistinguishable from a latent driver.
Repeated quantized rows across blocks are conservatively rejected.

Across seeds 42137, 26099 and 77841 the separate synthetic generator produced
18 turns and 18 controls. All turns were validated within 5% of the coordinate
range, with zero accepted controls. Simulated sensor runs recovered all
12 covariance families and rejected all nine negative controls. Repeated
seeds reuse the same families. These checks do not establish causal discovery,
quantum simulation or generalization to arbitrary scientific systems.
