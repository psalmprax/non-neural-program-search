# SCIENTIA-X train-only routing and batched screening increment

Exact PR #58 base `32ffe27f2489dac4c1af22474e86ba118f258c4d`. New module only; all incumbents and prior sealed panels unchanged. Normalized Gram batch screening retains exact SVD fallback for condition >=1e4, then exact SVD refit of finalists and all existing independent gates. Polynomial route is decided from training-only screened scores and invokes existing multiscale strict validation. No fallback after validation failure.

## Development and selection
Independent development 3 seeds: openbasis 63/90, fast_open 63/90 (same aggregate and all panel counts), router 74/90. Fast_open median 30.90ms vs48.73ms openbasis. Router median 29.81ms and recovers noisy polynomial performance; selected by frozen rule before independent fresh. Both had 3/15 negative admissions solely off-grid unsupported frequencies; no default promotion.

## Locked OOD panel (8 new seeds)
Ten regimes, variable coefficients, new non-polynomial frequency combinations and unseen heteroscedastic AR(1) noise. Same raw observations, independent fifth trajectory, exact family/support/scale and <15% physical parameter/rollout errors for success.

| Metric | Multiscale | Openbasis | Router |
|---|---:|---:|---:|
| Total successes | 92/240 | 159/240 | **185/240** |
| Polynomial | 92/96 | 53/96 | **79/96** |
| Clean polynomial | 32/32 | 32/32 | 32/32 |
| Trig/hyperbolic/exponential | 0/96 | 90/96 | 90/96 |
| Rational | 0/48 | 16/48 | 16/48 |
| All clean | 32/80 | 80/80 | 80/80 |
| IID | 31/80 | 46/80 | **60/80** |
| Novel AR(1) | 29/80 | 33/80 | **45/80** |
| Wrong-support positive admissions | 112 | 22 | 24 |
| Designated negative admissions | 8/40 | 8/40 | 8/40 |
| Median fitting/prep/validation | 8.84ms | 49.29ms | **31.23ms** |
| Total positive fitting time | 2.365s | 12.893s | **8.024s** |

Paired seed-clustered overall gain vs openbasis +10.83 pp (95% interval +8.33 to +13.33); polynomial +27.08 pp (+20.83 to +33.33); AR1 +15.00 pp (+7.50 to +21.25). Total time speedup 1.607x vs openbasis, 1.578x median speedup; router still 3.53x multiscale median and 3.39x total. Route chose existing polynomial path for 82/240 cases. Router total discoveries/second 23.06 vs12.33 openbasis (~1.87x), but this is fixed synthetic panel, not general throughput.

**Promotion failed:** wrong support admissions increased by 2 vs openbasis; all 8 intentionally unsupported off-grid frequencies accepted by each method (zero other negative admissions). Rational noisy support remains 0/32; speed >2x multiscale. These are real limitations and no threshold modified after locked test. Openbasis and multiscale remain unchanged, router optional only; no universal or mathematical-novelty claim. Existing baselines inherently cannot emit nonpolynomial families.

## Replay
```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_equation_router.py --out development.json --start 20280501 --seeds 3 --mode fast_open router
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_equation_router.py --out fresh.json --start 20280701 --seeds 8 --mode router
PYTHONPATH=src python -m pytest -q tests/test_raw_equation_router.py tests/test_raw_openbasis_discovery.py tests/test_raw_multiscale_discovery.py tests/test_raw_weak_discovery.py src/test_umsd_pde_discovery.py
```
40 scoped tests passed including six new batched-solve/conditioning/validation route and coefficient-independence tests. No hosted CI or full suite run. All rejected development candidates and fresh failures retained. No remote changes from isolated experiment.
