# SCIENTIA-X correlated-noise raw-discovery increment

Exact PR #58 base: `c3739dfb82b1632104a1eb3383f574036001a9ae`. Optional module only; existing default and PR #58 candidate remain unchanged. The new implementation pools compact moment windows on two temporal scales and exhaustively considers subsets of the declared four/six term library. It scores supports using only independent training trajectory folds, fixed sparsity penalty, sign stability and conditioning. It invokes the existing unmodified strict PR #58 residual/forward-rollout gate. No coefficient or term choice from fourth or fifth trajectory.

## Preregistered development and locked holdout

Both development modes scored 44/48; both recovered 14/16 correlated cases vs 0/16 weak incumbent, both had zero wrong-support admissions and zero null admissions. Local selected by predeclared lower runtime tie-break. Spectral mode was not promoted and its trial record remains included. Development is never pooled into locked holdout.

| Exact same fresh raw traces, 12 seeds | Strong | PR #58 weak-gated | New local |
|---|---:|---:|---:|
| Clean success | 45/48 | 42/48 | **47/48** |
| IID success | 1/48 | 21/48 | **46/48** |
| Correlated heteroscedastic success | 1/48 | 2/48 | **40/48** |
| Total success | 47/144 | 65/144 | **133/144** |
| Incorrect-support positive admissions | 33 | 35 | **2** |
| Designated negative admissions | 0/36 | 0/36 | 0/36 |
| Median fitting + preprocessing + validation | 16.08 ms | 18.78 ms | 20.19 ms |

Success = admitted correct support, <15% coefficient error, <15% unseen-initial-condition normalized rollout error. Correlated gain over PR #58 = 38/48 = +79.17 percentage points; seed-clustered paired 95% bootstrap interval +66.67 to +89.58 pp. Runtime 1.255× strong; all predeclared fresh gate criteria pass. Candidate uses more search fits (at most 63 supports × 3 folds + 1 final fit) than STLSQ, but actual measured inclusive median cost is reported, not equated search-count budgets.

Remaining eleven local misses: three ill-conditioned logistic cases (same initial seed across noise panels), two accepted spurious constant terms in logistic, six strict validation rollout refusals (including two near-exact advection coefficients and two near-exact logistic coefficients under correlated noisy validation). Refusals retained; no relaxed gate. The correct-support rate is not a hardware or general scientific proof.

## Supplemental out-of-distribution falsification panel
No fitting algorithm changes. Six new operator support and coefficient combinations (affine decay, cubic decay, bistability, pure diffusion, advection-reaction, cubic reaction-diffusion) with different spatial initialization and a forced nonautonomous negative. Six new seeds; same positive and negative rules and independent holdout.

| OOD panel | Strong | PR #58 weak-gated | New local |
|---|---:|---:|---:|
| Clean success | 33/36 | 31/36 | **36/36** |
| IID success | 1/36 | 14/36 | **33/36** |
| Correlated success | 0/36 | 0/36 | **23/36** |
| Total success | 34/108 | 45/108 | **92/108** |
| Incorrect-support positive admissions | 29 | 14 | **0** |
| Designated negative admissions | 0/18 | 0/18 | 0/18 |
| Median inclusive runtime | 12.73 ms | 18.89 ms | 16.96 ms |

Correlation gain seed-clustered 95% CI +50.00 to +77.78 pp; cost ratio to strong 1.332×. OOD panel is still synthetic with the admitted fixed polynomial/reaction/periodic derivative library, not an external no-prior physical dataset. There is no claim of worldwide novelty, arbitrary PDE discovery or universal robustness. Generalization to irregular spatial/temporal samples, out-of-library physical laws, severe/multimodal noise and real experimental data is unresolved. Preserve both prior defaults.

## Reproduction
```sh
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_multiscale_discovery.py --out development.json --start 20270701 --seeds 4 --mode local spectral
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_multiscale_discovery.py --out fresh.json --start 20270901 --seeds 12 --mode local
OPENBLAS_NUM_THREADS=1 PYTHONPATH=src python scripts/bench_raw_multiscale_ood.py --out ood.json
PYTHONPATH=src python -m pytest -q tests/test_raw_multiscale_discovery.py tests/test_raw_weak_discovery.py src/test_umsd_pde_discovery.py
```
29 scoped tests passed including seven new tests and untouched PR #58 and original discovery tests. Global suite and hosted CI not rerun. No GitHub push/merge from isolated experiment. Full trial receipts retained with failed hypotheses and strict gate refusal statuses.
