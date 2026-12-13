# RDTE V / GICO-X — finite geometric information and obstruction pilot

This opt-in pilot is inspired by OpenAI's November 24 manuscript, *Euclidean
geometry in the asymptotic spectrum of tensors*. It does not implement its
general asymptotic spectrum, prove its theorems, or identify geometric prices
with hardware costs. The previous RDTE methods and default portfolio remain
unchanged.

## Exact scope and contracts

* Planar integer coordinates, 32 points, absolute coordinate <= 1e6. Monotone
  chain hull; outward square-root intervals use integer arithmetic. For a
  shared label of dimension 2^b, price is b times half the hull perimeter.
  A segment has width equal to length and a point has width zero. Output is
  an integer interval in millionths. Non-power-of-two dimensions, real input
  intervals and higher-dimensional mean widths are not implemented.
* Integer tensors over Q: 2–6 axes, each 1–8, at most 4096 cells. Exact
  rational flattening ranks on every bipartition. A local linear restriction
  cannot increase any such rank. Failed inequalities are obstructions;
  passing them is NOT a feasibility claim. The constructive witness checker
  accepts bounded integer local maps, not a complete restriction search.
  This is finite tensor algebra, not a new asymptotic spectral point.
* Network resources are products of shared-label tensors, each with a power
  of two dimension. Each crossing edge contributes rank 2^b; noncrossing
  edges contribute rank one. Any local-linear contraction has target cut rank
  at most 2 raised to the sum of crossing bits. This is a declared model,
  excluding arbitrary algorithms, nonlinear operations and other resources.
  Given target cut demand d, every admissible resource vector has sum of
  crossing capacities >= d. Use ceil(log2(rank)), with zero demand for rank
  zero. Each cut counted once, with site zero on its chosen side.
* Let c_e be the outward lower cost of one edge bit and lambda_C nonnegative
  cut multipliers. If sum of lambda_C for cuts crossed by e <= c_e, then
  sum(c_e b_e) >= sum(lambda_C d_C) for all feasible bit vectors. This
  follows by summing the capacity inequalities. Greedy dual multipliers are
  only a feasible certificate, not an optimal dual. Lean checks the finite
  arithmetic implication using omega, with axiom audit; it does not prove
  the rank or hull theorem nor the Python implementation.
* Receipts bind input shapes/values, cut ranks, geometry and dual weights.
  Save the JSON and its independently retained SHA-256 pin; replay recomputes
  the mathematical checks. A pin is integrity, not authentication. There is
  no automatic cache promotion or cross-workload transfer.

## Finite search

The experimental planner enumerates up to eight allowed hyperedges with
binary capacities for a common binary label target. It prunes only when a
cut capacity fails or the rounded upper-price objective cannot improve an
already checked incumbent. It explicitly contracts a fixed equality-map
witness on every accepted candidate. It minimizes that discrete upper-price
objective, not necessarily the exact irrational price. Disconnected
instances may have no witness. The pair-only subcase has a strong baseline:
Kruskal's minimum spanning tree minimizes the same objective. The exhaustive
baseline checks every candidate. Neither proves general-purpose representation
invention. Timings include rank/price setup within the search, but exclude
external process startup and persistent storage.

Run from repository root:

    PYTHONPATH=src python -m pytest -q src/test_scientia_x_gico.py
    PYTHONPATH=src python scripts/bench_gico.py

CI requires Lean 4.24.0 and checks the arithmetic dual, exact optimum
agreement with enumeration and the matched pair-only MST baseline. The
hyperedge search has more resource types, not an equal-information speed
comparison against pair-only MST. All cases are constructed.

## Remaining research gates (do not promote on these pilot results)

| Gate | State and next requirement |
| --- | --- |
| V.1 planar primitives | Implemented; higher-dimensional rigorous width outstanding |
| V.2 shared information prices | Integral bits only; extend interval arithmetic and prove normalization |
| V.3 local restriction | Bounded integer witness checking; general search outstanding |
| V.4 spectral obstruction | Exact finite flattening ranks; spectrum/direct-sum-compatible invariants outstanding |
| V.5 lower bounds | Conditional hyperedge-capacity dual; no physical cost theorem |
| V.6 geometry-guided search | Binary label pilot; no default portfolio change |
| V.7 information sharing | Finite equality-map network; benchmark against MST and other strong solvers |
| V.8 obstruction memory | Pinned replay receipts; durable verified library and transfer outstanding |
| V.9 recursive geometry | Outstanding: invent geometries/operators beyond fixed grammar |
| V.10 independent comparison | Outstanding: unseen tensor families, matched resources, independent review |

The RDTE III matched lookup baseline and RDTE IV interpolation baseline
remain superior on their reported measurements. Geometry does not magically
remove those disadvantages. RDTE III needs end-to-end amortization and
matched verified lookup/hybrid baselines (including beyond-table inputs).
RDTE IV needs blocked/extrapolation and independent experimental data,
predeclared uncertainty, interpolation as a prediction baseline and separate
structure-identification metrics. The nondefault APEDP integration test
requires an actual external checkout. Provenance, whole-system metering,
independent replication, unrestricted representation invention and sustained
RSI remain open. No claims of new physics, ABC proof, or universal complexity
lower bounds follow from this pilot.


