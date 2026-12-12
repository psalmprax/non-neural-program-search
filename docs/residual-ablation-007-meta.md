# RESIDUAL-ABLATION-007 — exact budgeted meta-optimization of reasoning

Development extension of the shared global planner. No stage, production default or scientific verdict changes.

## Limitation addressed and exact model

The 006 shared planner was effective for related batches but not every individual target. Always invoking it spends unnecessary computation. The new portfolio includes separate fixed inverse, separate global, shared forward scan, shared global and separate adaptive multiplication. The four cap-stable modes can be represented by a table of deterministic completion costs for declared calibration scenarios. Adaptive multiplication depends on its remaining budget and is deliberately excluded from that threshold assumption; explicit (strategy, cap) outcome tables permit all five modes without a monotonicity assumption.

For scenario s, action j has a reserved cap b_j and either a complete result at cost c_sj <= b_j or no complete result. One dispatch costs one attempt. A failed action conservatively costs its entire cap; actual execution charges actual consumption. The comparator o_s is the cheapest single complete action in the declared table, without dispatch overhead. It is an offline clairvoyant comparator, not information available to execution. The objective is minimum worst additive regret relative to that comparator under a hard reservation budget. All modeled scenarios must complete. Only failure is observed before completion; schedules restart independent searches rather than retaining partial progress.

Let S be the remaining possible scenarios and B remaining reservation. For action j, let F_j be the scenarios in S not solved by that action. Its successful branch regret is max over s in S minus F_j of (1+c_sj-o_s). If F_j is nonempty the failure branch cost is 1+b_j+V(F_j,B-1-b_j). The Bellman recurrence takes the minimum over feasible actions of the maximum of these branches. Actions that cannot solve any remaining scenario cannot improve a deterministic restart policy; each productive action strictly reduces the remaining set. Induction proves exact minimax regret for this finite model. For cap-stable strategies it suffices to consider observed completion thresholds: between thresholds the success set and completion costs are unchanged while the failed-action reservation grows. Cap-sensitive actions require explicitly measured outcomes at each allowed cap. The planner supports up to 12 scenarios, 64 explicit actions and a separately bounded DP work count. It reports either OPTIMAL_FINITE_REGRET_MODEL, INFEASIBLE_MODEL_BUDGET or PLANNING_LIMIT, never a false optimum on truncation. The reservation funds every planned launch, including dispatch. Planning transitions and offline calibration are reported separately and are not globally optimized by this recurrence.

Execution sees the compiled schedule and observed target data, not scenario labels or target ASTs. It charges every launch and actual consumed attempts, enforces the aggregate cap, records fallbacks and returns no promoted partial hypotheses. A final cap-stable action can use the remaining budget without changing its modeled completion cost. This elastic-final mode eliminates unnecessary restarts on some cost underestimates; explicit cap-sensitive outcome tables require rigid execution. A successful scheduled path alone does not establish that an unknown scenario belongs to the cost model. Out-of-model failures can consume the available budget and prevent fallback. The optimality claim is for deterministic restart schedules under the conservative failure-charge model, not resumable computation, unknown-task performance or globally optimal physical CPU and memory.

## Local verification

Five regression tests passed locally using exact source blobs matching GitHub: meta engine 7343d44729a682ac174351105c2b2bdd6689bc85, tests 747db4f73b2ee8214430be80b36fcaf4658a1c62, benchmark acf463509b7bf5fc6d7f43c5005ed7dfaa99a8d1. Tests compare against independent exhaustive enumeration on 150 threshold-model matrices, each with a large and a randomized restricted budget, plus 100 explicit cap-sensitive action tables (400 comparisons). They also verify a nontrivial three-launch schedule, infeasibility and planning-limit statuses, real polynomial hypothesis parity, restricted execution caps and safe elastic expansion. One concrete model has optimum worst regret 6 with reservation 22; with reservation 20 optimum regret is 11, and reservation 17 is infeasible.

## Development evaluation

