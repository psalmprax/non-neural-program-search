# RESIDUAL-ABLATION-015C3A — acquisition economics and useful-work learning

## Prior validation gate

015C2 head 3862c0b7396987d75a0ef79c69cf7385e4d7978a passed Core #566 and Geometric/residual #101, including all four reasoning jobs. The actual validate log (job 150766177686) reproduced the physical-profile benchmark. All four decisions were OVERLAPPING_OR_INSUFFICIENT_EVIDENCE, compact fallback.

| Ceiling/grid | Six calibration trials CPU (us) | Subsequent selected run CPU (us) |
|---|---:|---:|
|7 dense|610345|100235|
|7 collision|528839|87253|
|9 sparse|598342|99100|
|11 sparse|1370684|227965|
|total|3108210|514553|

These are actual CI log measurements, not matched isolated estimates of future strategy savings. Calibration alone consumed about 6.04 times the CPU of the four selected runs. No physical winner was established on any of the four tasks. A timing advantage was not a CI acceptance condition.

## Limitation addressed and scope

015C2 records actual physical observations, but it does not determine whether separate calibration is worth its acquisition cost. This phase implements two complementary tools in acquisition.py: a declared finite-horizon cost model and an actual profile-based required-solve path with an advisory amortization screen. The exact model is not silently fitted to noisy timings or used as a physical optimality certificate. No automatic extra calibration is performed.

### Exact finite deterministic model

The caller specifies up to 12 scenarios (ordinary cost, compact cost, positive integer prior weight), one unknown scenario fixed throughout a horizon of 1–128 required identical jobs. Costs are positive exact integers; both arms complete an equivalent job and reveal their exact action cost, without failure or censoring. Weights define an explicit discrete prior, not an empirically calibrated posterior. For a surviving scenario subset S and h required jobs, let W(S) be the sum of weights and S_(a,v) the subset in which arm a has observed cost v. Define the unnormalized weighted cost recurrence

V(S,0)=0
V(S,h)=min_a [sum_(i in S) w_i*c_(i,a) + sum_v V(S_(a,v),h-1)].

The recurrence enumerates both first actions and conditions future decisions on the resulting observation. It is exact by finite-horizon induction, using integers and rational ratios. On equal cost it prefers compact. The returned first action, conditional branches, fixed-arm comparators, perfect-information lower bound and expected learning value are conditional on the declared model. The number of evaluated states is capped; exhausted computation returns PLANNING_LIMIT without an action. condition() accepts exact model observations only and returns MODEL_MISMATCH when none of the declared scenarios agrees. No automatic inference or extrapolation occurs.

The same model can compare one additional standalone calibration of either arm, with a nonnegative overhead, followed by h required jobs. If calibration costs the same as a useful execution and returns the same observation, performing that action as the first required job provides the same information and satisfies one obligation. The optimal remaining h-1 jobs cannot cost more than h jobs under the same conditional model, since all costs are positive. Therefore the standalone extra calibration is weakly dominated by the useful first action. This conclusion requires equal observation and result usefulness and an identical action cost; it does not apply to cheap proxy experiments, information unavailable during useful runs, risk-sensitive constraints, differing workloads, or extra observations. The model's planning overhead is counted in states but is not included in its expected action-cost objective; physical savings are not established.

Example: scenarios (ordinary=1,compact=10,weight=1) and (ordinary=20,compact=10,weight=3). One required job selects compact (expected cost 10). Five required jobs select ordinary first, with optimal expected total 46.25, best fixed strategy 50, perfect-information cost 38.75. An extra ordinary calibration followed by five required jobs costs 54 even before acquisition overhead. This is a declared synthetic model, not measured CPU.

### Actual profile economics

The advisory screen compares a caller-declared prospective acquisition cost K in the same units as the selected profile objective and a declared number H of future solves. Given observed ordinary range [o_min,o_max] and compact range [c_min,c_max], an optimistic saving from switching away from compact within those ranges is max(0,c_max-o_min), while the conservative positive saving is max(0,c_min-o_max). The earliest strictly positive net-saving horizon is floor(K/saving)+1 when saving is positive. If even H times the optimistic saving does not exceed K, no positive net saving exists within this descriptive range model. If the ranges overlap, no guaranteed positive saving is inferred. Insufficient, failed, pending or blocked evidence is explicitly labeled. These are sensitivity calculations under observed extrema, not prediction bounds, confidence intervals, future stationarity assumptions or permission to launch an experiment. The screen does not try to estimate unobserved trial costs or authorize calibration.

