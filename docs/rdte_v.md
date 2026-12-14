# RDTE V.1 — Exact interaction obstructions

The initial engine extracts multivariate Newton coefficients on complete unit-spaced integer Cartesian grids (2–4 dimensions, 2–8 points per axis). Nonzero mixed coefficients certify that the sampled table is not additive. The separable finite-difference transform constructs a polynomial interpolant without enumerating expressions. A single frozen candidate is checked on disjoint coordinates using exact rational arithmetic; additive and shifted controls must abstain.

Run:
```bash
PYTHONPATH=src python -m pytest -q src/test_scientia_x_obstruction_synthesis.py
```

This is classical Newton interpolation, not a novel mathematical primitive. It establishes neither uniqueness outside the sampled grid nor causal identification. The complete grid requirement, noiseless integer input, bounded extrapolation, and potentially large tensor-product representation are important limitations. Comparison against matched-information tensor interpolation, sparse polynomial fitting and finite-difference baselines is outstanding. The work counter counts finite-difference summands, not total runtime or bit complexity. Holdout coverage checks term activation, not independent identifiability of every coefficient. Tests are constructed, not independent scientific validation.

## Subsequent gates

1. Sparse and irregular sample recovery with identifiability/ambiguity certificates.
2. Noise-aware residual synthesis with calibrated uncertainty and held-out comparisons.
3. Structural compression and reusable operator grammar evolution, evaluated against equivalent interpolation baselines.
4. Multiple latent factors with explicit rotational and causal nonidentifiability.
5. Formal verification of applicable universal algebraic properties, not merely example fits.
6. Isolated execution budgets and full cost accounting.
7. Frozen independent families, strong matched-information baselines, and multigeneration net-benefit audits.

Do not promote claims of autonomous primitive invention or recursive self-improvement on the basis of V.1.

## V.1 sparse recovery extension

`assess_sparse(training, holdout, degree=2)` removes the Cartesian-grid requirement for exact integer data within a declared total-degree polynomial class (degrees 1–3, 2–4 coordinates, at most 256 rows per partition, coordinates bounded by 128). It fits the additive rival separately. Exact elimination returns rank, coefficients, or a nonzero nullspace witness. Inconsistent additive equations and an identified mixed model with exact frozen predictions are required for promotion. At least two surplus training equations are required. No claim is made about identification outside the declared class.

The original grid validator now checks span without materializing a potentially enormous range. CPU and elapsed time and elimination operation counts are recorded for the sparse path; these do not constitute OS isolation or complete end-to-end resource accounting. The new tests cover irregular recovery, rank deficiency, additive and inconsistent controls, and shifted holdouts. Run both test files before promotion. Noise, nonpolynomial alternatives, compression, external benchmarking, independent formal proof and resource isolation remain open. No subsequent research stage should be declared complete until validation evidence exists.

## V.1 uncertainty-aware extension

`assess_noisy` accepts irregular numerical observations with supplied known positive standard deviations. Weighted SVD fits a fixed nested additive/full polynomial pair, rejects ill-conditioned designs, and uses a chi-square difference test and training adequacy test. A single frozen full candidate faces disjoint evaluation coordinates. The predictive covariance includes both measurement variance and coefficient covariance; the candidate must pass predictive adequacy and improve on the separately fitted additive rival. The predictive chi-square reference is marginal before training selection, not a conditional post-selection calibration. The declared degree and alpha must be fixed in advance; repeated searches require multiplicity control. Guarantees rely on independent Gaussian errors, known variances and correct model assumptions. Non-Gaussian, correlated, estimated or misreported uncertainties remain unsupported. Synthetic regression cases do not establish empirical calibration. No causal claim is made.

## V.1 finite-sample block calibration

`assess_calibrated` screens pairwise interaction scores against externally fixed null predictions, with 8–16 independent blocks per partition. Within-block correlation and unknown error scales are allowed under joint central symmetry. Prespecified odd clipping limits residual influence. Exhaustive sign randomization calibrates the maximum standardized score across the fixed feature family, including dependence among features. One training-selected feature is audited on independent held-out blocks with a direction agreement gate. Tests enumerate an entire finite null orbit. This is a null-departure diagnostic, not identification of an interaction or a predictive model. An incorrectly specified additive null, nuisance estimation on evaluation blocks, cross-block dependence, asymmetric errors and adaptive reuse of the holdout invalidate the claimed interpretation or calibration. Block membership and external null provenance remain caller responsibilities. Unknown variance estimation for predictive regression, general robust inference, independent empirical calibration and hard resource limits remain open.

## V.1 nuisance-free contrasts

