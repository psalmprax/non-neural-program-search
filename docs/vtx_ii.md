# VTX-II — testing a quantitative prediction

This extends the [VTX pilot](vtx_pilot.md). It asks whether a **specified
observable effect** exceeds a minimum after accounting for a conventional
model and measurement error. A positive residual can have several causes.
The program never attributes it to a new mechanism.

**There are no Integratron measurements in the benchmark.** Time manipulation,
antigravity, cellular rejuvenation and excess energy generation remain
unresolved. The [Huntington archive announcement](https://www.huntington.org/watch-read-listen/news/huntington-acquires-archive-integratron-and-ufo-movement)
reports that the proposed machinery was never fully installed.

## Run and verify

From the repository root, use a fresh directory for each example.

```sh
python scripts/bench_vtx_ii.py benchmark > vtx-ii.json
PYTHONPATH=src python -m pytest -q src/test_scientia_x_vtx*.py

python scripts/bench_vtx_ii.py example clock trial
plan=$(python scripts/bench_vtx_ii.py pin trial/plan.json)
python scripts/bench_vtx_ii.py assess trial/plan.json trial/records.json \
  --plan-digest "$plan" > trial/report.json 2> trial/report.sha256
python scripts/bench_vtx_ii.py verify trial/plan.json trial/records.json trial/report.json \
  --plan-digest "$plan" --report-digest "$(cat trial/report.sha256)"
```

Substitute `force`, `energy` or `aging` for `clock` to see each complete input
schema. The physical examples deliberately inject synthetic signals. The
aging example uses a published group estimate. Never relabel generated data
as measurements.

For a new study, create the plan and independently retain its digest **before**
inspecting results. Retain the report digest separately after assessment.
Verification recomputes the models, control checks and decision and compares
the canonical JSON digest. The example uses local files for convenience.
A digest alone cannot establish preregistration time, data authenticity,
independence, instrumentation quality or blinding. Check those externally.

## Decision contract

The plan fixes the study, origin, endpoint, unit, lab roster, direction
(+1 or −1), positive minimum effect M and a smaller positive equivalence
margin ε. Select margins with a domain expert before evaluation. The example
thresholds are illustrative. No universal detection limit is assumed.

For every physical record, estimate the contrast between active and sham
residuals. Supply positive absolute bounds in the endpoint unit covering
sensor error, drift, model approximation, timing, integration and systematic
effects. The program adds bounds conservatively with a floating point
allowance. This is conditional interval arithmetic. Statistical confidence
requires a justified joint coverage model. See [NIST guidance on uncertainty](https://pml.nist.gov/cuu/Uncertainty/coverage.html).

Each record needs independent source and calibration identifiers, a known
calibration check at least as large as M, documented randomization, blinding
and complete accounting. Sham and calibration errors including bounds must
fit inside ±ε. Failed controls, copied traces, missing replications and
reused source or calibration identifiers trigger abstention. Invalid schemas,
nonfinite values, a changed plan and duplicate or unexpected labs are rejected.
Keep the entire roster even when an observation fails.

| Endpoint result | Rule after the controls pass for at least two independent groups |
| --- | --- |
| SUPPORTED | Every signed interval has lower bound at least M. |
| CONVENTIONALLY_EXPLAINED | A physical contrast and its modeled contribution exceed ε in every group, and every corrected interval lies inside ±ε. |
| REFUTED | Every upper bound is below M and the preceding rule did not apply. This excludes the specified magnitude under the stated assumptions. |
| UNRESOLVED | Evidence is incomplete, inconsistent or too imprecise. |

The mechanism field stays unresolved for every outcome. The software checks
declared controls and flags obvious reuse. Independent replication needs
external verification. Bounds on individual effects do not automatically
give simultaneous coverage across multiple endpoints.

## Models and evidence

**VTX-11 and VTX-15 — clocks and interference.** Fractional rate is test
minus reference. Use the same speed frame and gravitational sign convention
for both clocks. The weak-field model adds `g Δh/c²`, the velocity correction
`−(v² − v_ref²)/(2c²)` and calibrated local electric and magnetic slopes
times their field changes. Higher-order, thermal and readout corrections
must be bounded separately. For the swap, supply the independently corrected
reversed contrast in the same readout sign convention. If forward and
reversed signals are D+B and −D+B, their half-difference estimates the
device term D and half-sum estimates readout bias B. Excessive or uncertain
bias blocks a decision. A device term alone cannot establish a change in
proper time.

**VTX-12 — force.** Use upward-positive force in newtons after taring the
static load. The model includes [normal radiation pressure](https://openstax.org/books/university-physics-volume-2/pages/16-4-momentum-and-radiation-pressure)
on an opaque target, the force on a fixed vertical magnetic dipole in an
axial gradient, buoyancy and an independently determined background.
Use a consistent tare convention to avoid subtracting the same effect twice.
A residual force does not identify a gravitational interaction.

**VTX-13 — existing aging studies.** Supply published aggregate Cohen's d
and the reported 95% limits for the same endpoint, contrast and follow-up
in independent cohorts. No participant-level data or exposure procedure is
required. Each interval is checked separately. Do not combine different
biomarkers as independent replications. A marker change cannot by itself
establish rejuvenation or clinical benefit.

**VTX-14 — energy.** For a [closed mass boundary](https://www1.grc.nasa.gov/beginners-guide-to-aeronautics/first-law-internal-energy/),
provide synchronized uniform time series of input and output power, heat
flows and all stored energy. The model integrates the signed flows with
the trapezoid rule in seconds, watts and joules. Expected nonthermal output
equals nonthermal input plus net heat received minus the change in storage.
Supply actual channel measurements including measured zeros. Do not count
heat twice. Uniform timestamps cannot detect aliasing or omitted reservoirs.

## VTX-16 and VTX-17 — falsification and independent checks

The synthetic suite covers seven scenarios in each physical domain. A
calibrated injection clears M, a conventional artifact is explained, and
a sufficiently precise null excludes M. Borderline signals, bad shams,
bad calibration and conflicting replications stay unresolved. Separate tests
cover channel swaps, data reuse, tampered reports and numerical cancellation.

Four external checks use published summaries. They are controls for methods
and units, without site-specific evidence.

| Source | Check |
| --- | --- |
| [Chou et al., Fig. 3](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=905055#page=3) | For a 0.33 m elevation change, the conventional prediction is 3.60 × 10⁻¹⁷ versus the reported (4.1 ± 1.6) × 10⁻¹⁷. The difference is 0.31 reported uncertainties. |
| [Tajmar et al., section 5](https://link.springer.com/article/10.1007/s12567-021-00385-1) | At the reported maximum 11 W, P/c gives a 36.7 nN scale. The reported noise range was 10–30 nN. This is a scale comparison, not a thrust detection. |
| [NIST calorimeter calibration, section 5](https://tsapps.nist.gov/publication/get_pdf.cfm?pub_id=24093#page=8) | Applying the 15.87 J/mV factor to an instrument calibrated at 15.23 J/mV would overstate energy by 4.20%. The swap is hypothetical. |
| [CALERIE trial, 24-month intention-to-treat results](https://pmc.ncbi.nlm.nih.gov/articles/mid/NIHMS1860504/) | The reported DunedinPACE interval excludes zero. PC PhenoAge and PC GrimAge include zero. All three are from the same dietary intervention, so independent replication is absent here. |

## VTX-18 — learning alternative explanations

The existing representation evolution loop learns two exact synthetic
readout maps. Signed settings are dimensionless integers. Only development
gets reference formulas. A separate audit uses four ordinary tasks and an
incompatible shift. The program rebuilds the experiment to check every
promotion. Neither the fitted formulas nor these audit labels enter the
physical decision path.

The seed-18 replay solved 1, 2 and 4 ordinary tasks at successive checkpoints.
Every arm rejected the shifted readout. Memory alone also solved 4/4.
Coordinate trials including the control rose from 30 to 39. This demonstrates
reuse on a constructed example. It supplies no evidence of faster search.
