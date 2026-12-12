# ODE-X global structural evidence — development 012

## Limitation disposition

011 proved that entry-only observations cannot identify any withheld bit of a true rank <=2 matrix if rank <=3 is allowed. It also exposed incorrect predictions when the true matrix has rank four. Do not repair by granting a free true-rank oracle. This experiment changes the measurement interface and admits *all* 4x4 binary matrices (ranks 0..4). It remains a bounded public simulated experiment, not an externally validated scientific law.

The new interface measures the predicate K_M(v) = 1 iff Mv=0 over GF(2). Each query evaluates four row parities; charge four synthetic units per probe, versus one unit for an entry. This is a declared operation-count surrogate, not a physical or monetary cost or a count of individual memory reads. Positive probes supply kernel vectors. The span of d independent positive witnesses has dimension d and proves rank(M)<=4-d **conditional on the probe semantics and truthfulness**. Negative probes rule out membership, not rank by themselves. Exact enumeration retains all matrices consistent with both positive and negative evidence. There is no initial rank ceiling or rank prior. The proof follows directly from rank-nullity; no novelty claim.

## Information boundary and precheck

The probe predicate depends on the full operator, including potentially reserved entries. Thus the reserved entries are never directly queried or passed to the planner, but they are NOT independent held-out evidence: global probes provide indirect information about them. Do not claim blind evaluation, independence, or a zero-information certificate. To prevent a trivial direct-answer oracle, allow only masks of weight >=2 touching at least two reserved terms, both outcomes initially feasible, and neither outcome of any single probe alone forces any reserved bit under the initial observations. This source-only catalog check is independently replayed. It is not a general information-theoretic privacy guarantee; combinations can identify reserved values, which is the purpose of this structural-inference experiment.

An independent public precheck selected three matrices of ranks 3, 2 and 1, each with eight initial entries, five available entry queries and three reserved entries. The three positive cases have respectively 2, 3 and 2 forced reserved entries after all permitted queries. Reuse masks for rank-four, zero and corrupted-probe controls. These cases are selected by feasibility and not independent family samples. A deterministic simulator supplies actual probe results, not the true rank or factorization. The planner sees the same initial observations, target indices and catalog for every mixed-query arm.

## Controls and resource accounting

Five policies: entry-only diagnostic (restricted information); fixed mixed-query order; balance/entropy-like query selection per cost (not literal Shannon entropy); structural heuristic prioritizing the expected increment in certified kernel dimension per cost, then immediate expected coverage and balance; exact expected coverage then minimum expected measurement cost under a uniform prior over distinct complete matrices. The latter is a conventional adaptive optimization control. All mixed arms receive identical observation permissions, costs and budgets (8 or 16 units); no unfair withholding of the global probes. Stop at full reserved coverage or no affordable informative query. Logical planning cap 100,000, Linux 2 GiB virtual address-space cap, 20 s CPU cap, 30 s wall timeout, fresh subprocess per session. Sixty sessions (six cases, five policies, two budgets). Report actual limits, CPU including verification, executable memory high-water mark, and startup-inclusive parent elapsed time. The logical cap excludes universe/catalog construction and independent audit; worker limits cover them. No physical measurement expense or energy estimates.

## Fault sensitivity and verification

One corrupted-probe control flips the first actually executed kernel response. If no probe is made, the corruption is not applied. The ordinary exact certificate can be wrong if the measurement is wrong. Independently of reserved evaluation, compute a second version space on the *same paid transcript*, admitting at most one incorrect kernel response and exact entries. Return only forced bits across that space; report maximum possible rank and common kernel, not the naive span of potentially false positive probes. This is a post-acquisition sensitivity check, not an optimal fault-aware measurement policy and not arbitrary stochastic noise calibration. Any reduced coverage is a material cost of the wider envelope. Preserve both reports and the corrupted-control outcomes. No refit on evaluation.

The independent checker enumerates all 65,536 binary matrices, evaluates probes through direct scalar summation, computes rank via generated row-span cardinality and checks the positive-vector span via exhaustive coefficient combinations. Audit catalog restrictions, cost, survivor counts, bounds, and consensus. Validate fault sensitivity independently by counting mismatching probe responses, and reject rehashed false certificates. Digests bind reports and declared inputs but do not authenticate a physical measurement; a trusted simulator is not independent instrumentation. A certificate on an inconsistent transcript is not evidence of physical applicability. No scientific verdict authority, no changes to Lean/APEDP-X boundary.