## Follow-up to the RDTE III/IV limitations

Higher-dimensional width bounds are now available for 1–8 integer
coordinates: normalized width is at least the diameter and at most the
length of a spanning tree (the hull lies in a translated edge zonotope).
These are conservative bounds, not exact 3D/ND mean width.

The opt-in operator option {"decoder":"bracket"} replaces doubling from
one by an integer leading-term root hint, checked exponential bracketing
and exact forward equality. Newton iterations and forward probes are
charged. Default legacy behavior and its replay are preserved. Compare both
modes with the same checked calibration library, including an out-of-prefix
task; prefix lookup remains a legitimate stronger baseline in range. No
promotion by search-work count alone.

The blocked_prediction module explicitly separates a structural verdict from
a point predictor. Three contiguous internal gaps select between linear,
PCHIP, smooth and (when supported on all splits) joined predictions using
training only. The final candidate is frozen before evaluation. The predictor
refuses extrapolation. RDTE IV's two published sweeps are tested on two
predeclared contiguous interior gaps each. Report every comparison even
when the selected predictor loses, and never interpret this retrospective
test as independent replication or calibrated uncertainty. The benchmark
records work, elapsed and CPU times and replays all accepted operator
certificates and blocked prediction reports.

    PYTHONPATH=src python scripts/bench_rdte_limits.py

These additions address concrete algorithmic and evaluation gaps. They do
not establish net savings versus verified calibrated lookup, extrapolation
accuracy, or general scientific superiority.


## Compositional rank spectrum and bounded geometric proposals

SpectrumMemory stores exact leaf tensors and their complete cut profiles.
For each fixed cut, rank is multiplicative for sitewise tensor products,
additive for sitewise direct sums, and monotone for local linear maps.
These familiar spectral points are not a construction of the manuscript's
full Euclidean spectrum. The library evaluates expressions composed of
verified leaves without materializing the result. For example, a rank-two
leaf raised to power 63 cannot restrict to its power 64: exact ranks are
2^63 and 2^64. This is a finite-power impossibility and necessary rate bound
within the local restriction model, not an upper bound on general algorithm
runtime. Explicit materialization tests check small sum/product cases.
A two-pair example also refutes direct-sum additivity of the geometric mean
of cut ranks. Archive reload rechecks every rank; no trust in stored flags.

synthesize_label_network proposes a binary shared-label network by
constructing allowed site subsets and selecting least geometric upper price
per newly merged component. It checks a full equality-map witness. Pair-only
is Kruskal; hyperedge selection is a heuristic and must report its gap
against exhaustive search on the same candidate set. This is a bounded
proposal mechanism, not autonomous invention of mathematical languages.
The tests deliberately retain both exact and approximate cases.

    PYTHONPATH=src python -m pytest -q src/test_scientia_x_gico*.py
    PYTHONPATH=src python scripts/bench_gico.py

This partially addresses V.8 and V.9 with reusable compositional obstruction
knowledge and bounded proposals. General tensor restrictions, asymptotic
spectrum discovery, verified transfer to external tensors, independent
workload families, metered whole-system costs and sustained recursive
geometry remain unresolved.


## Matched calibration comparator and APEDP bridge

The limitations benchmark now shares the same Lean-verified calibration
library with independently implemented dense latent prediction baselines.
One uses a 0..1024 prefix; another combines the prefix with exact monotone
binary decoding up to 1e6. Both freeze the first exact training fit and
repeat successful predictions. This compares information-matched predictive
work, but RDTE still emits richer AST/replay certificates. Charge prefix
construction, shared proof setup and all predictions separately; do not
infer long-term amortization from one constructed batch.

A dedicated workflow checks out the public psalmprax/science repository at
5ad5bb228d682bf1c184fe7d60c26685f8c65c86, validates the actual import
location and commit, and requires the previously skipped VTX wave control
to execute rather than skip. It does not modify APEDP or disable its gates.
This is one pinned integration case, not full APEDP-X independent referee
integration. The result is not claimed before the job completes.


## Stronger finite optimization baselines

optimize_label_network performs exact dynamic programming on the connected
component partition (at most Bell(6) = 203 states). Any connected hyperedge
set contains a sequence of strict component merges reaching connectivity;
nonnegative prices permit removal of all redundant edges. The DP therefore
minimizes the same rounded upper-price objective as exhaustive search in
the binary shared-label equality-map model. Check the final contraction.
It does not optimize general tensor networks or exact irrational prices.

search_restriction searches a finite user-supplied grammar of integer local
maps (at most 16 per site) on bounded general tensors. The optional rank
screen rejects a partial contraction if a target cut rank exceeds the
current one. The cold comparison enumerates the same grammar in the same
order with the same contraction cap. Separate rank and contraction counters
and actual CPU timings expose pruning overhead. An exact leaf witness is
checked independently. NO_WITNESS_IN_GRAMMAR excludes only the specified
finite grammar, OBSTRUCTED excludes all local linear maps under the cut
model, and resource exhaustion is unresolved. The benchmark includes
rank-compatible failures rather than equating a passed rank screen with
feasibility. No claim of superiority on arbitrary tensors follows.
