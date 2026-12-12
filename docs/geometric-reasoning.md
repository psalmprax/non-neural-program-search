# Geometric reasoning for non-neural program search

This is an implementation plan and a record of experiments on revision `1d9f6e8`. The pilots used generated problems, five examples per bit-vector task and one machine. They measure particular search strategies. They do not establish an overall speedup on new problem families.

## Implementation assessment

The initial code review rated revision `1d9f6e8` **7/10**. This is a judgment about the implementation, separate from the measured benchmark scores. The strongest parts are the native search, symbolic checks and experiment selection. The largest gaps are the cost of constructing candidates before applying budgets, the risk of accepting a fit on too few observations, and limited transfer of verified operations between problems.

The long-term goal is a system that can discover an operation, establish when it applies and reuse it on a new family of problems. The first release connects two pieces of that plan to the codebase. The 64-bit engine uses projections to reject impossible partners, and SCIENTIA-X can infer a missing polynomial term. Experiment selection across domains and learning reusable abstractions are later stages.

## What the engine can already do

The Python search in `src/nnps/search.py` groups states by outputs on examples. The native engine in `src/xe.c` interns output columns. With partner lookup enabled, it can also work backwards from the target for XOR, addition and both orders of subtraction in the 32-bit and 64-bit domains. In `src/scientia_x/core.py`, the hypothesis archive ranks experiments by expected information per cost. The polynomial verifier in `src/scientia_x/verification.py` and the bit-vector solver in `src/superopt.py` provide different ways to check answers.

For a concrete example, a candidate x² returns (1, 4, 9) for x = 1, 2, 3. Subtracting this from the target (2, 5, 10) gives (1, 1, 1). Looking up that column suggests adding the constant 1. This shortcut depends on the operations available in the language. On inputs 0 and 1 alone, x + 1 and x² + 1 agree. Querying 2 distinguishes them. Only an independent specification or proof can justify a claim of equivalence beyond the observations.

## First implementation — a filter for 64-bit partners

For each output column, compute two projections. One is a weighted sum modulo 2⁶⁴. The other XORs individually rotated words. Addition and subtraction commute with the first projection. XOR commutes with the second. Apply the same inverse operation to the projected target and candidate to calculate the required partner signature.

Use two membership bitmaps of 2¹⁹ bits each, 128 KiB in total per active search context. Seed the filter with input columns and insert each new column before querying, so a value can be its own partner. Clear both maps for each task. A missing bit rules out the partner. A set bit can be a collision, so retain the original full lookup, dependency budget and final execution check. An exact match on examples is still subject to the usual verification step.

Partner lookup remains opt-in. The filter runs by default when 64-bit partner lookup is enabled. Use `engine.set_partner_projection(False)` for a comparison against unfiltered lookup. This switch controls only the filter. Search results report `projection_checks` and `projection_rejections`. Other domains bypass the filter.

### Measured prototype results

The 1,500 tasks comprised 1,000 three-instruction and 500 four-instruction reference programs. Each run allowed 250,000 counted executions per task. The times below are median native search CPU totals over three runs with alternating order. They exclude verification and question selection.

| Strategy | Counted executions | Search CPU | First programs proved equivalent |
| --- | ---: | ---: | ---: |
| Partner lookup disabled | 82,456,244 | 9.00 s | 883 |
| Exact partner lookup | 59,862,572 | 11.55 s | 906 |
| Exact lookup with prototype projection | 59,862,572 | 7.11 s | 906 |

The prototype avoided 28,380,596 of 29,951,372 full probes. It matched unfiltered lookup on every program and search outcome, including 500 extra stress cases. Enabling partner lookup itself changed the search order. It gained 54 proved solutions and lost 31. The execution counter excludes inverse probes. Use both CPU and correctness to decide which strategy to run.

### Run the integrated comparison

Run this from the repository root with Python, NumPy and GCC available.

```sh
PYTHONPATH=src python3 scripts/bench_partner_projection.py --repeats 3
```

The script regenerates the 1,500 cases from five fixed seeds and checks the search results, excluding elapsed time and filter counters. It fails on a mismatch. A separate three-pass replay of the integrated build against the saved programs gave medians of 11.77 s without the filter and 7.12 s with it. These timings depend on the machine. The comparison uses execution limits because a wall-clock cutoff can stop the two strategies at different points.

For applications using `xe.Engine(voc_b64)`, call `engine.set_partner(True)` to enable lookup. Settings belong to the current native context. The default build shares settings between engines loaded from the same library. Use a reentrant context for independent settings.