`assess_contrasts` removes the externally fixed null requirement for a restricted but nonparametric design. Each independent block contains four distinct corners of an axis-aligned rectangle, with two varying coordinates and all others fixed. The alternating sum annihilates arbitrary coordinate-wise additive functions without estimating coefficients. Exact rational arithmetic computes contrasts of the represented measurements before clipping and exhaustive sign calibration. Joint maximum-statistic screening and independent direction-consistent replication remain in force. This route requires rectangular experimental designs, independent centrally symmetric block errors, and prespecified clipping and alpha. It does not provide predictive uncertainty or solve irregular nuisance estimation, asymmetric noise, cross-block dependence, or causal identification. Regression tests cover cubic additive nuisance, interactions, shifted effects, and malformed rectangles. CI must pass before promotion.

## V.1 generalized exact annihilators

`annihilator.construct(points, degree=2, target=(1,1))` builds response-blind rational weights satisfying zero moments for every non-target monomial and unit moment for the target. An inconsistent dual system returns UNDERIDENTIFIED; no weights are returned. The certificate is checked exactly against the design before use. `assess_annihilator` replicates a predeclared nonzero coefficient on disjoint designs, not a whole-model prediction. Inputs are restricted to 4–64 distinct integer points, 2–4 coordinates, total degree 2–3. The method is classical linear algebra, not novel primitive invention. The returned L1 gain quantifies worst-case bounded response-error amplification but no noise inference is implemented here. Sparse pivot selection is not minimum variance or minimum support optimization. Out-of-class nuisance, asymmetric noise, cross-block dependence, predictive intervals, resource isolation, Lean verification and independent benchmarks remain open. No arbitrary nonparametric nuisance cancellation is claimed for irregular designs.

## V.1 minimum-variance annihilators

`optimal_annihilator.optimize` minimizes w^T V w under F^T w=e for the declared monomial design and positive integer diagonal variances (unit default). It constructs rational weights through the Gram system and checks primal feasibility, stationarity Vw=F lambda, and equality of primal variance and the target dual coordinate. For any feasible perturbation z, F^T z=0 and the objective difference is z^T V z, establishing a unique global optimum under the declared metric. Redundant constraints are allowed. The implementation reports pivot variance, optimized variance, L1 gain and support counts; neither L1 gain nor support is minimized. Unknown or correlated covariance, nonpolynomial nuisance, formal Lean kernel verification, hard resource limits and independent benchmarks remain open. The new tests must execute successfully before promotion.

## V.1 correlated covariance and bounded support optimization

`covariance_annihilator.optimize_covariance` accepts a declared symmetric positive-definite integer covariance matrix in input point order. Exact LDL factorization rejects invalid matrices. Rational primal feasibility, stationarity and objective equality certify the unrestricted minimum variance. Optional exhaustive subset enumeration is limited to 12 observations and 512 subsets. A minimum feasible support found within that enumeration is globally minimal in cardinality; absence of a feasible subset only excludes the enumerated sizes. The reported frontier compares the unrestricted optimum, pivot solution and subset-wise variance optima, not every feasible continuous weight vector. Global L1 minimization, covariance estimation, noninteger covariance input, OS isolation, formal Lean verification and independent benchmarks remain open. No runtime superiority or novel primitive invention is claimed. Tests must pass before promotion.

## V.1 certified robust operator optimization

`robust_annihilator.minimize_l1` uses a bounded HiGHS proposal followed by exact rational primal feasibility, dual feasibility and objective equality checks. Certified solutions globally minimize uniform bounded-error amplification; failed reconstruction returns UNRESOLVED. `minimize_spectral` accepts bounded rational covariance entries and a nonnegative rational uncertainty radius. For PSD covariance matrices within a spectral-norm ball around an SPD nominal matrix V, V+rho I attains the worst-case quadratic form for every weight vector. Exact stationarity therefore certifies the minimax solution. The uncertainty radius is supplied rather than estimated. Neither arbitrary covariance uncertainty sets nor general continuous Pareto optimization are solved. The numerical LP time limit is not OS resource isolation. Independent calibration, Lean kernel proof, scalability benchmarks and regression validation remain required.

## Parallel architecture TODOs: RME

See [RME I–VIII roadmap](rme_roadmap.md) for proof-carrying reasoning graphs, persistent recurrent mathematical state, obstruction-driven feedback, knowledge consolidation, meta-operator and strategy synthesis, governed recursive evolution and independent RSI evaluation. These are outstanding research gates. Continue RDTE V.1 remediation and validation before advancing RDTE V.2; do not treat recurrence as evidence of improvement.

## V.1 independent covariance calibration

