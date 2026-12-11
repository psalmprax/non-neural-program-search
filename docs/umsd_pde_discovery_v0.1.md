# UMSD-PDE-002 — Holdout-tested sparse PDE RHS discovery

**Status:** implementation prototype with synthetic analytic regression tests; not yet merged or benchmarked against an external PDE-FIND implementation.  
**Research track:** Universal Mathematical Structure Discovery (UMSD)  
**Design date:** 10 December 2026

## Objective

Move from a symbolic PDE vocabulary to a first data-conditioned equation proposer. Given sampled values of a target time derivative and a declared set of field jets, search for a sparse right-hand side

\[
 u_t \approx \sum_{j=1}^{p} \xi_j\,\theta_j(u,\nabla u,\nabla^2u,\ldots),
\]

where each \(\theta_j\) is a constant, a candidate jet, or a commutative product of candidate jets.

The first version uses sequentially thresholded least squares (STLSQ) over an explicitly bounded polynomial library. It is PDE-FIND-inspired, but it is not claimed to reproduce the full PDE-FIND method or to outperform published baselines.

## Input contract

The caller supplies:

- Declared independent variables, dependent fields, and one time variable.
- A target jet that must be the first time derivative of a declared field.
- Explicit candidate jets. Candidate jets cannot contain time derivatives, which prevents direct target leakage.
- One-dimensional, finite numeric arrays for each required jet, all with the same sample count.
- Explicit, disjoint training and held-out test row indices.

This is deliberately *not* a raw-video or raw-grid pipeline. Derivative estimation is an upstream operation and must be fixed identically when comparing methods. The algorithm cannot compensate for biased or noisy derivative estimates.

## Candidate library

For the selected candidate jets \(z_1,\ldots,z_q\), the library contains the constant and all commutative monomials through the requested degree \(d\):

\[
 \Theta = \{1\}\cup\{z_{i_1}\cdots z_{i_k}:1\leq k\leq d,\ i_1\leq\cdots\leq i_k\}.
\]

The number of columns is

\[
 1+\sum_{k=1}^{d}\binom{q+k-1}{k}.
\]

A hard term budget is checked before the feature matrix is allocated. The caller chooses the primitive jet set; the search does not silently expand derivative order or invent unbounded operators.

## Numerical procedure

1. Build the declared feature matrix from the supplied jet samples.
2. Scale each nonzero feature by its training-split root-mean-square magnitude.
3. Fit ordinary least squares on training rows only.
4. Iteratively remove coefficients whose scaled magnitude is at or below the declared threshold, refitting on the retained support.
5. Check the rank and condition number of the selected training design.
6. Refit coefficients only on the training data and evaluate RMSE on the untouched holdout rows.
7. Return a result with numerical coefficients, train/test errors, candidate count and scope metadata.

The test split is not used to select the support, tune the threshold, or refit coefficients.

## Fail-closed outcomes

- `RECOVERED_ON_HOLDOUT`: selected sparse model passes the configured held-out relative-RMSE threshold.
- `FIT_NOT_VALIDATED`: a model was fit, but held-out prediction misses that threshold.
- `NO_SPARSE_MODEL`: thresholding removes every term.
- `UNRESOLVED_BUDGET`: the declared library exceeds its term budget.
- `UNRESOLVED_IDENTIFIABILITY`: the selected training design is rank-deficient or too ill-conditioned.
- `UNRESOLVED_NUMERICAL`: a numerical solve or feature construction fails.

A passing status is predictive evidence only for the supplied samples and regime. It is not an exact differential-polynomial identity, proof of global validity, proof of uniqueness among all possible operators, or evidence that the underlying physical law has been discovered.

## Initial tests

The tests use an analytic two-wavenumber solution of a constant-coefficient advection–diffusion equation,

\[
 u_t=-c u_x+\nu u_{xx}.
\]

Training rows come from earlier times and holdout rows from later times. The known coefficients are checked against the recovered coefficients. Additional tests cover collinear candidate jets, held-out mismatch, library-budget exhaustion, zero target, overlapping train/test indices, time-derivative leakage and non-finite observations.

These are software contract tests on synthetic data. They are not an empirical benchmark, real measurement validation, or evidence of superiority over PDE-FIND, SINDy, sparse regression, neural operators or solver baselines.

## Known limitations

- Derivatives are assumed supplied; no finite-difference, spectral, smoothing, weak-form or automatic differentiation estimator is included.
- STLSQ is a heuristic sparse support selector. It does not enumerate every sparse support and does not guarantee a globally optimal model.
- No bootstrap support stability, noise robustness, measurement-error model, or uncertainty interval is implemented yet.
- No variable coefficients, coordinate-dependent forcing, divergence/flux parameterization, non-polynomial reaction terms or latent fields.
- No spatial boundary or initial-condition model, irregular-grid handling, mask treatment, or weak/distributional solution semantics.
- The current implementation is for one target time derivative at a time; it does not yet jointly discover coupled systems or conservation laws.
- Numeric floating-point coefficients must not be silently promoted to exact rational coefficients or sent to the exact identity checker as if they were proven.

## Next experimental gates

1. **Freeze a small suite:** advection–diffusion, heat, Fisher–KPP/logistic reaction–diffusion, Gray–Scott and a fluid benchmark with explicit train/test regimes.
2. **Derivative parity:** fix the same derivative estimator and samples for every method; measure derivative error separately from equation-selection error.
3. **Matched baselines:** compare against a reproducible PDE-FIND/STLSQ implementation, SINDy where applicable, and a simple least-squares baseline under identical candidate libraries, splits and compute budgets.
4. **Noise and resolution sweeps:** vary observation noise, grid spacing, trajectory count and derivative estimation while freezing seeds and protocols.
5. **Support stability:** use independent trajectories and bootstrap/resampling to test whether selected operators persist.
6. **Independent referee:** reconstruct the candidate in the exact differential-polynomial grammar only after coefficient rationalization is separately justified; verify the symbolic identity and report the gap between numerical evidence and exact proof.
7. **Forward test:** integrate the proposed PDE with an independent numerical solver and test on unseen initial conditions and longer rollouts.

No superiority claim is allowed unless the pre-registered matched experiments support it across the declared regimes.
