# Representation Discovery and Transformation Engine

SCIENTIA-X exposes three opt-in strategies through `discover()`. The default
portfolio is unchanged. The coordinate strategy shares the AXIOM-X² convention
for primitive integer directions so it can be compared with the catalogue solver.

## Discover a coordinate

Suppose an unknown function has the form `P(t)` with
`t = sum(v[i] * x[i]**p)`. The engine tries a shared power from 1 to 3
and an outer polynomial of degree at most three. On axis i the coefficient
at order k in the lifted variable is `c[k] * v[i]**k`. Removing the common
factor and taking exact roots recovers a primitive direction. Its first
nonzero weight is positive. Pure quadratics may require a bounded search
over relative signs.

```pycon
>>> from scientia_x import rdte
>>> def law(x, u, z):
...     return 2*(31*x - 5*u + 31*z)**3 - 1
>>> rows = [(pt, law(*pt)) for pt in rdte.design(3)]
>>> report = rdte.recover(rows)
>>> report["status"], report["direction"], report["coefficients"]
('CONSISTENT', [31, -5, 31], ['-1', '0', '0', '2'])
>>> report["invariants"]["swaps"]
[[0, 2]]
>>> rdte.verify(report, rows, [((3, 5, 7), law(3, 5, 7))])
'EVALUATION_MATCH'

```

The design uses the origin, three points per axis and two challenges.
For multiple axes the challenges mix coordinates. Adding `x*u*z` leaves
every axis unchanged, yet changes the prediction at (1, 1, 1) by one.
An obstruction records a failed prediction for one proposed map.
Constant data or multiple surviving directions give `AMBIGUOUS`.
The reported kernel consists of directions orthogonal to the weights in
the lifted variables. Equal weights allow swaps. Even powers allow independent
sign flips. These symmetries apply to the reconstructed function.

## Acquire and replay

```pycon
>>> from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay
>>> def f(x, z):
...     return (3*x*x - 7*z*z)**3 + 2
>>> def task(name, points):
...     return DiscoveryProblem(name, ("x", "z"), tuple(dict(x=x, z=z) for x, z in points),
...                             tuple(f(x, z) for x, z in points))
>>> train = task("fresh", [(0, 0)])
>>> evidence = Evidence(task("test", [(2, 4), (5, 3)]))
>>> result = discover(train, DiscoveryBudget(max_queries=8), evidence,
...                   strategy="rdte", oracle=lambda row: f(**row))
>>> result.status, result.queries, result.candidate["parameters"]["transformation"]["power"]
('VALIDATED', 8, 2)
>>> bool(replay(train, evidence, result.certificate, result.digest))
True

```

The strategy first tries available observations and verified operations.
It checks missing design points against query limits, reserved inputs and
the supplied acquisition policy before buying measurements. It freezes one
integer program for validation. A holdout match establishes agreement on
those inputs. A polynomial identity requires a separate exact reference
check. Replay uses the recorded measurements and the supplied evidence.

The low-level `recover` default is `powers=(1,)` and rational coefficients
are allowed. The public strategy tries all three powers by default and emits
integer coefficients. Restrict it with `options={"powers": [1, 2]}`.
Use 1–16 axes, at most 256 distinct integer rows, coordinates of magnitude
at most a million and output magnitudes below 2⁵³. Sign search and interpolation
can exhaust the work or arithmetic budget. Work units count algorithmic
steps and provide no guarantee about hardware time or peak memory.

## Other representations

| Strategy | Input and search | Certificate checks |
| --- | --- | --- |
| `prime_exponents` | Positive integers up to 53 bits, at most 12 variables and 256 rows. Bounded factorization gives linear equations for monomial powers up to 52. Also tests gcd, lcm, radical and squarefree part. | Recheck the claimed operation against the original integers. |
| `tensor_factorization` | Complete integer grids of 2–6 axes, 2–16 points per axis and at most 256 observations. Matrix rank defaults to 2 with a maximum of 4. Higher orders support rank one. Factor polynomials default to degree at most 3 with a maximum of 8. | Reconstruct the cells exactly and check the rank witness. Extrapolation needs separate evidence. |

For the example `1 + 80 = 81`, the distinct primes of the product are
2, 3 and 5, so its radical is 30. The arithmetic regression learns the
operation on other inputs before predicting 30 on a sealed holdout.
The [ABC manuscript](https://github.com/openai/math/blob/main/preprints/The-abc-conjecture-December-11-2026/paper.pdf)
motivated checking agreement across representations. These routines cover
finite reconstruction only. They neither implement Witt vectors or adelic
tensor geometry nor verify the conjecture.

## Persistent composition

Pass `OperationMemory(path)` and up to 16 new `(problem, evidence)` pairs
to `rdte.learn_sequence(memory, tasks)`. Each training task needs a unique
source ID, a labelled holdout and an exact polynomial reference. A validated
map enters SQLite after replay and identity checking, subject to the existing
operation library limits. Later tasks try up to 64 bindings of stored maps
and infer a new outer polynomial from at least five rows with four distinct
coordinate values. Failed or unproved guesses stay out of memory.

The three-generation test learns `G = x + 3*z`, then `H = G² + 2`,
then `J = H² + 2`. On the chosen inputs G alone cannot express J with
a cubic outer law. Saving H makes J accessible after reopening the database.
This curated example demonstrates reuse. Measuring sustained improvement
of the discovery algorithm itself requires separate unseen task families.

## Reproduce the comparison

```sh
PYTHONPATH=src python -m doctest docs/rdte.md
PYTHONPATH=src python -m pytest -q src/test_scientia_x_rdte*.py
PYTHONPATH=src python scripts/bench_rdte.py --seed 13981
```

Each arm receives the same 12 observations and 20 disjoint evaluation points
per case. All 50 cubic directions are deliberately outside the fixed catalogue
of 49 directions. The unrestricted dense cubic has 20 coefficients. Each
control adds a three-variable interaction invisible on individual axes.

| Method | Held-out matches on 50 targets | Abstentions on 50 controls |
| --- | ---: | ---: |
| Dense cubic | 0 | 50 |
| Fixed catalogue | 0 | 50 |
| Derived coordinate | 50 | 50 |

Both baselines abstained on every target. This synthetic test measures
recovery under a specified structural assumption and a small observation
budget. It does not establish a general speedup or performance on noisy data.
