# Experiment protocol: SCIENTIA-X adaptive compute allocation 001

**Protocol ID:** `SCIENTIA-X-ALLOC-001`  
**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

Can a sequential Beta-Thompson policy that reallocates fixed-size proposer work tranches after each independent validation outcome improve validated-discovery yield over fixed equal allocation under the same total static-work budget?

This first study evaluates the allocation policy in a controlled simulation. It does not evaluate whether the existing symbolic, random, and evolutionary proposers have the assumed probabilities on real scientific tasks.

## Arms

The three arms are the existing independent proposer IDs:

1. `symbolic-exhaustive-v1`
2. `program-random-v1`
3. `program-evolutionary-v1`

Each arm begins with a Beta(1,1) success-probability prior. After an independently validated PASS, its success count is incremented; after FAIL, its failure count is incremented. The posterior is Beta(1 + successes, 1 + failures). INCONCLUSIVE outcomes do not alter success or failure counts.

## Adaptive policy

The allocator uses seeded Thompson sampling:

1. Allocate at least three work tranches to every proposer before exploitation.
2. After each tranche, sample one success probability from each proposer's current Beta posterior.
3. Allocate the next tranche to the proposer with the largest sampled probability.
4. Update the posterior only after the external validation receipt has been appended to ProposalMemory and accepted by the allocator's protocol/evaluator filters.

A validation is credited only when the candidate has exactly one proposer origin in persistent proposal memory. If multiple proposers produced the same candidate representation, its validation is ambiguous for proposer attribution and is not credited to either arm. Receipts are deduplicated by digest.

## Comparison policies

- **Adaptive Thompson:** sequential, outcome-updated policy described above.
- **Fixed equal:** deterministic round-robin allocation across the three proposers.
- **Oracle known rates:** diagnostic upper bound that always selects the arm with the highest known success probability in that scenario. It is not a deployable policy and is not used to select the adaptive policy.

All policies use the same per-proposer, per-replicate Bernoulli outcome streams (common random numbers), so their results are paired. Each allocated block consumes the same fixed amount of work.

## Synthetic scenarios

Three stationary environments are fixed:

| Scenario | Symbolic | Random | Evolutionary |
|---|---:|---:|---:|
| `symbolic_dominant` | 0.34 | 0.19 | 0.12 |
| `near_equal` | 0.22 | 0.20 | 0.18 |
| `random_dominant` | 0.12 | 0.34 | 0.19 |

The values are simulator parameters, not measured success probabilities for real proposer implementations. The reversed-best-arm scenario tests whether the policy can allocate to a different proposer when the synthetic environment changes between runs.

## Resource contract

- Fixed seed: `20261208`
- Replicates per scenario: `200`
- Work budget per policy run: `12,000` static work units
- Work per tranche: `100` static work units
- Tranches per policy run: `120`
- Minimum exploration: `3` tranches per proposer
- Beta prior: `Beta(1,1)`
- Bootstrap resamples for uncertainty intervals: `2,000`
- Confidence interval: paired percentile bootstrap, 95%

The static-work unit remains the registered proxy: one AST node charged for one training row. It is not measured CPU time, wall-clock time, energy, or total proposer-side overhead. In this simulation, each 100-unit tranche produces one binary synthetic validation outcome.

## Metrics

Primary metric:

- Number of validated discoveries per fixed 12,000-work-unit run.

Secondary metrics:

- Discovery rate per tranche and per 100 static work units.
- Work allocation by proposer.
- Paired adaptive-minus-equal discovery difference and 95% bootstrap interval.
- Oracle-minus-adaptive gap.
- Exploration-floor compliance and exact budget conservation.

The run-level outcome streams are seeded and shared across policies within each scenario/replicate. The benchmark is deterministic for a fixed seed and parameter set.

## Acceptance criteria

Acceptance is a software/resource-contract criterion only:

- Every policy allocates exactly 12,000 work units per run.
- Every adaptive run allocates at least three tranches to each proposer.
- All runs complete and the report is reproducible for a fixed seed.

No performance win is required for acceptance. If adaptive allocation does not outperform equal allocation, it must not be described as better. Even if it does, these simulations do not establish an advantage on real scientific tasks.

## Evidence-ingestion boundary

The production allocator learns through `ProposalMemory`, not proposer-reported training error or an unverified candidate score. Each allocator is bound to an explicit task-stratum `context_id`; accepted receipts must include the same `allocation_context_id` in their details. It accepts receipts only for the selected protocol and, when configured, an allow-listed evaluator. A candidate with more than one proposer origin is omitted from proposer-specific credit. PASS and FAIL are the only posterior-updating outcomes; INCONCLUSIVE is recorded but not treated as failure.

## Reproduction

From the repository root:

```bash
python scripts/run_scientia_x_allocation_benchmark.py \
  --seed 20261208 --replicates 200 \
  --total-work-units 12000 --chunk-work-units 100 \
  --min-exploration-chunks 3 --bootstrap-samples 2000 \
  --output results/scientia_x_allocation_benchmark_001.json
```

Implementation: `src/scientia_x/allocation.py` and `src/scientia_x/allocation_benchmark.py`. Tests: `src/test_scientia_x_allocation.py`.
