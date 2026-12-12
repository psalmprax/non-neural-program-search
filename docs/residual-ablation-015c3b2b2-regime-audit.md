# RESIDUAL-ABLATION-015C3B2B2 — controlled computational regime comparison and recalibration review

## Prior gate and objective

Predecessor 442851d006a113238dbd8b51ebd91abd6020a903 passed Core #574 and Geometric/residual #109. This increment investigates a specific source of execution variation with a paired controlled intervention, rather than identifying a drift cause from a deadline alarm alone. Adds a conservative fresh-scope recalibration review, not automatic adaptation. SEMANTIA-X remains deferred.

## Bounded paired comparison

Freeze the exact physical profile scope, arm, loss cap, number of pairs (1–16), seed, intervention name, significance level and within-pair order before launching trials. Order bit zero is control then intervention, one is reversed. A dedicated contiguous ledger must contain exactly two slots per pair, one per condition. A pending or absent slot abstains; failed terminal actions incur the full capped wall loss and are not omitted. Complete actions contribute min(measured worker wall microseconds, cap). This is a declared bounded loss, not an imputed uncensored runtime or total system cost. The plan and normalized full receipt stream are digest-bound. Trusted store quarantine takes precedence. The ledger does not independently attest treatment application, assignment randomness or absence of carryover.

For paired differences d_i = intervention loss minus control loss, compute the exact one-sided sign-flip reference probability: number of sign vectors with sum(s_i*d_i) >= observed sum(d_i), divided by 2^n. Under the sharp null of no treatment effect, independent fair within-pair assignment and no interference/carryover, the randomization distribution supplies a valid test; ties are included. A reproducible fixed pseudorandom order is used in this development experiment, not evidence of truly independent random assignment or a preregistered confirmatory study. The reported p-value is conditional on the design assumptions; no statistical generalization to natural drift, other workloads, or causes is established. The bounded loss cap is fixed at 500,000 us; in the recorded local run no result reached it. No positive difference or p-value threshold is required to pass CI.

## Recalibration review

The advisory review recomputes the original comparison, refuses reuse of its scope, rebuilds the candidate empirical forecast and baseline audit from the supplied candidate ledger, checks their digests, and replays the candidate monitor. Both arms must have finite CPU bounds within the candidate deadline, baseline status IID_BASELINE_SUPPORTED, a nonempty subsequent monitoring stream and no alarm/pending/cap status. Even then the output is CANDIDATE_EVIDENCE_READY_FOR_REVIEW with promote=False. Otherwise it abstains. The inputs are trusted checked ledger records; a fresh scope alone does not prove a genuinely subsequent independent experiment. A new epoch, settings, split, deadline, risk and multiplicity budget must be fixed in advance and independently reviewed. The CPU forecast is not a wall-contention effect estimator. This is not a global false-alarm guarantee, authenticated source identity, or an activation mechanism. No real candidate baseline was established in this increment; positive and negative recalibration controls are synthetic.

## Actual local experiment

The benchmark pins the supervisor and inherited workers to a single available logical CPU, with affinity restored at exit. A separate bounded busy helper shares that CPU during each treated trial. It has a 12-second self-termination limit, readiness handshake, check that it has not exited before the trial ends, and kill/reap cleanup; helper CPU/wall are recorded separately and excluded from the worker ledger. There is one helper at a time; it is not subject to the worker's metered budget. Parent preparation, affinity changes, and other system costs are not measured comprehensively. The fixed pseudorandom pair order is 12 pairs, seed 153221; one compact seven-node sparse polynomial workload. Both conditions have identical workload, catalog, engine and declared resource envelope. External load and system scheduling may still vary.

Local standalone pytest: 4/4 groups passed in 0.09 seconds; 81 magnitude configurations times 16 sign assignments = 1,296 exact randomization reference cases, checking three alpha levels, with null ties, reversed effect, incomplete/censored data, scope/digest validation and synthetic recalibration controls (six versus 42 baseline successes). The actual local benchmark used the existing independent polynomial grammar adapter and exact preceding persistent/budgeted/physical/metered/profile engines; local catalog and worker entry point were substituted, and complete canonical sets checked against independent enumeration. Full installed-repository validation is pending CI.

The first attempted benchmark hit a select.select argument error before the first treated trial; fixed and reran. The initial corrected run completed all 24 mathematical searches, all 12 paired differences positive (mean 45,557.5 us). Added the helper liveness check and reran the full predetermined experiment, not adjusting the cap, order or statistical criterion. Final run: all 24 complete and match the reference, no non-completions.

| Metric | Control (12) | Same-core contention (12) |
|---|---:|---:|
| Mean measured worker wall / bounded loss (us) | 50,429.75 | 98,612.25 |
| Mean measured worker CPU (us) | 45,485.83 | 47,173.33 |

All 12 final paired wall differences were positive, mean 48,182.5 us (95.54% increase relative to control mean). Exact sign-flip reference p=1/4096. Total worker CPU 1,111,910 us, worker wall 1,788,504 us, separate helper CPU 804,275 us and elapsed 1,460,409 us. These measured development outcomes show sensitivity to an intentionally applied contention intervention; the CPU mean moved much less than wall. They do not prove a universal CPU-contention effect, identify the cause of an uncontrolled slowdown, establish reliable predictive calibration, or show physical speedup. Preserve both local completed runs and disclose that the initial readiness bug was repaired.

Local exact blobs: regime_audit.py 76b7e545f52be22e924d2950a9122d9c58e6b539; test_regime_audit.py c189bcb731ac3cd75a178083e5c369a1126eca47; bench_regime_audit.py cfb6d1bd39ae4405f1f7fa42f40043cf6769b696. CI independently reconstructs assignments, paired loss, sign-flip tail, all observations, signatures and helper accounting. No performance threshold required. Existing production defaults and stage remain unchanged.

## Next gate and limitations

Need independent frozen randomized interventions across distinct workloads/environments, credible assignment/no-interference evidence, direct real recalibration with an adequate fresh baseline, multiplicity across repeated analyses, actual uncensored-time partial identification or trustworthy exposure, real inexpensive informative diagnostic proxies and calibrated risk-aware policy integration. The present comparison measures a wall effect and does not resolve latent CPU timing models. Generalization, autonomous regime identification, whole-system resource constraints, delta checkpoints, unified computational portfolio and foundational mathematical/scientific discovery remain open. No automatic adaptation or SEMANTIA-X activation.

Reproduce: PYTHONPATH=src python -m pytest src/test_regime_audit.py -q; PYTHONPATH=src python scripts/bench_regime_audit.py (Linux affinity and wait4/waitid required).
