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
