# RESIDUAL-ABLATION-015C3B2B3A — acquisition-efficient scheduling diagnostics (development)

## Prior gate

Repair predecessor 11622e704a6a61f24573ebf611f9ae4343f86373 passed Core #576 and Geometric/residual #111. The latter independently reproduced paired contention control 78,928.83 us and treated 154,399.33 us, reference p=1/4096. Existing research limitations are not erased by green CI. SEMANTIA-X remains deferred.

## Design

A fixed 150,000-iteration integer recurrence in the supervisor thread measures thread CPU and elapsed wall microseconds before the mathematical worker launches. The checksum 360220017 checks completion of the prescribed loop, not authenticity. A ratio of wall/CPU >= 1.5 is the predeclared binary diagnostic feature X. The subsequent complete worker's wall/CPU ratio >= 1.5 is the adverse target Y; terminal noncompletion is also adverse, irrespective of measured timing. Pending receipts invalidate the study rather than being filtered. These targets describe scheduling-related elapsed-time inflation or noncompletion, not a diagnosis of a specific cause or prediction of mathematical validity. The fixed loop is bounded in work, not by a physical watchdog. The timer pair measures only the probe interval; parent scheduling, Python call/return, verification, ledger and other costs are not comprehensively metered.

Train a Laplace-smoothed conditional Bernoulli predictor P(Y=1|X=x)=(1+number adverse in group)/(2+group count), with the pooled estimate as fallback for an unseen group. Compare with the same training data's pooled Bernoulli predictor. Freeze the model and training receipt/probe digest before the separate evaluation workload; evaluate exact Brier losses without refitting. All outcomes retained. Scope and trial id binding plus SHA-256 detect ordinary record changes in trusted inputs, not privileged forgery or temporal causality. No strategy is dispatched or skipped, and no new acquisition is automatically authorized. A cheaper proxy can be useful only if a later intervention yields benefits exceeding acquisition and planning costs; predictive usefulness alone cannot prove this.

## Physical development protocol

Two different seven-node two-variable polynomial workloads, same grammar and machine, one arm (compact), distinct exact profile scopes. Training sparse rows (0,0),(1,0),(0,1), targets (0,1,1) and (0,0,0); evaluation nine-point grid [-1,0,1]^2, targets x+y and x*y. Eight paired control/contention trials per workload, fixed pseudorandom order seeds 153231 and 153232, CPU affinity pinned and restored; same-core helper from the previous paired benchmark is ready before the probe and remains alive through the subsequent worker. Helper CPU and elapsed recorded separately; worker ledger excludes both helper and probe. Worker budget 10,000 mathematical actions, CPU 5 s, wall 10 s. Both workloads and threshold were defined before the local development run. This is a fixed split, NOT a preregistered independent unseen-family test. Deliberately persistent intervention across probe and worker gives an easy common-cause signal; real transient load or different hardware may invalidate it. Other plausible low-cost baselines (OS scheduler counters, prior measurements, more efficient probes) are not yet compared. No positive Brier or timing threshold required by CI.

## Actual local results

Exact new source tested: 3/3 pytest groups passed (0.05 s). Tests include threshold boundary, real loop checksum, terminal failure, pending and incorrect binding rejection, unseen-feature fallback and reversed predictive association (the probe loses to baseline). Actual benchmark executed 32 metered workers: 16 train and 16 evaluation, all complete, with independently enumerated polynomial reference signature agreement. Local run used the independent polynomial adapter and exact preceding persistent/budgeted/physical/metered/profile engines, substituting prepared catalog and worker entry point; no full installed repository run locally. Independent verifier ran on the saved local artifact and recomputed assignments, receipt/accounting, predictions and Brier scores.

| Metric | Training | Evaluation |
|---|---:|---:|
| Complete workers | 16 | 16 |
| Measured worker CPU (us) | 753113 | 776262 |
| Measured worker wall (us) | 1215693 | 1253660 |
| Measured diagnostic thread CPU (us) | 168579 | 174930 |
| Measured diagnostic wall (us) | 263359 | 287179 |
| Separate helper CPU (us) | 613697 | 651683 |
| Separate helper elapsed (us) | 1138820 | 1202428 |

Training groups: eight probe-negative (zero adverse), eight probe-positive (eight adverse); smoothed probabilities 0.1 and 0.9, baseline 0.5. Evaluation: eight adverse and eight probe-positive observations, Brier loss 0.01 versus pooled baseline 0.25 (96% relative reduction on this development split). All completed evaluation workers consumed 776262 us CPU; the probe consumed 174930 us CPU (22.53% of worker CPU), and 287179 us elapsed (22.91% of worker wall). Training acquisition (probe CPU 168579 us and worker CPU 753113 us) and helper costs are separate and not free. Sum of worker and probe CPU across both workloads is 1872884 us, plus helper CPU 1265380 us; these are measured components, not complete whole-system accounting. The acquisition expense has not been recovered: every evaluation worker still ran, so the diagnostic added cost. No net saving, calibrated probability, general environmental identification or real-world superiority claimed.

Local exact blobs: diagnostic_probe.py 7a449019a867eb5305dd96279a784195aaa124a2; test_diagnostic_probe.py 5458206aafdbcda9ff20037dc33d6d2943076e56; bench_diagnostic_probe.py 2252098cf7cadc6655cff52d7573b7f90fdfddcd; verify_diagnostic_probe.py cf4c4f93d85578849bc78006067bc69b5c529c88. CI reruns and verifies the benchmark, publishing raw receipts and separate acquisition measurements. Full repository-native CI remains outstanding at this revision.

## Next gate

015C3B2B3B: independently frozen workload families and environment regimes; physical negative controls (transient/stale proxy and non-contention slowdown), competitive cheaper scheduler-counter and prior-measurement baselines, adequate sample sizes and uncertainty assessment, cost of fitting/planning and measurement side effects. Then test a real beneficial bounded intervention against direct execution with identical correctness and total expenditure, rather than assuming better Brier means net saving. Need risk-aware policy integration, censoring/partial identification, independent recalibration, whole-system resource constraints, delta checkpoints, unified portfolio and original autonomous representation/scientific discovery gates. No default or stage changes. SEMANTIA-X remains deferred.

Reproduce: PYTHONPATH=src python -m pytest src/test_diagnostic_probe.py -q; PYTHONPATH=src python scripts/bench_diagnostic_probe.py > diagnostic-probe.json; python scripts/verify_diagnostic_probe.py diagnostic-probe.json.
