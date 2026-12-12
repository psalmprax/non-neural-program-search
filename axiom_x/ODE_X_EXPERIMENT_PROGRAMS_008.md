# ODE-X experiment-program synthesis — public development 008

## Limitation disposition before implementation

007 admitted 349 operators, all identifiable with at most one extra measurement. This cannot test recursive experiment programs. Replace that laboratory rather than enlarge the rational coefficient grid. The new laboratory has eight hidden bit vectors and a binary response channel, so at least three responses are necessary in the worst case without corruption. For one adversarial bit flip, the cheap three singleton queries cannot uniquely decode; a fixed code must have pairwise Hamming distance at least three. Exhaustively enumerate all 127 nonempty subsets of the seven nonzero parity queries. The independent precheck finds a minimum of six distinct fixed queries and cost nine (query cost is its number of set bits). Do not confuse the fixed-design lower bound with an adaptive bound. The exact adaptive planner and independent exhaustive path certificate establish the adaptive result for this finite setting.

## Mechanism and controls

The hidden model is h in {0,1}^3. An experiment q is a nonempty parity mask, with response dot(h,q) modulo two, and cost popcount(q). Each query may be used at most once. The measurement channel admits zero or at most one adversarial flip over a trajectory. No stochastic noise or hidden unknown dimension is claimed. Preserve two masks of feasible hypotheses that have used zero and one error, respectively. Condition on each binary outcome and recursively synthesize a decision program. The exact dynamic program minimizes worst feasible path cost; it does not minimize expected cost. Terminal leaves require exactly one feasible model or impossible history. Independent program checking enumerates all eight hidden vectors at each path, directly counts mismatches, verifies each leaf and computes the worst feasible cost without calling the planner transition function. Its certificate is finite and conditional on the supplied channel/error model.

Six arms have identical query access, hypothesis class and observation budgets: minimum-cost fixed parity code (with early stopping); greedy minimax; pair-deficit heuristic (weighted feasible pairs, with remaining error allowances); conventional online exact dynamic programming; conventional exact dynamic programming with retained memoization; compiled exact decision program. Compiled and memoized arms deliberately share an optimal conventional planner. The comparison isolates reusable execution versus ordinary memoization, not a purported new optimality theorem. The fixed code and exact cached program are acquired once per session, including their costs. Compiled program verification is included. Per-task independent replay recomputes feasible hypotheses from raw responses. No candidate promotion, no weakening of Lean or APEDP-X.

Each clean session has eight hidden vectors; each corruption-tolerant session has eight vectors times eight possible flip positions (no flip or position 0..6), including duplicate trajectories for flips after early termination. Three rotated timing rounds, six arms, 1,296 task records. The budget equals the optimum fixed-design worst-case cost: three clean, nine noisy. Primary measures: complete scenario coverage, wrong unique outputs, worst-case measurement expenditure, total synthetic expenditure, acquisition-inclusive CPU and planner operations. Reserved exact reference h is supplied only after discovery. A separate shifted reference and underbudget control must remain mismatch and abstention respectively. A bounded corruption guarantee says nothing about an adversary outside the envelope; multiple lies may alias an admitted trajectory. No post-evaluation rescue.

## Remaining limitations and gates

