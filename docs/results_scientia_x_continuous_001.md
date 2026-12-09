# SCIENTIA-X-CONT-001: continuous and censored likelihood results

**Protocol:** `SCIENTIA-X-CONT-001`  
**Core Actions run:** [48109035622](https://github.com/psalmprax/non-neural-program-search/actions/runs/48109035622)  
**QPhase Actions run:** [48109035631](https://github.com/psalmprax/non-neural-program-search/actions/runs/48109035631)  
**Commit:** `a389da390729d92e098dffa836b52c959747cd90`  
**Date:** 8 December 2026  
**Artifact:** `scientia-x-continuous-benchmark-001`

## Software acceptance

**All six protocol-specified software acceptance checks passed.**

| Acceptance check | Result |
|---|---|
| Both likelihood particle clouds retain non-zero mean/log-noise correlation | PASS |
| Continuous EIG and Monte Carlo standard errors are finite | PASS |
| Censored observations are exercised by predictive simulation | PASS |
| Exact observation is processed and recorded | PASS |
| Right-censored observation is represented as \((0.4,+\infty)\) and processed | PASS |
| Hypothesis posterior remains normalised | PASS |

The empirical initial particle correlations were:

- \(H_{\mathrm{LOW}}\): \(+0.37093\)
- \(H_{\mathrm{HIGH}}\): \(-0.16944\)

The initial prior was \(P(H_{\mathrm{LOW}})=P(H_{\mathrm{HIGH}})=0.5\). Each hypothesis-conditional likelihood used 256 particles for the joint pair \((\mu,\log \sigma)\). The benchmark used 1,024 prior-predictive draws per experiment.

## Continuous experiment scores

| Reporting design | Cost | Estimated EIG (bits) | MC standard error | EIG per cost | MC lower adjustment per cost |
|---|---:|---:|---:|---:|---:|
| Detection-limited \([-0.4,0.4]\) | 0.7 | 0.48935 | 0.00642 | 0.69907 | 0.68397 |
| Uncensored | 1.0 | 0.49771 | 0.00849 | 0.49771 | 0.48374 |

For the detection-limited experiment, 209 reports were exact and 815 were censored. For the uncensored experiment, all 1,024 reports were exact.

Under this synthetic model and the protocol-specified cost values, the detection-limited design has the higher estimated information per cost, despite slightly lower total EIG. Its lower Monte Carlo-adjusted information per cost is also higher. This is a result of this fixture only; it is not evidence that censoring is generally beneficial. The lower adjustment is \(EIG - 1.645\times SE\), truncated at zero. It quantifies Monte Carlo simulation uncertainty only, not posterior uncertainty or robustness to model misspecification.

## Sequential observation demonstration

The benchmark then processed one exact observation \(0.15\) under the uncensored experiment and one right-censored report \((0.4,+\infty)\) under the detection-limited experiment.

After both observations, the hypothesis posterior was:

| Hypothesis | Posterior |
|---|---:|
| \(H_{\mathrm{HIGH}}\) | 0.94888 |
| \(H_{\mathrm{LOW}}\) | 0.05112 |

The final parameter effective sample sizes were:

| Experiment | \(H_{\mathrm{HIGH}}\) ESS | \(H_{\mathrm{LOW}}\) ESS |
|---|---:|---:|
| Detection-limited | 245.36 | 109.64 |
| Uncensored | 210.07 | 177.49 |

The final joint-state digest was `1a52ec364f16e0bccc73de38ed8775603cad9374f772355c9a970dec246de970`.

*Note added 9 December 2026.* This fingerprint belongs to the machine that ran
the CI job. It is taken over every number of the state at full precision, and
the C library's maths routines do not round the last bit the same way on every
machine. The same commit gives `62f1345804cf9c19…` on the machine used for the
check of 9 December and `cba959743e76bc65…` there when glibc is told not to
use its fused-multiply-add routines, while every figure reported above is
identical in all three. The fingerprint is therefore not a number to
reproduce elsewhere. `docs/check_242bc30.md` has the measurements, and
"Replaying continuous inference" in `docs/scientia-x.md` describes how ledgers
are replayed across machines since then.

The separate test suite also validates persistence/replay after reopening the SQLite ledger, duplicate-observation idempotency, changed-payload rejection for reused observation IDs, common-ledger interoperability, and stale-writer rejection. The benchmark result itself is a deterministic synthetic software fixture.

## Interpretation and limitations

This result demonstrates that the continuous scalar-Gaussian inference path can process exact and interval-censored data, retain a correlated particle approximation for mean and log-noise, compute Monte Carlo EIG scores, and record/replay the resulting state in the append-only evidence ledger.

It does **not** establish calibration on real scientific measurements, improved scientific discovery, or superiority over quadrature, conjugate, robust or other likelihood approaches.

Particle conditioning is importance reweighting without rejuvenation. Effective sample size can decline, and the current implementation does not repair particle degeneracy. The model also remains univariate Gaussian with uncertain mean and log standard deviation; it does not yet cover multivariate residual correlation, unknown covariance matrices, heavy-tailed likelihoods, time series or domain-specific observation mechanisms.

## Next experiments

1. Add and test particle rejuvenation methods against the current no-rejuvenation baseline; measure ESS, posterior approximation error and compute cost.
2. Compare particle inference with numerical quadrature and applicable conjugate models on independently generated exact/censored calibration tasks.
3. Extend the likelihood family only after the scalar model has reproducible calibration tests; then evaluate multivariate, heavy-tailed and domain-specific measurements.
4. Keep software acceptance separate from scientific-performance claims. Real-domain use requires preregistered datasets, frozen forward tests, independent evaluation and replication.
