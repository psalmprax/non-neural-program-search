# SCIENTIA-X | Verified screening and adaptive queries

**BENCHMARKED_EXPLORATORY · 23 December 2026**. These modules are opt-in. The production proposers, prior studies and registry retain their existing behavior.

## Try it

Run from the repository root with PYTHONPATH=src and NumPy.

```python
from scientia_x import DiscoveryProblem
from scientia_x.witness_search import search, verify, design_probe

problem = DiscoveryProblem("demo", ("x",), ({"x": 0}, {"x": 1}), (0, 1))
receipt = search(problem, policy="magnitude", fuse=True).receipt
print(len(verify(problem, receipt)))  # 61 trees
print(design_probe(problem, receipt))
print(design_probe(problem, receipt, allowed=[{"x": 0}, {"x": 1}]))
```

The 61 trees reduce to three polynomials. At x = 2 their predictions are 2, 4 and 8. The restricted two-point menu yields NO_SEPARATING_PROBE. Do not use the unrestricted demonstration grid for a physical experiment unless every input is admissible.

## Contract

- [Search](../src/scientia_x/witness_search.py) enumerates the repository grammar through five AST nodes with constants −1, 0, 1 and addition, subtraction and multiplication. It accepts 1–8 variables, 1–256 integer observations, absolute inputs up to 1024 and absolute targets up to 2^40. The bound keeps cubic arithmetic exact in both the integer kernel and scalar interpreter.
- Every eliminated tree carries a first failing row. Every survivor must fit every example. Replay checks the input digest, order, charges and witnesses using the original interpreter. Incomplete work cannot certify a result. Grammar generation is shared. These charges count comparisons and differ from the proposer's static work budget.
- The exact polynomial verifier collapses aliases. The default probe grid consists of nonnegative integer vectors of sum at most three. A degree-three polynomial is determined by this grid via finite differences. For a restricted grid, two different formulas can remain indistinguishable forever. A single candidate in this grammar does not establish a law outside it.
- Probe design minimizes the largest remaining class count, then the sum of squared counts. The optional GTC backend reports the equivalent count of colliding pairs. Scalar partitions are checked. The default design budget is 512 surviving trees, configurable up to 2048. An explicit menu accepts up to 1024 rows.
- [Memory](../src/scientia_x/witness_memory.py) uses recursive ridge regression with 96 normalized features and five outputs. It forecasts log changes in four groups of trees and the total reduction. The two matrices occupy 77,568 bytes, excluding features, checkpoints, receipts and grammar caches. Episodic writes use a private copy. Forecasts can only reorder rows. This tests a fixed representation inspired by fast weights and action prediction. The encoders are hand-designed, and no neural backbone is modified.
- [Kernels](../src/scientia_x/witness_kernel.py) pack a tree into a 32-bit word and emit its first failure in a static suffix. A 16-bit index covers row 256. Native CPU builds are explicit. Six optional CUDA schedules combine 64, 128 or 256 threads with one or four items per lane. [Tuning](../src/scientia_x/witness_tuning.py) uses even calibration rows and disjoint odd timing rows. CPU tests cover tail indexing and output parity. CUDA requires real device validation.

## What the tests showed

The [design study](../results/witness_search/design.json) uses 12 targets on three observation designs. Seven of the 36 problems were already identified. The remaining 29 contain 196 polynomial classes in total, counting each problem separately. Only the evaluator sees the generating formula. New observations are exact synthetic labels.

| Allowed actions | Expected successes with a uniform unseen input | First conflicting pair | Existing expected information gain | Minimax |
|---|---:|---:|---:|---:|
| 20 simplex points | 7.97 | 12 | 20 | 20 |
| 64 cube points | 13.26 | 12 | 25 | 25 |

The [two-step study](../results/witness_search/policy.json) asks for success for **every** possible answer among the current classes. It rechecks feasibility by enumerating every possible first answer and all remaining candidate measurements. On the simplex, 13 problems need at most one action, 10 more can be guaranteed in two and 6 have no two-action guarantee. On the cube the counts are 25, 4 and 0. Changing the allowed actions matters more here than choosing between entropy and minimax.

For the screening study, seeds 12232026, 13332026 and 14432026 each produce 144 problems with 24 observations. The first split reuses six repository target trees on new integer inputs. The other splits use six-variable compositions and three-variable binary inputs. Every seed starts with 240 shared examples followed by 240 uniform or optimistic contextual-bandit writes. Both arms share prefixes and charge identical screening counts. Policy costs differ. All 13 variants produced identical verified survivor sets. Of 432 cases, 424 were identifiable within the grammar and 8 were ambiguous.