For the previously documented 015C2 local calibration (301685 us CPU, ordinary range 45094–59699 us, compact range 43129–60677 us), using that historical cost as a hypothetical acquisition expense gives a most favorable observed-range saving of 15583 us per solve and earliest strict break-even at 20 solves. No conservative break-even exists because ranges overlap. Ten future solves cannot recover that cost within the illustrative range model. This is a sensitivity illustration, not a conclusion that any real workload breaks even after 20 runs.

solve_required() reads the existing exact-scoped physical profile decision, attaches the economic screen, and calls the existing budgeted store.trial once for the required job. A scope mismatch fails closed. It does not execute extra trials or override a mathematical quarantine, and the same prior resource and trial-count limits remain enforced. The finite-model action is advisory and not automatically dispatched using actual measurements. Required solves accumulate real cost observations for the dispatched arm. A cold fallback can repeatedly use only compact and fail to gather alternative-arm evidence; acquisition of cheaper proxy measurements, exploration through necessary solves based on calibrated uncertain forecasts, and drift-aware empirical learning remain open.

## Actual local validation

The exact committed acquisition.py blob b0a42111545a490e81e9f0da12c22daa0cf65a8f was executed locally. An independently implemented recursive Fraction-valued policy-tree oracle agreed with the compiler on 300 randomly seeded finite models (one to five scenarios, one to four jobs). All expected costs lay between the perfect-information lower bound and the best fixed strategy, standalone calibration cost was never below the optimized useful-job policy, and exact branch conditioning agreed. 400 observed-range amortization controls checked overlap and strict positive break-even arithmetic. Planning cap and horizon-dependent exploration controls passed.

The actual required-solve integration was also exercised using the same independent polynomial grammar adapter and exact previously committed physical profile, metered, physical, budgeted and persistent engines. Three fresh metered required searches completed with 1072 charged mathematical actions each and identical canonical hypothesis signatures. The measured worker CPU receipts were 49960, 73291 and 65335 us, totaling 188586 us. Exactly three ledger trials were recorded; none was a separate calibration. This demonstrates avoiding extra launches, not improved mathematical computation or a physical winner. No full installed-repository integration was locally executed. The repository-native test file includes complete-set comparison with shared scan, trial-count exhaustion, capped model planning, and the independent oracle; it is now wired into CI. Latest CI at this new revision remains unverified.

## Next gates

This is bounded acquisition-cost reasoning, not full physical-resource-aware meta-optimization. No statistically calibrated stochastic cost model, empirical cross-workload transfer, real exploration-policy speedup, cheaper informative proxy experiment selection or drift detection has been established. The exact finite model assumes fixed repeatable costs and complete results and must not be used as if variable physical timings satisfied those assumptions. Integrate explicit acquisition of comparable evidence under measured uncertainty, resume-aware profiles, unified earlier portfolio engines, delta checkpoints and whole-system physical budget controls. Preserve independent frozen evaluation and negative evidence. Scientific uncertainty, verified operation invention, autonomous representation invention, APEDP-X boundary and OMLE-X 015 remain gated. Stage and production defaults unchanged.

Reproduce: python -m pytest src/test_acquisition.py -q.


## Deferred extension: SEMANTIA-X

Owner sequencing decision (12 December 2026): [SEMANTIA-X](semantia-x-roadmap.md), the proposed non-neural semantic understanding and evidence-grounded world-knowledge subsystem, is `PLANNED` / deferred. All SEM-01–SEM-12 milestones remain unimplemented. Finish and review the existing NNPS / SCIENTIA-X / AXIOM-X² programme and its declared validation gates first; the next active increment remains RESIDUAL-ABLATION-015C3B. Do not start semantic implementation without an explicit owner release of the sequencing gate. This addition changes no existing acceptance criteria, verifier contracts, production defaults or prior research status.
