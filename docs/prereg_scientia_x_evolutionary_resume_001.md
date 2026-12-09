# Experiment protocol: SCIENTIA-X evolutionary checkpoint parity 001

**Protocol ID:** \`SCIENTIA-X-EVO-RESUME-001\`  
**Status:** protocol specification; not preregistered. Repository history does not establish a protocol committed before implementation.

## Question

Does a four-tranche evolutionary search, with a JSON checkpoint round-trip after every tranche, produce the same evaluated candidates, cumulative static work, and final search state as one uninterrupted run receiving the same aggregate budgets?

This is a state-continuity and reproducibility test. It is not a discovery-performance comparison.

## Search task construction

The six synthetic equation families used by the existing proposer benchmark are instantiated with three deterministic training-data replicates each. Each proposer receives only the ten training observations. The target equation is used only to generate those training values and remains outside the proposer object; no holdout observations are inspected by this protocol.

The same evolutionary proposer configuration is used throughout: maximum AST size five, population size sixteen, arithmetic grammar and fixed seed per task. The uninterrupted and resumed executions start from the same problem and seed.

## Resource contract

- Fixed top-level seed: `20261208`
- Replicates per equation family: `3`
- Equation families: `6`
- Total paired tasks: `18`
- Aggregate evaluation safety ceiling: `601`
- Aggregate static-work budget: `5,999` units
- Evaluation tranche budgets: `1, 200, 200, 200`
- Base static-work tranche budgets: `1, 2,000, 2,000, 1,998`
- Maximum AST size: `5` nodes
- Training rows: `10`
- Unused static work is carried forward to the next tranche; the effective cap is never allowed to exceed the remaining 5,999-unit aggregate budget.

One static-work unit charges one AST node for one training row. Every distinct expression evaluated consumes `AST node count × 10` units, including expressions with undefined arithmetic. Duplicate expressions do not consume another evaluation. Every candidate therefore costs at least 10 units, so the 5,999-unit aggregate work limit prevents the 601-evaluation safety ceiling from binding (at most 599 distinct programs can be evaluated). The first tranche's one-unit work budget is an intentional boundary stress test: no expression can fit, so the first generated candidate must be preserved as pending and evaluated first after resumption.

The evaluation tranche safety caps sum to the uninterrupted evaluation safety cap. Base work budgets sum to the uninterrupted static-work budget. Unused work from earlier tranches increases the next tranche's available cap, while the remaining aggregate budget is always the hard upper bound. The cumulative random-attempt allowance is additive across tranches, so the split and uninterrupted executions receive the same total allowance.

## Compared executions

**Uninterrupted:** one \`propose_resumable\` call with evaluation budget \`601\` and work budget \`5,999\`.

**Resumed:** four calls with the tranche budgets above, carrying unused static work forward within the aggregate cap. After each call, the checkpoint is serialized to canonical JSON and reconstructed through \`EvolutionarySearchCheckpoint.from_dict\` before the next tranche.

The checkpoint contains the problem and proposer configuration digests, seed and RNG algorithm/state, evaluated-expression set, current fitness-ranked population, pending expression, and cumulative evaluation, work and attempt accounting.

## Acceptance criteria

All 18 paired tasks must satisfy all of the following:

1. The resumed and uninterrupted candidate-expression sets and their training scores are identical.
2. The final checkpoint dictionaries, including RNG state and checkpoint digest, are identical.
3. Total unique evaluations and static-work units are identical.
4. Every task exercises the pending-expression boundary test in at least one pre-final tranche.
5. The checkpoint loader rejects tampering and mismatched problem/configuration/seed inputs; unit tests exercise these cases.
6. Proposal-memory persistence can save, reload, and resume the checkpoint after reopening the SQLite ledger.

This is an implementation correctness gate, not evidence that resumption raises the quality of discoveries or that adaptive allocation beats fixed allocation.

## Reproduction

\`\`\`bash
python scripts/run_scientia_x_evolutionary_checkpoint_benchmark.py \\
  --seed 20261208 --replicates 3 \\
  --output scientia-x-evolutionary-checkpoint-benchmark-001.json
\`\`\`

Implementation: \`src/scientia_x/proposers.py\`, \`src/scientia_x/memory.py\`, and \`src/scientia_x/evolutionary_checkpoint_benchmark.py\`. Regression tests: \`src/test_scientia_x_evolutionary_checkpoint.py\`.
