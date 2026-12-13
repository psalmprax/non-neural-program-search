# RDTE III · Inducing integer recovery operators

A demonstration consists of univariate calibration pairs (t, y). The system
infers an integer polynomial P with P(t) = y, proves that every output has
at most one natural preimage, and makes that partial inverse available on
other tasks. These operators extend the set of available transformations
within a fixed algebra and a fixed exact decoding algorithm.

## Reproduce

Use the project test dependencies, Lean 4.24.0 on PATH and gplearn 0.4.3.
The benchmark also accepts `--without-gp` for explicitly reduced runs.

```bash
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m pytest -q src/test_scientia_x_operator*.py src/test_scientia_x_lean*.py
python scripts/bench_operator_discovery.py --seed 42137 --output operator-proofs > operator-benchmark.json
for file in operator-proofs/*.lean; do lean "$file" || exit 1; done
```

The report binds the generated tasks to a digest. It records setup, individual
outcomes, comparisons, replay and CPU and elapsed times. The archive pin is
`arms.operator.setup.digest`. Retain that pin separately.

```python
from scientia_x import discover, replay, DiscoveryBudget
from scientia_x.operator_learning import OperatorLibrary, load

library = OperatorLibrary().learn(demonstration)
pin = library.save("operators.json")
checked = load("operators.json", pin)
options = checked.options()
report = discover(training, DiscoveryBudget(), evidence,
                  strategy="operator", options=options)
if report.status == "VALIDATED":
    assert replay(training, evidence, report.certificate, report.digest)
```

## What is verified

* Operators have degree 2–7, integer coefficients bounded by one million in
  magnitude, and positive leading coefficient. A sufficient certificate
  requires P(x+1) − P(x) to have positive constant term and nonnegative
  higher coefficients. This excludes some injective maps.
* Lean proves the difference identity, strict increase on all naturals and
  uniqueness of **every** accepted preimage for each specific polynomial.
  A Boolean forward check must succeed. Lean does not prove that the samples
  identify the true physical law, that all integers are in range, or that
  the Python implementation terminates or meets its resource bounds.
* Learning and loading require a successful kernel check and axiom audit.
  Loading repeats induction in order and compares the saved derivations.
  Passing raw coefficient lists directly to discovery only checks the
  arithmetic preconditions. Certificate replay rederives the candidate and
  verifies predictions. It does not authenticate the origin of a raw list.
* Search tries partial inverses by doubling and binary search with exact
  integer equality. It fits an affine or quadratic coordinate using rational
  elimination, requiring full rank, integral coefficients and at least two
  surplus equations. It checks the forward polynomial on the original rows
  and rejects negative latent coordinates. Add RDTE II instructions with
  `options["procedures"] = previous_library.options(training)["procedures"]`
  to try deeper coordinates after a failed fit. Both levels share the
  attempt and work budgets. A failed submission cannot trigger another try.

## Can one operator help induce the next?

With 10–64 demonstrations, induction fits the complete degree-seven design.
With 5–9, it searches two-feature bases plus a constant. The dictionary starts
with seven monomials. Each new map contributes its polynomial, and pairwise
products with previous maps and the input variable can generate new features.
The dictionary is capped at 20 features and the library at eight operators.
Distinct compatible maps cause abstention in the sparse search.

| Generation | Constructed calibration law | Examples | Work | Fresh evaluations |
| --- | --- | ---: | ---: | ---: |
| 1 | P(t) = t³ + 3t² + 2t + 5 | 10 | 83 | 20/20 |
| 2 | Q(t) = 2P(t)² − P(t) + 11 | 5 | 693 | 20/20 |
| 3 | R(t) = (3t + 4)Q(t) + 7 | 5 | 1,011 | 20/20 |

Removing the most recent map prevents recovery in generations two and three
under the same sparse rules. The experiment demonstrates reuse in the operator
generator. Work increases. The induction rule itself remains fixed. No
sustained recursive acceleration follows from this result.

## Comparative audit

A separately authored generator uses three calibration maps, each with
12 nonconsecutive examples. It encodes nine counting, geometry and algorithmic
tasks with 18 observations and 10 disjoint evaluation rows per task. The maps
and latent coordinates are deliberately within the supported families.
One additional task changes its evaluation labels. Another includes values
outside every calibration image. No audit label enters learning or selection.

| Solver | Receives calibrations | Solved | False acceptances | Local CPU seconds |
| --- | --- | ---: | ---: | ---: |
| RDTE III | Yes | 9/9 | 0/2 | 5.23 |
| Exact lookup and dense fitting | Yes | 9/9 | 0/2 | 0.27 |
| RDTE II inverse search | No | 0/9 | 0/2 | 0.15 |
| Direct dense fitting | No | 0/9 | 0/2 | 0.20 |
| gplearn, 128 individuals and 8 generations | No | 0/9 | 0/2 | 9.30 |

These are single-run figures at seed 42137. Both calibrated methods also
solved 9/9 at seeds 26099 and 77841 with zero false acceptances. The finite
lookup baseline independently interpolates the maps and indexes 0 through
1,024, covering all latent values here. **Lookup was faster at equal
coverage.** The induced inverse also handles values beyond this table, subject
to the configured bounds.

CPU includes per-arm setup, worker processes, failed fits and successful
replays. The operator arm includes Lean proofs, persistence and checked reload.
The GP arm includes dependency initialization. The report separately records
challenge generation and the three-generation experiment. Timing begins after
module imports and ends before report serialization. Peak RSS is reported
separately for the parent and largest child on Linux. Worker limits apply per
process. Solver internal work units and verification costs differ. The
calibrated comparison is the matched-information comparison. Cold arms
cannot establish superiority over other systems or independent scientific
generalization.