`covariance_calibration.calibrate` uses disjoint pairs of iid bounded replicate vectors, estimating covariance by half the mean outer product of differences. An entrywise Hoeffding union bound and dimension-scaled spectral bound provide a conservative uncertainty radius with failure probability at most 2^-alpha_power. A rational ridge ensures a strictly positive nominal matrix and is included in the radius. `optimize_calibrated` forwards the calibrated set to the exact spectral minimax optimizer; out-of-bound rational representations cause abstention. Replicate independence, common distribution, declared bounds, alignment with observation coordinates, and separation from target evidence are caller assumptions. This is not arbitrary heavy-tail or dependent covariance estimation; the dimension-scaled bound can be very loose. Independent empirical coverage and cost comparisons, provenance enforcement, resource isolation and regression validation remain outstanding.

## V.1 asymmetric and contaminated block inference

`median_obstruction.assess_median` uses exact response-blind annihilators in independent blocks and order-statistic intervals for a common median of transformed block coefficients. No Gaussianity, central symmetry, known variance or finite moments are required. The binomial tail bounds coverage for independent clean estimates sharing a median; expanding order-statistic endpoints by a prespecified replacement budget preserves coverage under arbitrary replacement of up to that many block estimates. The training interval must exclude zero, then a single independent holdout interval must exclude zero in the same direction and intersect the training interval. Each interval has its own marginal coverage; joint coverage is at least 1-2 alpha by union bound, not a conditional post-selection guarantee. Individual zero-median errors do not imply a zero median after a linear combination. The common transformed median, clean-block independence, design validity and contamination budget remain assumptions; contamination of coordinates or metadata is not covered. The method is not mean inference, predictive regression, or arbitrary dependent heavy-tail covariance estimation. Exact integer rows and the existing polynomial design limits apply. Regression tests include exhaustive binomial sign counts and shifted controls. CI validation and independent benchmark coverage remain mandatory.

## V.1 heavy-tailed covariance calibration

`moment_calibration.calibrate_moments` estimates covariance from paired-product median-of-means under a declared finite fourth central moment bound M for each coordinate of the underlying iid clean replicate distribution. A paired product has variance at most 4M by Cauchy-Schwarz and the fourth-power difference inequality. Each group mean has failure probability at most 1/8 at radius sqrt(32M/group_size). Exact binomial tails account for up to c arbitrary group replacements and union bound over d^2 entries; the returned spectral radius includes the full Gershgorin diagonal shift ensuring a strictly positive nominal matrix. `optimize_moments` connects this set to certified minimax design. Insufficient independent groups or unsupported rational sizes cause abstention. The bounds are conservative; unknown fourth moments, infinite fourth moments, dependence across groups, arbitrary contamination of design or metadata, and general predictive inference remain open. Input integer limits are engineering limits, not a population bounded-support assumption. Fixtures are deterministic checks of arithmetic and replacement behavior, not independent empirical coverage experiments. The tests must pass before promotion.

## V.1 dependence-aware coefficient inference

`dependent_obstruction.mean_interval` accepts a prespecified marginal variance ceiling V and absolute covariance ceilings C_h for every nonzero lag of an ordered sequence of block coefficient estimates. The variance of their mean is bounded by (n V + 2 sum_h (n-h) min(V,C_h))/n^2. Chebyshev and upward rational rounding give a conservative marginal interval without Gaussianity, symmetry or independence. `assess_dependent` combines exact design-specific annihilators with these intervals on disjoint partitions. Cross-partition dependence is allowed; joint coverage is bounded by a union bound, not an independent replication or conditional post-selection guarantee. The target, sequence order, envelopes and alpha must be prespecified. Envelopes must bound the transformed estimates, not merely raw sensor errors. No data-driven estimation of covariance envelopes, contamination resistance in this mean path, predictive uncertainty, or unrestricted dependence inference is claimed. Full correlation removes the usual sample-size variance reduction; tests cover this case, partial dependence, interval rounding, shifted controls and abstention. Independent empirical calibration and CI validation remain required.

## V.1 automatic dependence calibration

`dependence_calibration.calibrate_dependence` uses independent identically distributed bounded replicate trajectories, paired differences and simultaneous entrywise Hoeffding bounds to construct marginal variance and lag-wise absolute covariance envelopes. The maximum over all coordinate pairs at each lag avoids requiring stationarity. Universal bounded-support variance and covariance ceilings and upward rational rounding preserve coverage. `calibrated_mean` combines the random envelope with the existing Chebyshev interval; on the simultaneous calibration event the radius dominates the fixed true-covariance radius, so the unconditional failure probability is at most the sum of calibration and inference error probabilities. This does not require independence between the target and calibration for the union-bound argument, but replicate trajectories themselves must be iid, coordinate ordering and covariance must match, and target coordinates must share a common mean. This is inference for supplied transformed integer coefficient sequences, not yet integrated raw-observation provenance or arbitrary dependent heavy-tail calibration. Bounds may be very conservative. Independent empirical coverage, predictive inference, formal proof and regression execution remain required.

