# RESIDUAL-ABLATION-015C3B1 — bounded stochastic experiment design

## Gate and scope

The implementation predecessor c5457fc5537fcc51e7f97f6d9d67b6e0ba673bbd passed Core #570 and Geometric/residual #105. The subsequent documentation-only SEMANTIA-X sequencing commit 1adf22f9e86b157a7e87c4f95eba2dcd040a9092 passed reasoning workflow #106. SEMANTIA-X remains deferred. This increment addresses the deterministic acquisition model's inability to model variable costs, failures and cheaper informative experiments. It is the first bounded part of 015C3B, not real physical calibration or the end of the existing programme.

## Model

A fixed unknown latent scenario has a declared discrete prior. For each of two useful solve arms and an optional proxy, a scenario specifies a finite distribution over observed integer cost and a completion flag (solve) or observation label (proxy). Outcomes are conditionally independent given the latent scenario. Observed outcomes update the exact posterior by Bayes' rule. A zero-support observation returns MODEL_MISMATCH. All costs and the declared nonnegative failure penalty are expressed in the same unit. The number of required requests is finite, and a failed request consumes its attempt without completing a job; the failure penalty is not a retry or a correctness guarantee.

With posterior b, remaining request attempts n, and remaining proxy allowance k, the Bellman recursion minimizes expected accumulated cost plus failure penalty. A solve transitions to (b',n-1,k), and a proxy to (b',n,k-1). Every transition decreases n+k, so exact finite recursion is well-founded. At n=0 the loss is zero. Each action's cost is integrated over its predictive distribution and the optimal conditional continuation. Fraction arithmetic and memoization avoid floating approximation; ties prefer fewer expected failed requests, then useful work, then compact. The action is optimal only within the declared model, conditional independence assumption, horizon, failure penalty and proxy allowance. The implementation returns exact expected loss, expected failures, no-proxy adaptive comparator, fixed-arm comparators, perfect-information lower bound, proxy option value and first-step posterior branches. No partially computed recommendation is returned on a planning cap. State and branch counts are model-work counters, not physical time/memory limits.

Because the optional proxy can be declined, its optimal value cannot be worse than the optimal no-proxy policy. A proxy may have positive net value if its information saves more expected loss than its own expense. Unlike equal-cost standalone calibration in 015C3A, it need not deliver a useful result or reveal the same information as the solve. No extra physical worker is launched by this module; the real required-solve path remains unchanged. This design does not assert a chance constraint, worst-case resource bound or guaranteed completed job count.

## Actual local validation

The exact standalone module was tested with pytest 4/4 groups passing (1.03 seconds in the recorded local run). An independently implemented recursive unnormalized joint-probability oracle checked the exact adaptive objective with and without a proxy on 200 seeded random models, including stochastic failures and overlapping observations. Additional tests checked exact posterior conditioning, mismatch, costly and uninformative proxies, explicit failure penalties, malformed input, and fail-closed state/branch caps.

A separate seeded model-conformance simulation generated 4,000 episodes per arm, three request attempts each, from the declared model, using the same scenario sequence but different outcome streams. The generative fixture has two latent scenarios, overlapping variable-cost outcomes, 10% failure probability for each useful action, failure penalty 15 cost units and a one-unit noisy proxy with 90% scenario-label accuracy. The planner did not receive the sampled scenario. The simulation includes the cost of the proxy in the loss.

| Policy | Exact expected loss per episode | Simulated mean loss | Failed attempts | Proxy calls |
|---|---:|---:|---:|---:|
| Adaptive, no proxy | 16.836 | 16.9825 | 1218 / 12000 | 0 |
| Adaptive, optional proxy | 13.9672 | 13.993 | 1199 / 12000 | 4000 |

The declared-model reduction is approximately 17.04%; the realized synthetic reduction is approximately 17.60%. Expected failed attempts per episode are 0.3 in both policies. The small observed failure-count difference is sampling variation, not a reliability gain. There are 8000 simulated episodes and 24000 attempted requests, not actual mathematical or physical worker runs. The exact model and the generative fixture are aligned by design; this is a model-conformance demonstration, not an independent external holdout, statistical confidence claim or runtime speedup. Negative controls ensure an expensive or uninformative proxy has zero option value.

Local Git blob identities: engine 5b2ad553404902413b77b92e117be4c98a9b3ee5, tests 11959681c2c88c033d2c2b8d58044335beead5a2, benchmark 8d76e5984a7187adba358bebd517d5285eeff8e7. Direct Git access failed DNS; the new module is standalone standard-library code and was tested directly with the new test file, not the full installed repository. The repository workflow reproduces the model test and synthetic benchmark; no full integration result is claimed until CI reports.

## Outstanding limitations and next gate

015C3B2 must fit and independently validate actual uncertain cost likelihoods from metered observations, including censoring, failures, environmental drift, model misspecification, and sufficiently large and independent calibration/evaluation splits. The proxy fixture is synthetic; a real cheaper informative probe and its actual acquisition, planning, verification and execution cost remain unproven. Need risk/completion constraints, variable physical budgets, validated cross-workload transfer, unified resume-aware portfolio, delta checkpoints, whole-system resource accounting, independent frozen validation, and the original scientific discovery/representation milestones. Do not silently use synthetic priors for actual physical strategy dispatch. Do not promote production defaults or move stage. SEMANTIA-X remains deferred until the existing programme is finished and explicitly released by the owner.

Reproduce: PYTHONPATH=src python -m pytest src/test_stochastic_acquisition.py -q; PYTHONPATH=src python scripts/bench_stochastic_acquisition.py.
