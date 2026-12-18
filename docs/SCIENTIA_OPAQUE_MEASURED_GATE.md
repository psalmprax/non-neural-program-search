# SCIENTIA-X: measured routing for opaque polynomial evaluations

Standalone synthetic experiment, not production routing or a new mathematical method. Both routes receive the same point-evaluation interface and assume the oracle is a bivariate polynomial over the rationals of total degree at most four. The adaptive route looks for bounded shifted ridge structure; the strong progressive-fixed route can stop early too. All accepted results check the same 15-point unisolvent triangle by independent exact interpolation. The extra full-interpolation baseline is available in the first script.

Reproduce with Python 3.12 and SymPy 1.14.0:

```sh
python scripts/bench_sci_opaque_ridge.py
python scripts/bench_sci_measured_gate.py
python scripts/bench_sci_screening_heavy_gate.py
```

The measured scripts compare ordinary exact evaluation and a deliberately expensive workload doing real exact dense 16×16 determinants of matrices encoding the same polynomial. No sleeps, artificial latencies, external-service or production measurements. Exact outputs, query counts and point lists are reproducible; timings and timing-conditioned choices can vary by machine. Measurements are process CPU and exclude common harness setup/prechecks; matched per-case solving includes oracle calls and verification.

Within each family alternate cases to calibration and held-out development evaluation; finish calibration before reading held-out measurements. For each backend estimate per-use CPU from pooled measured evaluation latency, queries and arm overhead. Charge adaptive for both calibration arms over a hypothetical reuse horizon (100 for profile 1, 1000 for the separately generated screening-heavy profile 2); only choose adaptive if its estimated cost remains strictly more than 1% below fixed. Forced route failure is a separate correctness control; cached evaluations are reused and all 15 proof points still required. Timings for those controls are excluded from normal route aggregates.

| Profile/backend | Calibration / held-out | Adaptive / fixed unique queries on held-out | Gate choice | Held-out process CPU |
|---|---:|---:|---|---|
| 1 / direct | 23 / 23 | 221 / 227 | fixed | adaptive 25.7 ms, fixed 20.2 ms |
| 1 / determinant | 23 / 23 | 221 / 227 | fixed | adaptive 1.276 s, fixed 1.256 s |
| 2 / direct | 22 / 22 | 199 / 220 | fixed | adaptive 25.2 ms, fixed 17.2 ms |
| 2 / determinant | 22 / 22 | 199 / 220 | adaptive | gated 1.038 s, fixed 1.162 s |

Profile 2 determinant calibration used 2.182 s of CPU. Charging 22/1000 of calibration to the held-out cohort gives about 1.086 s vs 1.162 s (6.6% lower), conditional on the projected reuse. We did not observe 1000 calls in deployment. All held-out positive cases (6 or 4 per backend/profile) and the four forced fallback proofs used all 15 distinct points; all negative cases, including engineered perturbations that avoid nearly every proof point, were rejected. Query savings came from cheaper **rejection**, not proofs with fewer points.

Raw ordered-query/CPU JSONL: [p1-direct](receipts/scientia-measured-gate-p1-direct.jsonl), [p1-dense-det16](receipts/scientia-measured-gate-p1-dense-det16.jsonl), [p2-direct](receipts/scientia-measured-gate-p2-direct.jsonl), [p2-dense-det16](receipts/scientia-measured-gate-p2-dense-det16.jsonl). Neither profile is public external science data or the project's sealed holdout. No generalized speed, storage, cloud cost or novelty claim.
