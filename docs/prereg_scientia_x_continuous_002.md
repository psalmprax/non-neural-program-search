# Experiment protocol: SCIENTIA-X-CONT-002

**Protocol ID:** SCIENTIA-X-CONT-002  
**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

Can SCIENTIA-X reduce particle-weight degeneracy after a sequence of exact and interval-censored scalar-Gaussian observations by systematic resampling followed by Metropolis-Hastings moves that target the original prior multiplied by the entire observation likelihood history?

## Target distribution

For parameter vector \(\theta=(\mu,\log\sigma)\), the target is:

\[
\pi(\theta \mid y_{1:T}) \propto
\mathcal N_2(\theta;m_0,\Sigma_0)
\prod_{t=1}^{T} L(y_t\mid \theta),
\]

restricted to the implementation's finite safe log-standard-deviation interval. An exact measurement contributes its Gaussian density. An interval-censored measurement contributes the probability mass of the reported interval.

The implementation stores the initial bivariate-normal prior parameters and all conditioning measurements. It uses systematic resampling followed by symmetric Gaussian random-walk proposals with covariance equal to proposal_scale squared times prior_covariance. The Metropolis acceptance ratio evaluates the complete stored target. Proposals outside the supported log-sigma interval are rejected. No arbitrary jitter is applied.

The finite particle approximation remains approximate: resample–move can improve particle diversity but does not establish exact posterior accuracy or calibration.

## Frozen fixture

- Initial correlated particle prior mean: \((-0.8,\log(0.65))\)
- Initial covariance: \(((0.09,0.028),(0.028,0.12))\)
- Initial particle count: 512
- Particle seed: 20261209
- Exact measurements in order: \((0.25,0.35,0.30,0.45,0.40,0.20)\)
- Interval-censored measurement in order: \((-\infty,0.5]\)
- Rejuvenation seed: 9123
- Metropolis moves per particle: 8
- Proposal scale: 0.12
- Proposal covariance: proposal_scale squared times initial_prior_covariance

## Acceptance criteria

The software gate passes only when:
1. The entire exact/censored conditioning history is retained after rejuvenation.
2. The original prior mean and covariance are retained.
3. Identical seeds and configuration reproduce identical particles and weights.
4. The number of attempted moves equals particle_count times moves_per_particle, with at least one accepted move.
5. Resampling yields effective sample size equal to the particle count within numerical tolerance.
6. At least two distinct particles remain after the move phase.
7. Parameter moments are finite.
8. The rejuvenated belief serializes to strict JSON and round-trips exactly.

These criteria validate deterministic implementation contracts. In particular, ESS after resampling is a weight-uniformity property, not evidence that the posterior approximation is accurate. The benchmark reports acceptance rate and unique-particle count but does not declare a scientific-performance winner.

Separate archive tests verify that rejuvenation events bind their prior/posterior state digests, replay deterministically after ledger reopening, and reject stale writers even when unrelated event types are appended between a read and a write.

## Reproduction

\`\`\`bash
python scripts/run_scientia_x_continuous_rejuvenation_benchmark.py \\
  --output results/scientia_x_continuous_rejuvenation_002.json
\`\`\`

Implementation: src/scientia_x/continuous.py. Tests: src/test_scientia_x_continuous.py.
