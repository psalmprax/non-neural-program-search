# Experiment protocol: SCIENTIA-X-CONT-001

**Protocol ID:** `SCIENTIA-X-CONT-001`  
**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

Can SCIENTIA-X represent correlated uncertainty over continuous Gaussian measurement parameters, update those parameters from exact and interval-censored observations, score continuous experiments, and replay the joint hypothesis/parameter state from an append-only ledger?

## Model and parameter uncertainty

Each hypothesis-conditional measurement likelihood is a univariate Gaussian parameterised by its mean \(\mu\) and log standard deviation \(\log \sigma\). A weighted particle approximation represents the joint distribution of \((\mu,\log\sigma)\), including non-zero covariance between the two parameters.

The initial particles are sampled from a bivariate normal with protocol-specified mean vector, covariance matrix, particle count, and seed. Each exact observation reweights particles by the Gaussian density. An interval-censored observation reweights them by the Gaussian probability mass of the reported interval. The hypothesis posterior is updated using the corresponding hypothesis-specific posterior-predictive density or interval probability.

Particle updates use importance reweighting without rejuvenation. Effective sample size is reported. This implementation is an approximate sequential Monte Carlo representation, not a conjugate posterior and not a general-purpose censored regression engine.

## Observation reporting

The synthetic task has two hypotheses with different mean responses and correlated mean/noise uncertainty. It compares two reporting designs:

- An uncensored instrument that reports every finite scalar observation exactly.
- A detection-limited instrument that reports exact values only within \([-0.4,0.4]\), otherwise reporting a left- or right-censored interval.

The evaluator's latent values are simulated from the generating hypothesis and its parameter particles. A proposer or hypothesis process receives only the resulting exact/censored report.

## Predictive experiment scoring

Continuous expected information gain is estimated by prior-predictive Monte Carlo. For each draw, the benchmark samples a hypothesis, samples that hypothesis's likelihood parameters, simulates a latent measurement, applies the instrument reporting limits, and computes the posterior over hypotheses using the particle-integrated predictive density or interval mass.

The reported Monte Carlo standard error and the \(EIG - 1.645 \times SE\) lower adjustment quantify simulation error only. They are not posterior credible bounds, frequentist guarantees, or robustness bounds against model misspecification.

## Frozen parameters

- Seed: `20261208`
- Particle count per hypothesis likelihood: `256`
- Predictive experiment-scoring draws: `1,024`
- Hypothesis prior: `P(H_LOW)=P(H_HIGH)=0.5`
- Parameterisation: `(Gaussian mean, log standard deviation)`
- Censoring limits: `[-0.4, 0.4]`
- Particle update: importance reweighting without rejuvenation
- Ledger model: a registration event followed by hash-chained observation events

## Acceptance criteria

The software acceptance gate passes only when:

1. Both initial joint parameter particle clouds have non-zero empirical mean/log-noise correlation.
2. All continuous EIG estimates and Monte Carlo standard errors are finite.
3. The detection-limited experiment produces both exact and censored reports in the Monte Carlo simulation.
4. An exact measurement creates a persistent continuous-observation event.
5. A right-censored measurement creates a right-interval event with bounds \((0.4,+\infty)\).
6. The hypothesis posterior remains normalised.

Separate tests verify parameter-particle reweighting, left/right/finite interval censoring, tail-stable interval probabilities, strict JSON serialization, deterministic score ordering, duplicate-observation idempotency, stale-writer rejection, and exact replay of posterior and likelihood-parameter state after reopening the SQLite ledger.

This acceptance gate is a software correctness test. It does not establish scientific calibration or discovery performance.

## Reproduction

```bash
python scripts/run_scientia_x_continuous_benchmark.py \\
  --output results/scientia_x_continuous_001.json
```

Implementation: `src/scientia_x/continuous.py`. Tests:
`src/test_scientia_x_continuous.py`.