Seven predeclared workload classes (single and three-target batches at AST ceilings 7,9,11, plus a sparse batch). Each uses two development calibration tasks and one distinct evaluation workload. Evaluation costs are not supplied to the compiler, and oracle baselines are measured after execution. Some batch targets recur across different workloads; these are not independently frozen unseen mathematical families. All four cap-stable baselines and both meta modes return equal complete compatible hypothesis sets. The first rigid policy missed four completion thresholds and restarted. The elastic-final variant completed all seven workloads in a single launch and happened to select the cheapest of the four tested stable arms in every case. This is a local development observation, not an unknown-workload guarantee.

| Workload | Separate fixed | Separate global | Shared scan | Shared global | Rigid meta | Elastic meta |
|---|---:|---:|---:|---:|---:|---:|
| 7 / 1 | 951 | 1587 | 3845 | 1490 | 1774 | 952 |
| 7 / 3 | 2593 | 4233 | 3845 | 2020 | 2021 | 2021 |
| 9 / 1 | 5627 | 7599 | 19665 | 6723 | 10636 | 5628 |
| 9 / 3 | 15641 | 20309 | 19665 | 7253 | 7254 | 7254 |
| 11 / 1 | 29663 | 40820 | 134861 | 35874 | 55789 | 29664 |
| 11 / 3 | 81911 | 107648 | 134861 | 38222 | 38223 | 38223 |
| sparse / 3 | 3040 | 4835 | 3845 | 2487 | 4564 | 2488 |
| total | 139426 | 187031 | 320587 | 94069 | 120261 | 86230 |

The retrospective four-arm oracle totals 86223 attempts. Elastic meta adds seven dispatches. Calibration across the seven classes costs 1,468,376 attempts, plus 52 DP action examinations. A one-cycle end-to-end total including those two distinct work counters and execution is 1,554,658, worse than every fixed baseline. Under the purely illustrative assumption of identical future savings and zero additional calibration, break-even would take 28 seven-workload cycles versus separate fixed, or 188 cycles versus shared global (best single fixed arm on this sample). Do not treat this arithmetic as a validated future saving. CPU time is recorded as a diagnostic only; no matched physical-cost claim is made. The counter units are static search attempts and DP action examinations, not interchangeable CPU cycles.

A separate cap-sensitive trial measures nine actions (fixed, shared global and adaptive at caps 2200,3200,4500) on two sparse calibration workloads. Calibration costs 41744 attempts plus 18 DP examinations. Exact finite model chooses shared global at cap 3200, worst modeled regret 1. Rigid execution on the excluded sparse evaluation workload completes in 2488 attempts including dispatch, compared with fixed inverse 3040. It does not show that the selected strategy is best at every possible cap or for independent workloads.

## Remaining research gates

- Calibration is costly; improve reusable, provenance-bound profiles and amortization, validate beyond this small public development sample.
- The model cannot infer an unknown workload's true cost before running it. Failure may consume less than cap; the objective conservatively charges the cap, not actual failure-specific costs. Resumable strategies, parallel execution, partial-progress feedback, first-fit ordering and lower-layer alternatives remain outside the certificate.
- The primary comparison covers four cap-stable arms, not a comprehensive five-arm independent benchmark; adaptive is covered through a separate explicit cap-sensitive trial.
- Introduce physical CPU/byte memory objectives, independent frozen workload validation, online uncertainty about cost profiles and safe out-of-distribution selection. No arbitrary-workload or universal optimality claim.
- Correlated noise, persistent verified scientific knowledge, autonomous representation invention, independent cross-domain transfer, APEDP-X boundary and OMLE-X 015 remain gated.

Reproduce: PYTHONPATH=src python scripts/bench_meta_residual_plan.py and python -m pytest src/test_meta_residual_plan.py -q. CI publishes meta-residual.json, verifies deterministic counts and calibration accounting. The local execution used exact extracted modules rather than the full installed repository; full integration CI remains necessary. Stage and production defaults unchanged.
