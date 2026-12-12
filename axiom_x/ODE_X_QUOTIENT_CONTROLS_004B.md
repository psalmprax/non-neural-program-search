# ODE-X quotient controls 004B

This follow-up does not replace the results of 004. Stage 3–7 remain gated. The earlier unpruned joint-search timing is not evidence of superiority over optimized conventional methods.

Compare ODE-X to two stronger exact controls: progressively pruned joint ridge search, which eliminates infeasible directions as source tasks arrive, and collision consensus, which enumerates nullspace candidates from independent pairs of all observed equal-output displacements and verifies each against every source. The latter is a conventional robust structural recovery approach and requires no repeated-displacement rule. All arms use the identical frozen-coordinate target solver, full dense fallback and exact evaluation. Memory persistence and deterministic replay count toward acquisition cost.

Three public regimes use the same three target families as 004: clean repeated witnesses; an additional noninjective quadratic source with accidental equal outputs at opposite projected coordinates; only two source datasets, one per independent displacement (no repeated witnesses). The third is a deliberate negative control for the ODE-X repeat threshold. It is not permissible to waive that threshold after seeing results. Three rounds per regime/family, three arms, 972 task records. The repeated target families are not independent replications. Preserve mismatches and abstentions. Compare CPU only with matched per-task coverage. Report coordinate recovery separately from timing.

If conventional consensus produces the same coordinate, the structural invention is not unique to ODE-X. If it recovers coordinates where ODE-X abstains, record the latter's additional evidence requirement and lost coverage; the finite test does not establish comparative false-discovery risk in realistic noisy data. The next architecture must improve beyond a fixed linear quotient grammar and explicitly compare against ordinary algebraic invariant learning, including acquisition/intervention costs. No claims of mathematical novelty or scientific superiority.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_quotient_controls.py' -v
python -m scientia_x.axiom_quotient_controls_benchmark
```
