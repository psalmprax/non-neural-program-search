# RDTE II · Choosing and learning recovery procedures

## Reproduce the experiments

Run from the checkout with the project's test dependencies and Lean 4 on PATH.
CI uses Lean 4.24.0 with its core library. No Mathlib project is needed.

```bash
export PYTHONPATH=src
python scripts/bench_rdte_arbitration.py --seed 16382 19576 731929 > routing.json
python scripts/bench_inverse_evolution.py --seed 731929 \
  --archive inverse-library.json --proof-dir inverse-proofs > inverse-benchmark.json
for file in inverse-proofs/*.lean; do lean "$file" || exit 1; done
python -m pytest -q src/test_scientia_x_inverse*.py src/test_scientia_x_lean_identity.py \
  src/test_scientia_x_rdte*.py src/test_scientia_x_representation_evolution.py
```

All examples below are deterministic synthetic experiments. CPU depends on the
machine and includes overhead that a count of search operations omits.

## Choose a solver before grading

`Policy.choose` reports the learned preference. `Policy.solve` gives a tensor or
valuation specialist at most half the search budget. A training abstention
leaves the other half for polynomial RDTE. A policy that learned a preference
for valuations can try GCD and LCM on signed or zero inputs, with at most
256 units and half the total budget. This path checks absolute values with
the Euclidean algorithm. General prime decompositions still require positivity.
A requested polynomial identity goes directly to RDTE.

Only training data determine fallback. A fitted candidate gets one submission.
An incorrect holdout prediction ends the trial. A specialist can still choose
the wrong model, and reserving part of the budget can make a fallback run out
of work. Schema 1 experiments retain their original unguarded replay semantics.

| Policy | Valid integer laws | Lost baseline solves | Additional grids | Shifted labels rejected |
| --- | ---: | ---: | ---: | ---: |
| Initial | 30/36 | 0 | 3/3 | 3/3 |
| Learned preference alone | 21/36 | 12 | 0/3 | 3/3 |
| Guarded | 36/36 | 0 | 3/3 | 3/3 |

Each seed tests six functions in two input ranges, with 12 observations and
10 disjoint evaluation rows per case. The three seeds repeat the function
families. One local run measured 3.17, 2.37 and 3.90 CPU seconds respectively
for solving including controls and policy setup, excluding replay and training.

## Synthesize a procedure

`discover(training, budget, evidence, strategy="inverse", options={"nodes": 5})`
searches integer tables with 1–6 variables and 6–64 distinct rows. Inputs and
labels must be exactly representable integers of magnitude below 2^53.
The search receives no oracle, reference equation or holdout labels. The
verifier may use a reference to reject its single submission.

For a proposed factor u, the search tries to explain each row as y = u q + b.
It intersects the congruences for b, including non-coprime moduli, within
the configured radius (default 32). A zero u fixes b and supplies no quotient.
An ambiguous shift is rejected. Every original row must match after rebuilding
the expression. Each step can also take a nonnegative exact square root.
The terminal is a nonconstant affine function of one column with integer
coefficients. The search generates factor trees using addition, subtraction
and multiplication. For example, it found the following procedure.

```text
peel (column 2 + column 0 * column 1)
fit an affine function of column 2
```

The procedure refits both affine coefficients and the shift on every task.
It can also solve intermediate tables inside a longer procedure. The maximum
number of reductions is `depth` (0–4, default 3). `nodes` limits newly generated
factor trees to 1, 3, 5 or 7 nodes. The search tries cached recipes first,
retains the first derivation of equal reduced tables, and bounds the rebuilt
polynomial to 63 syntax nodes. These heuristics and the fixed instruction
set limit coverage. In particular, square roots can lose signs.

## Verify and retain a solver

`scientia_x.inverse_evolution.evolve` uses separate development, promotion and
audit tasks. It rejects reused inputs and IDs across partitions and resumed
runs. Development requires an exact polynomial reference. A new procedure
needs a successful independent replay, polynomial identity check and Lean
proof of the fitted integer polynomial against that reference. Only positional
instructions reach the next search. Lean receives generated terms with
positional variables. Its exit status and reported axioms are checked. A
missing Lean installation prevents promotion. The proof covers the instantiated
equation over all integer inputs. Each new use still needs fresh verification.

The challenger must retain every parent solution on promotion tasks and
either solve more or reduce both total work and work on shared solutions.
Audit outcomes cannot change the library. Keep the returned digest separately
from the archive. Loading rechecks all saved development identities in Lean.

```python
from scientia_x import discover
from scientia_x.inverse_evolution import load

library = load("inverse-library.json", expected_digest)
result = discover(training, budget, evidence, strategy="inverse",
                  options=library.options(training, nodes=5))
```

Set `expand=False` in `library.options` for transfer alone. At most 16 procedures
are stored. Slot order matters. Trusted pins establish archive integrity.
Loading does not repeat the promotion experiment. To inspect the choices,
rerun the seeded experiment and compare the library digest and trial receipts.

## What improved

At seed 731929, the first development law uses the factor above. The next
two add an outer difference and then an outer product with new coefficients.
Each development step has two fresh promotion tasks. Each task has 16 training
rows and 10 disjoint evaluation rows.

| Generation | Cold development work | With prior procedures | Reused instructions |
| --- | ---: | ---: | ---: |
| 1 | 202 | 202 | 0 |
| 2 | 355 | 21 | 2 |
| 3 | 1,120 | 41 | 3 |

The frozen audit contains nine structurally related laws with changed
coefficients and labels, one new outer factor and one shifted negative control.
The initial and final solvers both recovered all ten valid laws and rejected
the shift. Transfer alone solved nine. On the ten shared solutions, work fell
from 5,386 to 117 units. Including the shifted case, work fell from 6,506 to
126. A separate 64-unit cap yielded 0/10 cold and 10/10 learned. The cold
solver exhausted its budget on the shifted case, which counts as abstention.

One work unit covers a feature vector evaluation, reduction attempt, affine
fit attempt or reconstruction check. The metric includes failed branches.
It weights unlike operations equally. The independent verifier reruns the
derivation and checks the resulting program. In one local run full audit CPU,
including replays, was 1.28 s cold and 0.98 s learned. Training and promotion
comparisons consumed another 3.45 CPU seconds. These timings do not establish
net savings or sustained recursive acceleration.

A separate test learns from the four lateral faces of a prism, then enumerates
edges in a directed graph. A shared algebraic factor reduces graph work from
18 to 5 units. Learning an additional factor for layered graphs takes 32 versus
47 units. Swapping column roles defeats transfer alone and costs 32 versus 30
units with fresh search. This experiment tests reuse across two constructed
counting problems. Generalization to independent scientific datasets and
invention of new mathematical languages remain open.
