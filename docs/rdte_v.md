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
