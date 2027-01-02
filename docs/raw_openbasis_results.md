# SCIENTIA-X structural open-family scalar ODE challenger

Exact PR #58 base: `80770a6aac0a4b7223d1e91d5c9389eb9f799f44`. Additive optional development; no old frozen panel touched and no default changed. The new family generator searches polynomial plus one trigonometric/hyperbolic/exponential term at a generic bounded frequency grid, or a rational numerator over an unknown normalized quadratic denominator. The identity
\[
u' (1+b_1u+b_2u^2)=P_3(u)
\]
becomes linear regression in unknown numerator and denominator coefficients in weak form by integrating by parts the primitive
\[
u + b_1 u^2/2 + b_2 u^3/3.
\]
No true denominator or coefficient supplied. Condition and excitation checks, sign-stable train-only fold scoring, ambiguity refusal, pole safety, noise-scaled canonical weak error and separate strict validation gate preserve boundaries. This is a finite model-family search, not proof of a novel law.

## Locked independent panel (8 new seeds)
Each positive has three observed training traces, separate observed validation, and unseen clean independently integrated trajectory. Raw signals identical across algorithms; structural success requires matching family, scale, support, <15% relative physical coefficients and <15% normalized independent rollout. Existing incumbents only implement polynomial library, so their zero non-polynomial structural scores are expected by design (not fair evidence of general inferiority).

| Metric | Strong | Weak-gated | Multiscale | New open-family |
|---|---:|---:|---:|---:|
| Overall structural successes | 22/192 | 30/192 | 47/192 | **130/192** |
| Polynomial | 22/48 | 30/48 | 47/48 | 24/48 |
| Clean polynomial | 16/16 | 16/16 | 16/16 | 16/16 |
| Trig/hyperbolic/exponential | 0/96 | 0/96 | 0/96 | **88/96** |
| Rational | 0/48 | 0/48 | 0/48 | **18/48** |
| All clean | 16/64 | 16/64 | 16/64 | **64/64** |
| All IID | 3/64 | 13/64 | 16/64 | **40/64** |
| All correlated | 3/64 | 1/64 | 15/64 | **26/64** |
| Wrong-support positive admissions | 24 | 22 | 87 | 24 |
| Designated negative admissions | 0/32 | 0/32 | 1/32 | 0/32 |
| Median fitting incl preprocessing/gate (ms) | 5.83 | 6.78 | 8.02 | **46.82** |

Seed-clustered paired bootstrap improvement vs multiscale overall +43.23 pp (95% interval +40.63 to +45.83 pp); correlated +17.19 pp (+9.38 to +25.00 pp); new-family only +73.61 pp (+69.44 to +77.78 pp). These CIs describe this fixed synthetic panel, not general discovery capability. Median total cost is **5.84× multiscale**, exceeding 2× promotion criterion. No default promotion. Candidate remains suboptimal for noisy polynomial/rational support (ambiguous cubic and rational-vs-tanh alternatives). Rational clean 16/16, noisy only 2/32. All 32 designated negatives refused (forced, flat, weakly excited, nonsmooth). Wrong structural positives remain admitted in some noisy runs; no guarantee of exact identifiability outside assessed observations.

## Rejected development variants
- First: 46/72, clean polynomial 3/6, 2/12 unsupported negatives admitted, 0.380s.
- Second: 38/72, polynomial clean 6/6 and 0/12 negatives, but all correlated positives refused due underestimated low-frequency noise.
- Final development: 51/72; clean 24/24; correlated 13/24; 0/12 negatives; 50.47ms median. Frozen before new seeds.
All receipts and first/revised source snapshots are in the evidence archive. Heldout panel was run once against frozen final source before test packaging. No tuning on locked outcomes.

## Replay
```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_openbasis.py --out fresh.json --start 20280301 --seeds 8
PYTHONPATH=src python -m pytest -q tests/test_raw_openbasis_discovery.py tests/test_raw_weak_discovery.py tests/test_raw_multiscale_discovery.py src/test_umsd_pde_discovery.py
```
34 scoped tests passed, including five new deterministic support/parameter, heldout-law-independence and pole/excitation tests. No hosted CI or full suite run. Real data, external unrestricted symbolic regression baselines, broader frequency interpolation, nonscalar dynamics, and global identifiability remain outstanding.