This is a nontrivial but very small standard coding/decision-tree laboratory, not unrestricted mathematical operator or experiment invention. Fixed grammar, exact finite observation model, public synthetic cases and chosen cost schedule remain limitations. The reference h is an internal simulator value, not independent scientific evidence. The planner cap is logical rather than physical. Measure acquisition and CPU, but do not claim independent instrument cost, peak RSS, energy or statistical significance from repeated timings. The next design requires independent externally frozen families, calibrated noise/misspecification and real intervention cost; do not silently waive those gates. Where compiled and cached methods produce the same policy, record the equivalence; report any slower or incomplete heuristic without retroactive tuning. Stage 3–7 remain gated. If this experiment fails to establish representation separation, do not claim a revolutionary mechanism.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_experiment_programs.py' -v
python -m scientia_x.axiom_experiment_programs_benchmark
```

## Measured result — 2026-12-12

Implementation commit 22692f072b7d24dc379db9ed2bbe9d7b5a2d139d; AXIOM-X CI #108 https://github.com/psalmprax/non-neural-program-search/actions/runs/48931051754. All six new test methods passed in 0.863 s. The benchmark and artifact publication succeeded. All six policies matched 24/24 clean records and 192/192 one-error-envelope records, without mismatches or abstentions. This represents eight clean states and 64 state/flip-position scenarios per round, some of which duplicate trajectories, not independent samples. The reserved-shift control mismatched and the underbudget control abstained.

| Policy | Clean median total CPU ns | Corruption-tolerant median total CPU ns | Corruption-tolerant median total planner work |
|---|---:|---:|---:|
| Fixed code | 838400 | 4161407 | 0 |
| Minimax | 1156972 | 9030662 | 1632 |
| Pair deficit | 1489273 | 16899104 | 1632 |
| Online exact | 8438226 | 369902393 | 433280 |
| Cached exact | 1809217 | 9923433 | 6770 |
| Compiled exact | 1872681 | 10323595 | 6960 |

Every policy had clean maximum measurement cost three, three maximum queries and total cost 24 per eight-case round. In the corruption-tolerant regime every policy had maximum cost nine, maximum six queries and total cost 512 per 64-case round. Compilation plus independent program verification is included in compiled acquisition, which was 6,801,353 median CPU ns for the noisy regime. The conventional memoized exact planner took 6,169,618 ns for its acquisition. Zero logical planner work for the fixed code means the planner counter excludes fixed subset-design enumeration; its CPU cost is included. Logical counts are not comparable CPU instruction counts. Compiled exact was about 35.8 times faster than repeated cold online exact planning on this workload but 4.0% slower than cached exact and about 2.48 times the fixed-code CPU cost. These are ratios of descriptive medians.

## Independent adaptive lower-bound check

A local reference implementation directly recomputed feasible vectors from sorted histories and searched every affordable unused experiment, without production bitmask transitions or planner. It found no resolving decision tree at budget 2 (clean) or 8 (one lie), and a resolving tree at budget 3 or 9 respectively. Reproduction:

```python
from functools import lru_cache
Q=tuple(range(1,8))
H=tuple(range(8))
def parity(h,q): return (h&q).bit_count()%2
for errors,lower,upper in ((0,2,3),(1,8,9)):
    @lru_cache(None)
    def feasible(history,budget):
        hs=[h for h in H if sum(parity(h,q)!=r for q,r in history)<=errors]
        if len(hs)<=1: return True
        if budget<=0: return False
        for q in Q:
            if q in dict(history) or q.bit_count()>budget: continue
            if all(feasible(tuple(sorted(history+((q,r),))),budget-q.bit_count())
                   for r in (0,1)): return True
        return False
    assert not feasible((),lower)
    assert feasible((),upper)
```

**Decision:** accept bounded noisy multi-step experiment program construction, replay, and finite worst-case certification as functional engineering. Reject a distinctive discovery, adaptive measurement-efficiency or end-to-end computational advantage in this laboratory. The optimal fixed code already reaches the independently checked adaptive worst-case optimum, and all policies also have the same total cost over the exhaustive scenarios. Compiled and memoized exact policies have identical traces. Do not privilege the pair-deficit heuristic or compiled program on this evidence. Retain the certified compiler as an advisory component and the fixed-code solver as a preferred baseline here.

**Limitation disposition:** the one-query degeneracy and perfect-measurement assumption of 007 are addressed by the new finite lab. But the new lab has a different degeneracy: a cheap fixed design attains the adaptive lower bound. Before constructing another planner, require a precheck establishing a strict adaptive-versus-optimal-fixed gap under identical permitted experiments and costs, and separately test whether an acquired representation changes that gap across different families. An adaptive advantage is not evidence of novelty relative to optimal adaptive planning. The supplied parity grammar, one-lie envelope, synthetic costs, public cases, resource isolation, generalization and external adjudication remain open. No stage 3–7 advancement.
