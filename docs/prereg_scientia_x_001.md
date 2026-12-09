# Experiment protocol: SCIENTIA-X-001

**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

**Protocol ID:** \`SCIENTIA-X-BENCH-001\`

## Question

Under the same synthetic scientific problem, observations, and cumulative experiment-cost budget, does selecting the next test by expected categorical information gain (EIG) identify the generating hypothesis more reliably and with less residual uncertainty than random selection, a fixed schedule, or a posterior predictive-mean residual-reduction proxy?

This experiment validates software-level experiment selection only. It cannot establish real scientific performance, likelihood calibration, causal identification, or novelty.

## Hypotheses

- **H1:** EIG has a higher mean posterior probability on the true generating hypothesis than each baseline.
- **H2:** EIG has lower mean posterior entropy than each baseline.
- **H3:** EIG does not obtain its gains by spending more than the common cost budget.
- **H4:** A mean-residual selector can miss information carried by distribution shape when hypotheses have the same conditional mean.

H1 and H2 are comparative hypotheses; they are not assumed to be true. If they fail, the EIG selector must be revised or its claimed advantage narrowed.

## Conditions and task construction

Four hypotheses have equal initial priors. Each trial samples one generating hypothesis uniformly, hidden from all selection policies. Candidate experiments are finite categorical measurements with explicit, normalized \(P(y\mid H,e)\) likelihoods. Actual synthetic observations are sampled from the likelihood for the generating hypothesis and are supplied to every policy only after the selected experiment is taken.

Two conditions are run:

1. **binary_only:** six noisy binary partition tests.
2. **distributional:** the same six tests plus two three-outcome tests. In the equal-mean test, all hypotheses have conditional numeric mean one, but have different categorical distributions. The conditional mean variance is exactly zero while categorical EIG is positive.

The second condition is a diagnostic stress case for a mean-only residual proxy. It is not intended to represent all experiment-design settings.

## Policies

- **EIG:** highest expected categorical information gain per unit declared cost, recomputed after every observation.
- **Random:** uniform random choice from currently affordable, unused tests.
- **Fixed:** predeclared experiment-ID order, skipping tests that do not fit the remaining budget.
- **Mean residual:** highest posterior variance of the conditional numeric outcome mean per cost. This is a transparent expected-mean residual proxy; it is not a full posterior-predictive or likelihood-based experimental-design method.

All policies use the same hypotheses, priors, experiment bank, cost budget, and ground-truth draw for each paired trial. No policy can inspect the true hypothesis. Experiments are not repeated within a trial.

## Fixed parameters

- Seed: \`20261208\`
- Trials per condition: 500
- Hypotheses: 4, with equal priors
- Cumulative cost budget per trial: 1.10 units
- Identification threshold: posterior probability at least 0.90 on the true top-ranked hypothesis
- No test result or posterior is used to modify these parameters.

Each policy has independent deterministic observation and selection RNG streams derived from the trial seed. The fixed schedule is the constant \`FIXED_SCHEDULE\` in the benchmark implementation.

## Outcomes and metrics

Primary:
- Mean posterior probability assigned to the true generating hypothesis.
- Mean posterior entropy in bits.

Secondary:
- Top-1 accuracy and Wilson 95% interval.
- Identification rate at posterior threshold 0.90.
- False-confidence rate: top-ranked hypothesis is wrong while its posterior is at least 0.90.
- Multiclass Brier score and log loss.
- Mean cost spent and mean number of experiments selected.
- Wilson 95% interval for top-1 accuracy.
- Approximate normal 95% intervals for mean posterior-on-truth, mean entropy, Brier score, log loss and cost.
- Paired per-trial EIG-minus-baseline differences for posterior-on-truth, entropy, top-1 correctness, false confidence, Brier score, log loss and cost. The paired comparisons use the same generating hypothesis per trial and independently seeded observation streams per policy.

The common budget is enforced inside each trial. Every policy must satisfy spent cost \(\leq 1.10\). Missing affordable tests terminate that trial rather than exceeding budget.

## Analysis and decision rules

The EIG advantage is supported only if its primary metrics improve over the relevant baseline with the corresponding uncertainty reported. Differences must be examined separately for binary-only and distributional conditions. A gain restricted to the equal-mean shape condition supports only the narrow claim that distribution-aware selection can exploit information missed by a conditional-mean proxy.

No policy is promoted based on top-1 accuracy alone. False confidence, log loss, posterior calibration, cost and uncertainty must be considered together. No result from this synthetic fixture is described as a scientific discovery or as evidence of superiority on real experiments.

## Reproduction

From the repository root:

\`\`\`bash
python scripts/run_scientia_x_benchmark.py --trials 500 --seed 20261208 --cost-budget 1.10 --output results/scientia_x_benchmark_001.json
\`\`\`

The benchmark implementation and its tests are in \`src/scientia_x/benchmark.py\` and \`src/test_scientia_x_benchmark.py\`. The output contains the protocol ID, parameters, condition summaries and interpretation of all policies.