## V.1 robust predictive calibration

`predictive_calibration.predict_intervals` accepts a prespecified frozen polynomial predictor, separately supplied labeled calibration observations and unlabeled query points. Exact rational absolute residuals and split-conformal order-statistic ranks yield marginal finite-sample prediction coverage under exchangeability conditional on training. The rank is increased by a prespecified replacement budget c, dominating the clean quantile after up to c arbitrary score replacements. A rank beyond sample size returns UNRESOLVED. A supplied total variation bound on the joint clean calibration-and-single-target score law relative to an exchangeable reference law increases the marginal failure bound additively. This is not a bound merely on an unconditional target marginal unless further assumptions justify the joint bound. Coverage is per exchangeable random query, not simultaneous across all queries or conditional at a fixed feature value. Predictor freezing and calibration provenance are caller assumptions; hashes record content but do not enforce partition separation. No automatic shift estimation, general dependent conformal prediction, adaptive calibration reuse, model fitting or independent empirical coverage is claimed. Tests cover exact rank counts, replacement robustness, prediction arithmetic and abstention. Regression execution and independent benchmarks remain mandatory.

## V.1 simultaneous prediction and continuous tradeoffs

`batch_prediction.predict_batch` calibrates maximum absolute residuals over equal-size exchangeable batches, yielding simultaneous marginal coverage for one future random batch. Arbitrary within-batch dependence and a declared whole-batch replacement allowance are supported. A joint-law TV allowance adds to the reference failure bound. Fixed-feature conditional coverage, arbitrary shift estimation, repeated adaptive use and enforced provenance remain open.

`continuous_tradeoff.optimize_tradeoff` minimizes half the declared SPD covariance quadratic form plus a positive rational L1 penalty subject to exact moments. SLSQP supplies an active-set proposal; rational elimination reconstructs a candidate and exact primal feasibility and subgradient stationarity certify global unique optimality. Failed numerical proposals or noncertifiable dual choices cause abstention; no completeness guarantee. This yields supported variance/L1 Pareto points, not a complete continuous frontier or globally minimum cardinality. Numerical iteration caps do not enforce OS resource isolation. Independent coverage, scalability, competitive benchmarks and Lean verification remain open. Both regression suites must pass before promotion.

---

## Companion RDTE V / GICO-X research (from PR #40)

The following complementary geometry, inverse-decoder and prediction work is retained alongside the V.1 obstruction and calibration track. Gate numbering is local to each track; neither establishes autonomous primitive invention or scientific superiority.

### Finite geometric information and obstruction pilot

This opt-in pilot is inspired by OpenAI's November 24 manuscript, *Euclidean
geometry in the asymptotic spectrum of tensors*. It does not implement its
general asymptotic spectrum, prove its theorems, or identify geometric prices
with hardware costs. The previous RDTE methods and default portfolio remain
unchanged.

### Exact scope and contracts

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

### Finite search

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

### Remaining research gates (do not promote on these pilot results)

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


### Follow-up to the RDTE III/IV limitations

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


### Compositional rank spectrum and bounded geometric proposals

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


### Matched calibration comparator and APEDP bridge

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


### Stronger finite optimization baselines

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

## V.1 pinned predictive protocol

See [pinned prediction protocol](rdte_v_pinned_prediction.md) for opt-in commitment and declared sampling-unit checks. Authentication, chronology, single-use authorization and actual data separation remain external gates.

## V.1 signed evaluation integration

See [signed evaluation integration](rdte_v_signed_evaluation.md). External data access control and independent trust anchors remain required.

## V.1 signed trust-policy audit

See [signed trust-policy audit](rdte_v_evidence_trust.md). Offline rotation and revocation replay do not yet change the live release broker.

## V.1 governed evidence journal

See [governed evidence journal](rdte_v_governed_evidence.md) for opt-in live policy enforcement under a trusted current-view provider and a single authoritative database. External release coordination remains a gate.

## V.1 shared release authority

See [shared release authority](rdte_v_release_authority.md) for the opt-in single-domain coordination model and explicit external deployment gates.

## Tensor geometry follow-up

See [tensor-geometric reasoning integration](tensor_geometry_integration.md) for the existing finite GICO-X inventory and TG-01–10 acceptance criteria. These proposed extensions do not establish the full asymptotic tensor spectrum or change the RDTE V.1 promotion gate.
