# ODE-X amortization experiment 003 — public development protocol

This is an additional test of Phase 2.5E; it preserves experiments 001 and 002. It is not a blind, independently preregistered or scientifically certified study. Stage 3–7 remain gated.

## Hypothesis and falsifier

An acquired representation should reduce total computational cost over future problem streams, even against conventional reuse of exact design factorizations. A speed advantage over an uncached solver is not sufficient. For every matched seed/round/prefix, compute the obstruction arm's acquisition-inclusive CPU divided by the fastest of the five controls. The development threshold is a median ratio <= 0.80 with identical per-task evaluation outcomes across arms and no training mismatches. Require the threshold at prefix 64 in both regimes before treating this experiment as a positive development result. The threshold is chosen here before enabling the benchmark CI; no statistical significance or scientific advancement follows from a pass.

## Methods and fixed test design

Six arms: direct exact quadratic fit; incremental exact fit; cached full quadratic fit; cached fixed sparse basis with full fallback; cached successful-expression acquisition with full fallback; cached obstruction acquisition with full fallback. The last three use the same sparse capacity and fallback rules. The two learning arms receive the same six public source datasets from experiment 002; learn once and freeze the library. Source duplication is checked by canonical content digest, not claimed independent provenance.

The reusable exact factorization stores the row transform E such that E*A is reduced row echelon form of the feature design A. Each new RHS b uses E*b. Zero rows detect inconsistent equations; rank deficiency abstains; only full column rank gives a unique coefficient vector in that basis. Rational row weights are compiled into integer dot products with common denominators. Cache entries depend only on canonical input coordinates and basis IDs, never y. All cached arms have the same sixteen-entry LRU capacity, start cold per session and incur construction/eviction cost. Input ordering does not affect the cache key.

Three fixed public seeds (101, 307, 911), three timing rounds, two design regimes, 64 target tasks per stream. The repeated regime shares input designs across tasks; the changing regime shifts coordinates on every task. Eight repeating task classes: two acquired-product cases, mixed products, unrelated square, affine, cubic alias, rank-deficient, inconsistent redundant row. Coefficients and intercepts are seed-generated. Public evaluation points are disjoint from training. Every block includes five predictable cases, one out-of-grammar alias that must remain a mismatch, and two abstention controls. Prefixes 8, 16, 32, 64. Total 6,912 task records (six arms x three seeds x three rounds x two regimes x 64). Timing rounds are repeated measures, not independent samples.

CPU and wall prefixes include acquisition, memory serialization/reload/replay, factorization, search, separate exact expression evaluation, record hashes and earlier prefix bookkeeping. Raw records and all prefix observations are retained. Source generation, common task validation, interpreter startup and final report aggregation excluded. No energy or isolated peak RSS. Work counters are bounded logical charges, not matched CPU instructions. The cache uses exact input-coordinate keys, not canonicalization under translation or scaling. Sparse-fit uniqueness is basis-local, not full-language uniqueness; evaluation is finite and cannot certify scientific truth. No APEDP-X governance changes.

## Limits and decision

The source library and task families are deliberately public and closely related. A negative result is retained; no fixture retuning to rescue it. If the threshold fails, investigate whether the mechanism contributes anything beyond conventional sparse fitting/caching; do not advance stages on that basis. A separate externally frozen evaluation needs stronger native baselines, translated-design reuse, genuinely different representations, independent provenance, resource isolation, and family-level uncertainty estimates. Repeated timing rounds do not justify inferential confidence intervals; this protocol reports descriptive paired medians only.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_amortization.py' -v
python -m scientia_x.axiom_amortization_benchmark
```

## Measured result (2026-12-12)
Implementation commit 14a077d0334bfc1bb8f72c05b19f392755262ac2; native CI #65 https://github.com/psalmprax/non-neural-program-search/actions/runs/48926366489 passed all six new test methods and benchmark. All paired outcomes matched. Median ODE-X CPU ratios to fastest control, from actual job log:

| Prefix | Repeated design | Changing design |
|---|---:|---:|
| 8 | 2.1623 | 2.9968 |
| 16 | 1.5803 | 2.6059 |
| 32 | 1.2529 | 2.4072 |
| 64 | 0.9942 | 2.3001 |

All eight gates failed the predeclared <=0.80 threshold. This is negative evidence, not a superiority claim. The cached learned arms inherit the same two features. Preserve this result and investigate structural representations rather than retuning these fixtures. Stage 3–7 remain gated.
