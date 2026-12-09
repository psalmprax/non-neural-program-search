# Experiment protocol: SCIENTIA-X actual-proposer adaptive allocation 001

**Protocol ID:** `SCIENTIA-X-ALLOC-REAL-001`  
**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

When the allocator controls actual symbolic, random-program, and evolutionary proposer executions, does validation-driven adaptive allocation improve held-out equation recovery over fixed equal allocation under the same reserved static-work budget?

This experiment uses the proposer implementations, rather than drawing a synthetic Bernoulli reward after each allocation. It remains a controlled synthetic equation benchmark, not a test of scientific novelty or real-world scientific superiority.

## Proposers

- `symbolic-exhaustive-v1`: size-ordered canonical symbolic enumeration.
- `program-random-v1`: seeded random expression-tree sampling.
- `program-evolutionary-v1`: tournament selection with subtree mutation and crossover.

All use the same bounded arithmetic grammar: variables \(x,y\), constants \(-1,0,1\), and binary addition, subtraction, multiplication and division. Each proposer call receives a fixed evaluation safety cap and static-work cap.

## Tasks and information boundary

Six equation families are fixed in the implementation:

- \(x+y\)
- \(x-y\)
- \(xy\)
- \(x^2\)
- \(x^2+y\)
- \(xy+1\)

Each family has 24 deterministic replicates. Each task contains ten training observations and 24 independently generated forward-test observations. Only the ten training pairs are placed in `DiscoveryProblem` and passed to a proposer. The generating expression, family label and forward-test observations remain with the evaluator.

Adaptive and fixed-equal policies receive the same task instances and task order. Each task is evaluated independently; the same task ID pairs the policies for analysis. Each allocation tranche launches a fresh proposer call. No proposer population/checkpoint is resumed across tasks in this experiment; continuity of evolutionary search across allocation tranches is an explicit limitation and requires a separate checkpoint/resume implementation and benchmark.

## Allocation policies

**Adaptive Thompson:** one allocator per equation family, each with a separate context ID. It uses Beta(1,1) priors, at least two exploration chunks per proposer in that family, and then sequential Beta-Thompson allocation. After a chunk, the selected candidate is validated on that task's forward-test set. The PASS/FAIL receipt is appended to ProposalMemory and ingested before the next allocation decision.

**Fixed equal:** deterministic round-robin allocation over the same three proposers, giving each proposer an equal number of tasks within each family.

No oracle is included: the actual success probability of each proposer on a task family is not known in advance. A retrospective oracle would not be a deployable policy and would not be a fair online comparator.

## Candidate choice and independent validation

Each proposer returns a batch ranked using training mean-squared error, then AST complexity, then expression text. The benchmark selects only the first candidate in that training-ranked list. The evaluator computes normalized MSE on the hidden forward-test observations.

A selected candidate passes when forward-test normalized MSE is \(\le 10^{-10}\). A candidate that is defined on training data but undefined on a forward-test row fails validation. An empty candidate batch is INCONCLUSIVE and is reported separately; the acceptance gate requires no empty batches in the registered run.

For each selected candidate, the evaluator writes a validation receipt containing the protocol ID, evaluator ID, replicate ID, holdout dataset digest, outcome, and metrics. The holdout values themselves are not written to ProposalMemory and are never given to the proposer. The allocator learns only from these receipts, not from the proposer's training score.

An exact polynomial verifier reports whether the selected expression is algebraically equivalent to the generating expression under the bounded polynomial grammar. This is a secondary diagnostic; it does not change candidate selection or the PASS/FAIL outcome.

## Resource contract

- Fixed seed: `20261208`
- Replicates per equation family: `24`
- Equation families: `6`
- Total proposer calls per policy: `144`
- Reserved static-work budget per proposer call: `500` work units
- Total reserved work per policy: `72,000` work units
- Candidate-evaluation safety cap per call: `1,000` unique expressions
- Minimum adaptive exploration per proposer per family: `2` chunks
- Beta prior: `Beta(1,1)`
- Bootstrap resamples: `2,000`
- Confidence interval: paired percentile bootstrap, 95%

One static-work unit charges one AST node for one training row. Each proposer receives a per-call work cap; actual work used can be below the cap. The report therefore distinguishes reserved work from actual static work consumed. Unused reserved work is not silently reallocated in this initial study. The unit excludes tree generation, mutation/crossover, population management, deduplication, sorting, CPU time and energy.

## Metrics

Primary:
- Forward-test pass rate of the selected training-ranked candidate.
- Paired adaptive-minus-fixed difference in per-task PASS outcomes, with a 95% bootstrap interval.

Secondary:
- Exact generating-expression emission rate.
- Selected-candidate polynomial-equivalence rate.
- Mean selected normalized forward-test MSE.
- INCONCLUSIVE/empty-search rate.
- Reserved work and actual static work by proposer.
- Proposer-level work shares under both policies.

## Acceptance criteria

Acceptance tests implementation and resource accounting, not performance:

- Every proposer call respects its evaluation and static-work caps.
- Adaptive and fixed policies evaluate the same task IDs.
- Every policy reserves exactly 72,000 static-work units.
- Every family-specific adaptive allocator meets its exploration floor.
- All registered tasks return at least one valid candidate.
- The run is reproducible for a fixed seed and parameter set.

No performance win is required for acceptance. If adaptive allocation does not improve actual proposer forward-test outcomes, it must not be described as better. Even if it does, the result applies only to these six synthetic equation families and this bounded grammar.

## Reproduction

From the repository root:

```bash
python scripts/run_scientia_x_real_allocation_benchmark.py \\
  --seed 20261208 --replicates-per-family 24 \\
  --chunk-work-units 500 --evaluation-budget 1000 \\
  --min-exploration-chunks 2 --bootstrap-samples 2000 \\
  --output results/scientia_x_real_allocation_001.json
```

Implementation: `src/scientia_x/real_allocation_benchmark.py`. Tests: `src/test_scientia_x_real_allocation.py`.