## Second implementation — residual polynomial proposals

`ResidualExpressionProposer` is an optional SCIENTIA-X proposer. It accepts the same training problem, evaluation budget, seed and optional work budget as the other proposers. The existing portfolio is unchanged. With `src` on the Python import path, try the example below.

```python
from scientia_x import DiscoveryProblem, ResidualExpressionProposer

problem = DiscoveryProblem(
    "offset", ("x",), ({"x": 1}, {"x": 2}, {"x": 3}), (2, 5, 10)
)
batch = ResidualExpressionProposer().propose(problem, budget=100, seed=7)
best = batch.candidates[0]
print(best.expression, best.training_mse, best.metadata["search"])
```

The result is `(1 + (x * x))` with zero training error. The search evaluates 41 expressions and makes four probes. Each probe costs three static nodes per row for the target, leaf and operator. The evaluation limit counts forward expressions. The work limit includes successful and unsuccessful probes. Candidate metadata records the cumulative probe count at discovery.

The proposer stops at the first exact training fit or a budget limit. It can also return partial candidates when no exact fit exists. Each distinct training column retains one representative. A five-node binary expression always combines a leaf with a three-node subtree. For that last combination, the proposer checks inverse addition and both orders of subtraction, then scans products. If intermediate values exceed the safe integer range or include fractions, it also scans sums and differences to handle floating-point rounding. Use fresh observations or a formal checker before accepting a candidate. The original exhaustive proposer remains available when multiple expressions with identical observations are needed.

The integrated proposer recovered all 112 five-node targets. The polynomial checker proved each selected expression equivalent to its reference. Inverse lookup found 70 and forward evaluation found 42.

### Equal work limits

Run `PYTHONPATH=src python3 scripts/bench_residual.py` from the repository root to regenerate this table.

The comparison below uses one task per distinct polynomial from the five-node grammar, evaluated on every pair in {−2, −1, 0, 1, 2}². Both proposers use the same constants and operations, a 2,000-expression ceiling and the indicated work limit per task. The score counts the top-ranked candidate only, checked against the reference by polynomial equivalence. The work unit is one syntax-tree node on one training row. It does not measure elapsed time.

| Work limit | Exhaustive | Residual |
| ---: | ---: | ---: |
| 1,250 | 12 | 14 |
| 2,500 | 12 | 19 |
| 3,750 | 22 | 25 |
| 5,000 | 25 | 77 |
| 7,500 | 25 | 102 |
| 12,500 | 30 | 112 |
| 25,000 | 45 | 112 |

At 1,250 units, four targets were solved only by exhaustive search. Enumeration order and reuse of identical columns both contribute to the results. The table measures the combined proposer, while the separate prototype comparison below isolates inverse lookup against a baseline that already caches columns.

## Evidence for the next stages

- **Residual search.** For integer polynomials over x, y, −1, 0, 1 with addition, subtraction and multiplication, both methods recovered all 112 functions up to five nodes. Counting forward attempts and inverse probes, work fell from 18,024 to 6,766. For the separate seven-node prototype, all 555 functions were recovered and work fell from 611,985 to 267,340. Median CPU fell from 21.7 to 20.4 ms and from 657 to 574 ms respectively. The baseline already reused output vectors. The seven-node prototype extends beyond the current exhaustive proposer's five-node limit.
- **Proof and repair.** With partner lookup enabled, 70 programs passed 60 unseen examples and still had counterexamples. Of 468 refuted programs, a second search with one extra random observation repaired 47. A random bit change repaired 4. A solver counterexample repaired 172. Each retry had the same cap, though counterexample retries consumed more executions overall. This method requires access to a formal target.
- **Choosing a question without a target formula.** On a separate 1,500 tasks across five seeds, every policy shared the same candidate set and ranking, with up to 500,000 executions per task. Random input produced 904 verified solutions, input novelty 918, maximum disagreement over 32 sampled inputs 943, and a solver query separating competing candidates 960. The solver policy fell back to sample disagreement when it found no witness. Each policy requested at most one label. An empty candidate set counted as failure. The target implementation supplied labels and independently judged results. Solver costs were additional.
- **Arithmetic reasoning.** Across both trials, 28 distinct comparisons timed out in the original checks. A follow-up using exact modular identities, solver checks and concrete inputs established 21 equivalences and refuted 7. These resolutions are included above. A timeout alone must remain unresolved.

## Roadmap and acceptance criteria