| Example order | Comparisons | Interpretation |
|---|---:|---|
| Input | 2,177,579 | Reference |
| Descending absolute target | 1,611,228 | Low overhead |
| Uniform-trained predictor | 1,572,571 | Frozen |
| Same predictor with local writes | 1,575,982 | Slightly more work |
| Predictor trained with optimistic selection | 1,534,682 | Saves 4.75% over magnitude, all net gains from binary inputs |

The last policy was slower than magnitude in all three median comparisons including scalar verification. With the magnitude rule, native CPU versus NumPy took 2.84 vs 3.59, 2.96 vs 3.93 and 2.39 vs 3.19 ms respectively. Timing excludes training, compilation and the later polynomial decision. The [binary reference](../src/scientia_x/witness_order.py) spends 15,648 target-independent checks to construct its three-variable index. Subset dynamic programming minimizes scalar comparison cost for up to ten distinct observations. On 144 further binary tasks the optimum took 367,110 checks versus 431,633 for the learned policy and 489,057 for magnitude. Median times including replay were 2.52, 3.16 and 2.42 ms. The two objectives differ.

## Replay

The local study used Python 3.12 and NumPy 2.3.5. Native tests need a POSIX C compiler. Without a sibling AXIOM-GTC checkout, omit --gtc and the final command. Use the same review branch in both checkouts. CPU and CUDA support are optional at import.

```sh
export PYTHONPATH=src:../axiom-gtc/src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m unittest -v test_witness_search
python scripts/audit_witness_search.py --replay --gtc cpu
python scripts/bench_witness_policy.py --plan cpu
```

The audit reconstructs summaries from [per-task records](../results/witness_search/screens.jsonl.gz) and replays the seeded searches, design and binary reference. Hashes cover semantic summaries and work. Host timings vary. On a CUDA host, use WITNESS_TEST_CUDA=1 for the tests and pass --cuda to scripts/bench_witness_search.py. The optional GTC scoring backend is separate from the packed AST evaluation kernels.

Further reading includes [representative examples in synthesis](https://proceedings.mlr.press/v80/pu18b.html), [fast-weight programming](https://proceedings.mlr.press/v139/schlag21a.html), [external fast weights](https://arxiv.org/abs/2612.27029) and [action-conditioned prediction](https://arxiv.org/abs/2506.09985).

### Strict replay

Every replay checks per-task verdicts, survivor counts, arm names, recorded
order prefixes and exact comparison counts. A difference fails the audit
even if aggregate work is close. Timings are excluded. The old
`--strict-blas` option remains accepted. Replay makes no assumption about
why two hosts disagree.

The December 30 corrective diagnostic exposed a case on the same recorded
Python/NumPy versions where adaptive task 12262027 selected prefix
`(1, 23, 6)` instead of `[1, 6, 9]`. Rows 6 and 23 have identical complete
96-coordinate features but their scores on OpenBLAS 0.3.30/Haswell differed
by one ULP (`-3.6337803237641775` and `-3.633780323764177`). Matrix-kernel
lane rounding had manufactured a preference between the same mathematical
forecast. All 8,208 recorded guided choices across the 432 archived tasks
were independently checked and choose the first input-order member of
an exact-feature class. The scorer now assigns the first member's score to
all members of each exactly equal feature class before `argmax`. The
float64 path uses exact row bytes after canonicalizing signed zero, rather
than an expensive structured sort; other dtypes preserve numeric equality.
It does
not change scores of distinct feature vectors (even epsilon-close ones),
collapse candidates or weaken the exact receipt verifier. A regression
injects the one-ULP discrepancy and a distinct-feature one-ULP advantage.
This addresses that duplicate-feature mechanism, not every possible
floating-point disagreement between different feature vectors or arbitrary
future library versions. The existing recorded artifact bytes and strict
acceptance comparisons are unchanged. Core CI now enforces the full 432
row replay, not just individual witness tests; the original single-thread
configuration is retained to avoid oversubscription.

The historical rows only stored survivor counts. The new
[reference digests](../results/witness_search/survivor_sets.json) were
computed separately from the original 432 inputs at d67aeaa by testing
every grammar tree against the observations with the scalar interpreter.
For each seed the digest covers the UTF-8 bytes of Python
`json.dumps(pairs, sort_keys=True)` with default separators. Each pair is
the problem digest and all matching trees in grammar order. The running
benchmark independently verifies each arm and checks all survivor sets
for equality before computing that digest.
