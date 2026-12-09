# Experiment protocol: SCIENTIA-X-002

**Protocol ID:** `SCIENTIA-X-BENCH-002`

**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

Can exact outcome-adaptive lookahead find a lower expected terminal posterior entropy than receding one-step expected-information-gain-per-cost selection when the optimal follow-up experiment depends on the first observation?

This is a deterministic software-contract benchmark. It is not evidence of general or real-world scientific superiority.

## Fixed hypotheses

Four hypotheses have equal prior probability: (H_1,H_2,H_3,H_4), each with prior (1/4).

## Fixed experiment bank

| Experiment | Predictive partition | Cost |
|---|---|---:|
| A: partition | ({H_1,H_2}) versus ({H_3,H_4}) | 0.70 |
| B: isolate H1 | ({H_1}) versus ({H_2,H_3,H_4}) | 0.30 |
| C: isolate H3 | ({H_3}) versus ({H_1,H_2,H_4}) | 0.30 |

All experiments are deterministic categorical measurements with explicit likelihoods. Each may be used at most once on each policy path.

## Policies

- **Greedy:** choose the affordable unused experiment with the highest current EIG per cost, then recompute after each outcome.
- **Adaptive exact:** dynamic programming over all affordable experiment choices and possible outcomes; minimize expected terminal posterior entropy. Stopping is always permitted. Ties are resolved by expected cost and then experiment identifier.
- Both policies use the same hypotheses, priors, experiment bank and pathwise cumulative cost cap.

## Fixed parameters

- Total cost budget: 1.00 units.
- No random sampling or train/test split; all probabilities and expected metrics are enumerated exactly.
- Adaptive search-node cap: 20,000.
- The adaptive planner must return an explicit unresolved status, without a partial policy, if the node cap is exceeded.

## Primary outcomes and acceptance rules

- Expected terminal posterior entropy in bits.
- Expected cumulative experiment cost.
- First selected experiment and conditional policy branches.
- Acceptance requires the adaptive planner to complete, achieve strictly lower expected terminal entropy than greedy, and remain within the pathwise budget.

The fixed structure predicts that the adaptive policy selects A first, then B after outcome `left` or C after outcome `right`, identifying the hypothesis with zero expected terminal entropy at total cost 1.00. The receding greedy baseline selects B or C first and is expected to leave 0.5 bits of terminal entropy under the same budget.

The result demonstrates one counterexample to the assumption that greedy one-step EIG per cost is globally optimal. It does not show that exact lookahead is preferable for large experiment banks, real scientific domains, or uncertain likelihood models. Search cost and state explosion remain explicit constraints.

## Reproduction

```bash
python scripts/run_scientia_x_adaptive_benchmark.py --output results/scientia_x_benchmark_002.json
```

Implementation: `src/scientia_x/core.py` and `src/scientia_x/adaptive_benchmark.py`.

Regression tests: `src/test_scientia_x_adaptive.py`.
