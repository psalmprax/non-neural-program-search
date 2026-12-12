# ODE-X error-correcting structural evidence — development 013

## Limitation disposition

Experiment 012 production CI #149 (https://github.com/psalmprax/non-neural-program-search/actions/runs/48934917401) passed five tests and 60 isolated sessions. Its results agree with the reference in ODE_X_KERNEL_EVIDENCE_012.md. The one-fault sensitivity mechanism avoided a wrong prediction but recovered only two of fifteen reserved cells at budget sixteen. The full no-repeat catalog had only one bit guaranteed across every one-fault response. The new interface admits repeated probes, each at the full declared cost, without granting new free observations. No changes to prior results, APEDP-X or Lean authority.

## Mathematical precheck and contract

Reuse the five truthful 012 public cases (ranks 3,2,1,4,0). All methods pay for all five exact entry measurements first. The source-only probe catalog is unchanged. For each distinct candidate completion, compute binary probe responses. For each target bit, compare against all candidates agreeing on exact entries but differing at that bit. A multiset of probes guarantees recovery of the bit against one arbitrary flipped response iff every such competing signature has Hamming distance at least three. Necessity follows from intersection of radius-one Hamming balls for distance <=2; sufficiency follows from disjoint balls for distance >=3. Repeating each probe three times multiplies its signature separation by three. Zero-distance pairs remain indistinguishable regardless of repetition.

An independent exhaustive schedule feasibility calculation found that six probe calls suffice to protect all ten identifiable bits of the five constructed truths (per-case bounds 2,3,2,0,3). These are oracle feasibility bounds, not implementable policies using the true matrix. The policy sees only exact initial/entry observations and response catalog. The reference precheck was executed before comparative evaluation; the regression checks it independently with scalar parity evaluation. No new blind evaluation is claimed. Global probes indirectly depend on reserved values, as in 012.

Each probe costs four units, including repeats. Entry acquisition costs five, so budgets are 17 and 29. At most one probe response is flipped; source and entry observations are exact. Persistent systematic sensor bias and multiple faults are outside scope. Enumerate fault positions -1 (none) and 0..slots-1, including positions after early stop. These are exhaustive bounded trajectories on each constructed truth, not independent samples or an empirical fault distribution.

## Strong controls and proposed heuristic

All arms use the identical robust version space: distinct matrices surviving at most one probe-response mismatch. A prediction is emitted only if every survivor agrees. The upper rank is the maximum across survivors, not a naive bound derived from unverified positives.

* no_repeat: exact optimization over fixed schedules with no repetition.
* triple: exact selection of fixed triple-repeated groups, conventional error-correcting design.
* fixed_exact: exact optimization over fixed multisets, including repeats.
* greedy: choose a query maximizing expected immediate robust coverage, then reducing target-disagreeing model pairs.
* adaptive_exact: exact finite decision-tree recursion maximizing expected terminal robust coverage, then minimizing expected calls.

The fixed and adaptive objectives use a uniform mathematical decision prior over distinct matrices and possible fault positions, including no fault. Not a calibrated scientific likelihood. A fixed multiset suffices for the stated objective because permuting its positions induces a bijection on fault-position labels and response transcripts. Exact adaptive planning can stop earlier. The robust decoder is not probabilistic: all compatible matrices are retained. The expected-count objective need not guarantee the same target bits for every fault position, so separately report intersection coverage, not just average counts. Logical planning cap 100,000, fail closed on exhaustion; actual worker caps 2 GiB virtual address space, 20 s CPU, 30 s wall timeout. Record process CPU including independent verification and executable RSS. No physical costs, energy or instrument authentication.

The independent checker enumerates all 65,536 matrices, checks the catalog and paid entries, replays raw responses with a scalar parity implementation, and independently computes rank via row-span cardinality. It validates prediction, survivor count, trace costs, schedule permissions, report binding and reserved evaluation contract. The checker verifies soundness within the fault envelope, not optimality of arbitrary submitted policies; a separate small exhaustive decision-tree regression checks the stated exact objective. No evaluation-triggered refit.

## Independent reference calculation

A separate JavaScript implementation enumerated exact entry-consistent matrices, probe signatures, every permitted schedule multiset and adaptive outcome branch. Results below include all 20 or 35 state/fault-position trajectories per arm respectively (five constructed states, repeated fault positions). Scenario cost includes all five entry calls on every trajectory. Guaranteed count is the number of the 15 reserved positions predicted on every allowed fault position for its particular generating case, not a population-wide guarantee.

| Probe slots | Policy | Clean matches /15 | Guaranteed matches /15 | Scenario matches | Total scenario cost |
|---:|---|---:|---:|---:|---:|
| 3 | No repeat | 4 | 1 | 20 | 292 |
| 3 | Triple | 8 | 8 | 32 | 292 |
| 3 | Fixed exact | 8 | 8 | 32 | 292 |
| 3 | Greedy | 6 | 6 | 28 | 324 |
| 3 | Adaptive exact | 8 | 7 | 32 | 260 |
| 6 | No repeat | 4 | 1 | 36 | 567 |
| 6 | Triple | 10 | 10 | 70 | 679 |
| 6 | Fixed exact | 10 | 10 | 70 | 679 |
| 6 | Greedy | 6 | 6 | 62 | 811 |
| 6 | Adaptive exact | 10 | 10 | 70 | 535 |

No mismatches observed under the one-fault envelope in the reference calculation. At six slots, adaptive exact saves 144/679=21.2% synthetic measurement cost compared with fixed triple at identical scenario and guaranteed coverage. At three slots it has the same average count as triple but protects one fewer specific reserved bit across all faults. This explicitly rules out treating the two objectives as interchangeable. The greedy policy is weaker on the selected cases; no novel ODE-X policy superiority. These are independent reference results pending production CI, not verified Python timings.

## Decision and residual blockers

The previous no-repeat redundancy limitation is addressed for ten identifiable bits of these public cases, subject to production validation. The five zero-distance bits are provably unidentifiable through this repeated catalog; no planner optimization can repair them. Use triple repetition as the simple fixed control and exact adaptive planning as a strong cost control. At tight budgets distinguish guaranteed-bit identity from expected coverage. Do not privilege the greedy policy. Repetition only addresses transient bounded errors, not independent evidence provenance, systematic measurement bias or arbitrary noisy systems. The remaining zero-distance obstruction requires a different measurement interface (or justified external structural evidence). Independent scientific families, authenticated instrumentation, actual physical measurement costs and energy, unrestricted mathematical invention and originality remain open. No stage 3–7 advancement.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_robust_evidence.py' -v
python -m scientia_x.axiom_robust_evidence_benchmark
```