## Decision gate

Require no wrong predictions under truthful unrestricted-rank measurements, a visible corruption failure for the naive method, no wrong predictions under the one-fault envelope, preserved ambiguity and verified costs/resource caps. Compare against conventional exact expected planning and fixed mixed queries. A measurement-information advantage over the entry-only diagnostic is not representation separation. Any novel-mechanism claim requires matched-information superiority and independent externally frozen families. The next limitation is independently authenticated structural evidence and a fault-aware measurement program that avoids both overconfidence and excessive abstention; no advancement of stages 3–7.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_kernel_evidence.py' -v
python -m scientia_x.axiom_kernel_evidence_benchmark
```

## Independent reference results and fault-identifiability limit — 2026-12-12

An independent JavaScript reference enumerated all source-consistent 4x4 matrices, generated the probe catalog using outcome partitions, implemented the five policies (integer-weighted expected-utility recursion for the exact control), and evaluated each transcript. The reference obtained the following results on the 15 reserved cells of the five truthful cases. Total cost is across those five cases, not a per-case budget.

| Policy | Matches, budget 8 | Total cost | Matches, budget 16 | Total cost | Robust matches, budget 16 |
|---|---:|---:|---:|---:|---:|
| Entry only | 0 | 25 | 0 | 25 | 0 |
| Fixed mixed | 0 | 25 | 10 | 49 | 2 |
| Balance | 0 | 25 | 10 | 49 | 2 |
| Structural | 5 | 39 | 8 | 65 | 2 |
| Exact expected | 8 | 33 | 10 | 45 | 2 |

No mismatches on truthful cases. All policies abstained on all 15 reserved cells under one-fault sensitivity at budget 8. At budget 16, fixed, balance and exact expected each gave two correct and one incorrect prediction on the corrupted-probe control; the one-fault sensitivity report abstained on all three. The structural policy abstained on all three even without the widened fault envelope. Entry-only did not execute a probe, so the corruption was not applied. The structural policy acquired two independent kernel witnesses for the rank-two case at cost eight; this implies a rank bound of two, but only under truthful measurements. Its predictive coverage and cost do not beat exact expected planning. These figures are independent reference calculations, not a claim that the Python CI benchmark has passed.

The fault-sensitivity coverage loss has an information-theoretic explanation. For each target bit, consider every matrix that agrees with all initial and permitted entry observations but differs at that target. Compute the minimum Hamming distance between its complete permitted kernel-probe response vector and the true response vector. If the distance is zero, even all truthful probes cannot distinguish the target; if it is one, a clean transcript is ambiguous when one fault is admitted; if it is at most two, the radius-one Hamming balls intersect and no no-repeat adaptive procedure restricted to this catalog can guarantee identifying that target for every allowed fault. This follows because an ambiguous full transcript restricts to an ambiguous transcript for any subset of the queries, including an adaptive path. The independent enumeration obtained:

| Case | Minimum distances (reserved order) | Identifiable with exact full catalog | Identifiable on clean transcript under one-fault envelope | Guaranteed under any one fault |
|---|---|---:|---:|---:|
| Rank 3 | 0,1,1 | 2 | 0 | 0 |
| Rank 2 | 2,1,1 | 3 | 1 | 0 |
| Rank 1 | 1,0,1 | 2 | 0 | 0 |
| Rank 4 | 0,0,0 | 0 | 0 | 0 |
| Zero | 3,2,2 | 3 | 3 | 1 |
| Total | | 10 | 4 | 1 |

The full-catalog check ignores the measurement budget, giving a diagnostic information upper bound. Only one of fifteen bits can be guaranteed under every one-fault outcome even if every permitted probe is made once. Repeating measurements or introducing a genuinely different structural observation interface changes that bound, at additional cost. Therefore the next experiment must precheck a fault-distinguishing catalog with repeated or independent measurements and compare cost-aware robust planning against conventional error-correcting acquisition. Do not equate wider abstention with restored usefulness. External instrument authentication and independent forward evaluation remain unresolved; the synthetic measurements indirectly depend on the reserved bits. The structural heuristic has no demonstrated separation from exact expected planning. Stages 3–7 remain gated.
