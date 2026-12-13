# Learning how to search for representations

`scientia_x.representation_evolution` is an opt-in extension of the bounded
self-improvement experiments. It shares the existing task, generation,
comparison, grading and replay machinery. The original experiment evolves
scientific feature scores. This experiment changes which solver to use,
which coordinate edits to try first and which verified functions to reuse.
Neither experiment modifies source code or installs new defaults.

## Reproduce the experiment

Run from the repository root with the core test dependencies installed.
Choose a fresh archive path. The command prints a SHA-256 digest after
rebuilding the experiment from its original inputs.

```sh
PYTHONPATH=src python scripts/bench_representation_evolution.py --verify --archive run.json
```

Keep the digest separately. Archives contain task identifiers, fingerprints,
search outcomes and proof inputs. Store them with the same care as the data.

```python
from scientia_x import DiscoveryBudget
from scientia_x.representation_evolution import evolve, load, verify_evolution
from scientia_x.self_improvement import Generation, Task

# Supply fresh Task sequences and independent labelled evidence for each role.
rounds = (Generation(development, promotion),)
run = evolve(rounds, audit, budget=DiscoveryBudget(transfer_attempts=128))
assert verify_evolution(run.archive, run.digest, rounds, audit)
digest = run.save("first.json")
prior = load("first.json", digest)
report = prior.policy.solve(problem, DiscoveryBudget(), evidence)
next_run = evolve(new_rounds, new_audit, prior=prior)
```

Use a new task ID and disjoint input rows for every training and holdout
split, including on continuation. The experiment requires labelled holdouts,
no calibration set and no oracle purchases. Only development may provide
polynomial references. A new archive binds the parent digest and carries
forward its policy and input fingerprints. Keep each parent for lineage
verification. Loading checks the pinned digest and rechecks every stored
identity. Full experiment verification additionally requires the original
tasks, plus the same parent when resuming.

## What changes during learning

1. Development compares eligible solvers on the same examples. Complete
   integer grids can use tensor factorization and positive integer examples
   can use prime-exponent inference. Both compete with RDTE. Other small
   integer tasks use RDTE. Fractional or tolerance-based tasks use scientific
   fitting. The router uses training shape and values. It cannot see holdout
   values, problem names or reference formulas.
2. A verified coordinate can be reused unchanged or combined with a variable
   by addition, subtraction, multiplication, square plus variable or cube
   plus variable. The outer cubic is fitted again. Raw variable pairs remain
   available. Coordinate edits are bounded by the transfer and work budgets.
3. Successful edits propose an ordering. A separate comparison with the
   original library checks whether reordering alone helps on development
   tasks. Each new map needs exact polynomial equivalence and certificate
   replay. Only a promoted policy can supply maps to the next generation.
4. The frozen parent and challenger each submit one candidate per promotion
   task. Losing any solved task blocks promotion. Otherwise the challenger
   must solve more tasks or reduce coordinate trials by at least 5% overall
   with the same solvers and fewer trials on common successes. Infrastructure
   failures abort the experiment. Every successful submission must replay.
5. After freezing all checkpoints, the same reserved audit measures each
   one. A loss against the initial policy blocks policy reuse and continuation.
   No audit labels change the proposals. Preserve an untouched external test
   set when using the development benchmark to guide further engineering.

A run supports 1–10 generations, up to 32 sources, at most 1,024 discovery
calls and 32,768 retained fingerprints. A coordinate has at most 63 syntax
nodes. The archive is capped at 8,388,608 characters. These limits supplement
the per-trial worker limits. The experiment records total CPU and wall time.

## Five-generation synthetic experiment

Seed 314159 starts with `G = x + 3*z` and repeatedly multiplies the last
map by an alternating axis and adds an offset. New promotion tasks compose
one more operation. Additional tasks check retention, gcd, grid fitting and
an absolute-value case outside the coordinate grammar.

| Frozen policy | Solved out of 11 | Coordinate trials across all tasks |
| --- | ---: | ---: |
| Initial policy | 3 | 72 |
| New routing and edit order only | 5 | 55 |
| New memory only | 8 | 427 |
| Combined | 10 | 189 |

Five changes passed promotion. The audit scores were 3, 5, 7, 7, 8 and 10
including the initial policy. The third generation illustrates why promotion
and improvement on the audit are separate measurements. The gain per
development and promotion call fluctuated. Sustained acceleration remains
unproven.

With the same final maps and router, learned edit order required 75 coordinate
trials versus 85 with fixed ordering on eight shared coordinate solutions.
The combined system attempted more coordinates across the full audit than
the initial policy. Counts cover edited coordinate fits only. They exclude
axis recovery, arithmetic and tensor fitting, grading and replay. The full
experiment used 154 discovery calls. These results do not establish a tenfold
saving or generalization to unrelated scientific families.
