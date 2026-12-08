# Experiment protocol: SCIENTIA-X-003

**Protocol ID:** `SCIENTIA-X-BENCH-003`

**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

Does lower-quantile EIG-per-cost avoid ranking a high-variance likelihood model above a calibrated likelihood model when the posterior-mean likelihood hides the uncertainty?

## Fixed hypotheses and prior

Two hypotheses, H1 and H2, each have prior probability 0.5.

## Experiment candidates

Both candidates use two categorical outcomes, `yes` and `no`, and cost 0.5.

- **Fragile:** both hypothesis-conditional likelihood vectors have Dirichlet concentrations (0.5, 0.5). Their posterior predictive means are identical, so plug-in EIG is zero, while individual parameter draws can produce strongly discriminating likelihoods.
- **Calibrated:** H1 has concentrations (90, 10), and H2 has (10, 90). The posterior predictive means are strongly separated and the parameter uncertainty is much smaller.

## Fixed computation

- 2,048 posterior draws per candidate.
- Seed: 20261208.
- Conservative ranking quantile: 0.10.
- Candidate ranking: lower-quantile EIG divided by declared experiment cost, then posterior-mean EIG per cost, then experiment ID.

## Outcomes and acceptance

Report posterior-mean plug-in EIG, posterior mean EIG, standard deviation, 10th percentile, median and 90th percentile. Acceptance requires:
1. the calibrated candidate ranks first;
2. fragile plug-in EIG is zero within numerical tolerance;
3. fragile posterior-draw mean EIG exceeds 0.05 bits, exposing the parameter uncertainty that the plug-in model hides;
4. calibrated lower-quantile EIG per cost exceeds fragile lower-quantile EIG per cost.

This is a deterministic stress test of the uncertainty-accounting implementation. It does not show that the supplied Dirichlet concentrations are calibrated to real measurements, that Dirichlet assumptions fit a domain, or that a lower-quantile policy is minimax-optimal.

## Reproduction

```bash
python scripts/run_scientia_x_uncertainty_benchmark.py --output results/scientia_x_benchmark_003.json
```
