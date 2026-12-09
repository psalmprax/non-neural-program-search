# Experiment protocol: SCIENTIA-X proposer comparison 001

**Protocol ID:** \`SCIENTIA-X-PROP-BENCH-001\`  
**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

Under the same training observations and the same static interpreter-work budget, how do three independent non-neural proposer strategies compare on held-out symbolic equation recovery?

The comparison is an initial software and search-strategy benchmark. Static work counts AST nodes visited across training rows; it excludes proposer-side generation, mutation/crossover, duplicate detection, population management and sorting overhead. It is not measured CPU time, and it is not a claim of scientific novelty, general scientific discovery, or superiority on real-world data.

## Proposers

1. **Size-ordered symbolic enumerator** (\`symbolic-exhaustive-v1\`): deterministically enumerates canonical expression trees in increasing node count.
2. **Seeded random program sampler** (\`program-random-v1\`): samples bounded expression trees without fitness-guided selection.
3. **Evolutionary tree search** (\`program-evolutionary-v1\`): maintains a bounded population and applies tournament selection, subtree mutation, and subtree crossover.

All three use the same expression vocabulary for this experiment: input variables \`x\` and \`y\`, integer constants \`-1, 0, 1\`, and binary operators addition, subtraction, multiplication and division. The proposer mechanisms differ; the grammar is intentionally shared to make the strategy comparison interpretable.

## Task construction and information boundary

Six generating equation families are fixed in the benchmark implementation:

- \`x + y\`
- \`x - y\`
- \`x * y\`
- \`x * x\`
- \`x * x + y\`
- \`x * y + 1\`

Each family is instantiated with three deterministic data replicates. Each task has ten training observations and 24 independently generated forward-test observations. Only the ten training pairs are passed to a proposer. The generating expression and forward-test values are held by the benchmark evaluator and are not included in the \`DiscoveryProblem\` supplied to a proposer.

## Resource contract

- Fixed seed: `20261208`
- Replicates per target family: `3`
- Static interpreter-work budget per proposer per task: `4,000` work units.
- Candidate-evaluation safety cap per proposer per task: `1,000` unique expressions.
- One work unit charges one AST node for one training row.
- Each distinct expression consumes `expression_node_count × 10 training rows` work units, including expressions that cause undefined arithmetic.
- Duplicate expression strings consume neither another evaluation nor additional work.
- The maximum single-candidate charge is `5 × 10 = 50` work units.
- No proposer may exceed either cap.
- All three proposers receive identical training data and the same hidden forward-test set.

A task is counted as work-budget matched only when all three proposers stop at the work limit with less than 50 units remaining. The candidate-count limit is only a safety ceiling. This is a deterministic static interpreter-work proxy, not measured CPU cycles, wall-clock time, energy, or hardware cost.

## Selection and metrics

Each proposer returns candidates ranked using training mean-squared error, then expression complexity, then expression text. The benchmark evaluates the single top-ranked training candidate on the held-out forward data. It does not choose the best candidate using holdout results.

Primary metrics:

- Top-ranked candidate's forward-test normalized MSE.
- Forward-test success rate, using normalized MSE \(\le 10^{-10}\).

Secondary metrics:

- Whether the exact generating expression was emitted anywhere in the candidate batch.
- First evaluation index at which the exact generating expression was emitted.
- False-fit rate: top-ranked training candidate meets the same error threshold on training data but fails it on forward data.
- Valid candidate count and actual evaluation count.

The exact-target emission metric is an evaluator-only coverage diagnostic. It does not alter proposer search or candidate ranking. No strategy is automatically selected as the winner.

## Interpretation rules

A result may establish that the API and resource accounting worked on these fixed synthetic tasks. Differences in success or error are evidence about these three implementations on this grammar and task set only. No broad scientific or algorithm-discovery superiority claim is permitted.

A strategy should be retained as a complementary proposer when it contributes useful candidates missed by the others, even if its own top-ranked candidate is not the best. Any superiority claim requires a follow-up preregistered study with a broader grammar, more independently generated tasks, matched resource limits, uncertainty intervals, and independent validation.

## Reproduction

From the repository root:

\`\`\`bash
python scripts/run_scientia_x_proposer_benchmark.py \\
  --seed 20261208 --replicates 3 --evaluation-budget 1000 --work-budget 4000 \\
  --output results/scientia_x_proposer_benchmark_001.json
\`\`\`

Implementation: \`src/scientia_x/proposers.py\` and \`src/scientia_x/proposer_benchmark.py\`. Tests: \`src/test_scientia_x_proposers.py\`.