1. Keep the 64-bit comparison as a regression check. Extend measurement to larger searches, recording peak memory and CPU separately. Validate any extension to another domain against its own arithmetic.
2. Compare the five-node residual proposer against the existing portfolio at equal work budgets. Evaluate deeper expressions and noisy tasks before making any change to automatic allocation.
3. Connect the hypothesis archive to candidate disagreement. Use solver counterexamples when a reference specification exists. Otherwise request an observation that divides competing hypotheses and record its cost. Preserve alternatives that only agree on current samples.
4. Use UMSD canonical forms to detect valid symmetries and mine reusable subprograms. Record the domain, assumptions, proof and cost for each learned operation. Check transfer on unseen families and replay old tasks to catch regressions.
5. Compare against strong baselines on held-out families, noisy inputs and larger programs. Track proved solutions, false accepts, abstentions, time, peak memory and observations. A tenfold reduction in evaluations at equal correctness is a research goal.

## Active polynomial discovery

```python
from scientia_x import DiscoveryProblem, PolynomialDiscovery

search = PolynomialDiscovery()
task = DiscoveryProblem("area", ("x",), ({"x": 0}, {"x": 1}), (0, 1))
x = ("var", "x")
square = ("mul", x, x)
measured = search.solve(task, oracle=lambda row: row["x"] ** 2, max_nodes=3)
proved = search.solve(task, reference=square, max_nodes=3)
assert measured.observations[0].point == (2,)
assert proved.observations[0].kind == "counterexample"
assert proved.status == "VERIFIED_EQUIVALENT"
```

Both runs distinguish the identity from squaring. An optional `experiments`
pool lets the search minimize expected remaining candidates under a uniform
prior. Without a pool it constructs a witness for two disagreeing polynomials.
The verifier supplies a difference polynomial after a failed proof. Each
observation removes every conflicting candidate.

Reuse the same search instance across tasks. It binds proved operations to
new variable names and counts each instance as one leaf. Returned programs
expand those leaves for independent verification. A finite fit alone never
teaches an operation. Transfer assumes compatible arithmetic and units.
The search covers integer examples, addition, subtraction and multiplication.
It prunes equal polynomial normal forms before growing larger expressions.
Check `truncated` for exhausted enumeration budgets and `status` before using
the first surviving program.

## Lessons from Sophontic AI

The [interview](https://www.youtube.com/watch?v=4S8I22ybG2c&t=147s) and [demo](https://www.youtube.com/watch?v=DiklpJYqHH8&t=1146s) discuss learned representations and paired evaluation. The [public scorer](https://github.com/SophonticAI/Geometric-Reasoner-124M/blob/df9caf53b5a0f43f6fa61e9fd96b1a74fd497b60/perturbation_paradigm/scoring.py) asks for both answers to be correct. Include changes that should alter the answer and changes that should preserve it. Also construct deliberately wrong implementations that each test must reject, as in [QSD's operator checks](https://github.com/SophonticAI/Quantitative-Symbolic-Dynamics/blob/main/qsd/cells.py#L2070).

A post hoc diagnostic on the [released MiniBench data](https://github.com/SophonticAI/Geometric-Reasoner-124M/tree/df9caf53b5a0f43f6fa61e9fd96b1a74fd497b60/demo/data) achieved 3,000 of 3,000 pairs using property polarity and the position of the first person's class in comparisons. It failed three new control pairs. This shows a shortcut in those templates. It does not reveal which strategy the trained model used. Include irrelevant matching clauses, intermediate nodes and changes to internal links in future controls.

On the shared 300 level-ten pairs in the published data, the recorded Sophontic model passed 300 and the Astra comparison passed 250. All 50 differences came from the D2 family. Checking whether the sentence containing “both” was negated solved all 500 D2 pairs across levels. These numbers come from re-scoring published outputs. No model was retrained or run.

The optional diagnostic runs with Node.js 18 or newer. Run `node scripts/sophontic_check.mjs /path/to/demo/data` on a local copy of the pinned release or `node scripts/sophontic_check.mjs --fetch` to read three public data files from GitHub. It checks each file's size and SHA-256 digest before scoring. The shortcut receives one prompt at a time and has no access to the other prompt, the reference answer or family metadata.

[Metric Program Synthesis](https://arxiv.org/abs/2206.06164) explores similarity and repair. [Oriented Metrics for Bottom-Up Enumerative Synthesis](https://arxiv.org/pdf/2511.02491#page=23) reports 718 of 730 problems solved versus 697 for its baseline using combined pruning and learning. Neither paper measures this repository.
