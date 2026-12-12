# RESIDUAL-ABLATION-002: bounded lazy canonical search

Development extension of RESIDUAL-ABLATION-001, not a held-out trial. No production proposer defaults change.

## Addressed limitations

Search constructs only the next required combination, keeps one minimum-size AST per exact integer polynomial normal form, and supports up to 11 AST nodes, two variables, constants -1/0/1 and +,-,*. All lower layers are generated before final-layer inverse lookup. Both forward and inverse arms share those layers, operator order and the same attempt limit. Each leaf, combination, index insertion and inverse probe is charged one attempt; these are not equal CPU operations. Addition and both subtraction directions are inverted; multiplication remains a forward scan. The index stores all distinct exact polynomials per observed column, not one representative. Thus two mathematically different polynomials agreeing on sparse observations are not merged. For full exact search, completeness refers only to the compatible set in this declared grammar; the inverse arm need not generate incompatible final-layer polynomials. First-fit and truncated results explicitly set complete=false. Minimal-size canonicalization preserves the <=N polynomial grammar by replacing subtrees with equivalent minimum-size representatives.

Inputs can be bounded exact integers or rationals. A nonzero rational tolerance supports deterministic interval compatibility in the forward arm; exact inverse mode rejects a nonzero tolerance rather than silently dropping noisy candidates. This is not a stochastic likelihood, calibrated uncertainty or a noisy scientific discovery proof. All returned fits are provisional; only the separate reference verifier can establish equivalence to a specified target. No reference expression enters search.

## Local reference prototype

Local prototype tests on 49 grid points for two variables recovered the following selected development targets, checked on a separate seven-by-seven grid. For polynomials of degree at most six per variable, that grid distinguishes them exactly. Three fresh worker processes per arm and size, 100000-attempt cap, 512 MiB virtual address-space cap and 60 CPU-second cap:

| Nodes | Target | Forward attempts | Inverse attempts | Forward median CPU ms | Inverse median CPU ms |
|---:|---|---:|---:|---:|---:|
|7|x²+y²|2605|1081|7.20|1.01|
|9|x²+y²+1|5995|4294|21.39|13.34|
|11|(x²+y²)x²|58528|23907|312.59|156.03|

These measurements are from the local prototype before final input-validation and reporting changes, not from the committed production-verifier benchmark. Process high-water RSS medians (KiB) respectively 95656/95528, 96536/96152, 102940/100652; include interpreter and environment, not incremental memory. Small samples and selected targets do not establish general physical savings. On sparse x=0,1 with target (0,1), complete forward/inverse compatible-set counts were 2/2, 3/3 and 6/6 for 3, 5 and 7 nodes. The complete sets matched by exact normal form. Both identity and square survived. No false uniqueness claim.

## Committed reproduction

Run PYTHONPATH=src python scripts/bench_deep_residual.py on Linux, and python -m pytest src/test_deep_residual.py -q from the repository root. CI records three isolated repetitions for each arm/size, CPU, wall time, process peak RSS and per-run expressions; production verifier must agree with the reference. Tests cover sparse equivalence collisions, rational tolerance, out-of-grammar target, and resource exhaustion. The benchmark reports CPU and memory instead of implying physical equivalence from static work. No timing threshold is enforced on shared CI runners.

## Remaining research gates

- Broader matched families including adversarial order, failures and negative controls at every depth; held-out preregistered targets selected independently of the search design.
- Equal physical-cost comparisons using fixed CPU/wall limits, memory ceilings and repeated trials at meaningful scale; current worker caps are safety limits, not equal per-task resource utilization.
- Rational interval mode does not model correlated noise, censoring or uncertain likelihoods; integrate the SCIENTIA-X archive and active experiment selection without promoting fit-only results.
- Extend inverse search to multiplication under zero ambiguity and other verified operators; current synthesis does not invent new primitives or representations.
- Persistent, independently verified operation library with acquisition and transfer costs, provenance and frozen cross-family controls.
- Strong external symbolic-search baselines, independent APEDP-X adjudication, and no scientific-superiority claim until these gates pass.

The next OMLE-X experiment remains gated. The current work improves a bounded search mechanism; it is not evidence of revolutionary general intelligence.
