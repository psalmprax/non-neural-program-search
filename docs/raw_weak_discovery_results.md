# AXIOM / SCIENTIA-X raw-data equation-discovery challenger

Exact stage base: `0a3909c751e5fd33c41ee7ae04170717ceb2e2d2`. New code is optional and has not changed the incumbent, default discovery path, or GitHub. Requires the existing optional SciPy studies dependency. No claim of novel mathematics, externally verified scientific law, or arbitrary-domain superiority.

## Measured result
Each panel has 144 positive synthetic trials (four scalar regimes, three noises, 12 seeds) per method, 36 separate negative controls per method, and an independent initial-condition rollout. Success requires admitted model, correct operator support, relative coefficient error <15%, and normalized rollout error <15%. Runtime includes preprocessing, threshold selection and validation, excludes independent data generation and blinded evaluation. Original weak quadrature failed; discrete polynomial moment-corrected quadrature passed the predeclared aggregate gate on fresh seeds, independently replicated on a second seed panel. Strong baseline is the existing stage STLSQ API with smoothed finite differences and the same feature library and center locations.

| Version and fresh seed panel | Strong successes | Weak successes | Paired improvement 95% bootstrap CI | Median runtime ratio | Negative admissions |
|---|---:|---:|---:|---:|---:|
| Uncorrected, 20270102–13 | 48/144 | 55/144 | −2.78 to +12.50 pp | 1.12× | 0/36 each |
| Corrected, 20270301–12 | 50/144 | 74/144 | +9.03 to +24.31 pp | 1.17× | 0/36 each |
| Corrected, 20270501–12 | 48/144 | 68/144 | +6.25 to +21.53 pp | 0.84× | 0/36 each |
| Corrected + strict gate, same 20270501–12 | 48/144 | 68/144 | +6.25 to +21.53 pp | 1.42× | 0/36 each |

The corrected panel 20270301–12 seed-clustered CI (to acknowledge reused seeds across regimes) is +11.81 to +20.83 pp. The latest strict gate removes 8 incorrect positive admissions (43→35) without reducing successful cases; strong has 30 incorrect admissions. This gate still does not guarantee correct support. In the latest fresh panel both weak variants score 40/48 clean, 24/48 iid, 4/48 correlated, compared with strong 46/48, 0/48, 2/48. Consequently no default promotion: gains are largely iid noise, clean performance regresses, and correlated noise remains almost completely unresolved. No synthetic-design or threshold tuning used the fifth trajectory. The sequential protocol records development/holdout separation; simulated traces are reproducible but not an external laboratory benchmark.

Mathematical mechanism: move derivatives onto compact polynomial test functions; adjust only interior quadrature derivative weights so sampled polynomial moments through degree 4 exactly satisfy discrete integration by parts. The strict gate checks residuals on both halves of a separate noisy validation trace and independent RK45 forward prediction, refusing nonfinite, over-budget, or high-error results. It does not refit. Candidate does not recover cross-coupled or unrestricted PDEs.

## Reproduction
Install NumPy, SciPy, pytest and existing project dependencies. Run from pinned checkout after applying patch:
```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_weak_discovery.py --out receipt.json
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_weak_discovery.py --out corrected.json --start 20270301 --challenger weak_corrected
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_weak_discovery.py --out replication.json --start 20270501 --challenger weak_corrected
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_weak_discovery.py --out gated.json --start 20270501 --challenger weak_gated
PYTHONPATH=src python -m pytest -q tests/test_raw_weak_discovery.py src/test_umsd_pde_discovery.py
```
22 scoped tests passed including the unchanged incumbent's exact stage tests; pytest plugin deprecation warning only. Independent replay on the exact stage patch reproduced 48/144 versus 68/144 and zero negative admissions; replay median ratio 1.376. Raw arrays reproduced deterministically by seed; every trial including failures retained in the evidence archive (SHA256 bb00be0990fb6ac248b641b6cdd55e8395331b3eaf86981155aeae4d1b0282e0). Historical field promoted means the local aggregate benchmark gate only, not a default model change; the script now explicitly records passes_bounded_gate and default_promoted=false. Hosted CI executes the pinned bounded replay.
