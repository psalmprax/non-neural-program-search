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

## Measured result — 2026-12-12

Implementation commit 5d65b6d03cc090a8b665f937f8f7e63d4e701159; AXIOM-X CI #77 https://github.com/psalmprax/non-neural-program-search/actions/runs/48927617897 passed all four new tests and both quotient benchmarks.

Median CPU per session (ns; measured on the same runner, including acquisition, replay and target evaluation):

| Regime | ODE-X | Pruned joint ridge | Collision consensus |
|---|---:|---:|---:|
| Clean | 6672634 | 9708195 | 6959864 |
| Accidental collision | 6809673 | 10016413 | 7357119 |
| Nonrepeated witnesses | 10325584 | 8909385 | 6432819 |

Correct sparse ridge targets per 24 distinct tasks, each repeated three times in the report:

| Regime | ODE-X | Pruned joint ridge | Collision consensus |
|---|---:|---:|---:|
| Clean | 24 | 24 | 24 |
| Accidental collision | 24 | 24 | 24 |
| Nonrepeated witnesses | 0 | 24 | 24 |

All three methods recovered the same three planted directions in the clean and contaminated regimes. Both controls recovered all three in the nonrepeated regime; ODE-X recovered none. On matched outcomes the paired median ODE-X CPU ratio to collision consensus was 0.956620 (clean) and 0.922685 (accidental collision), only 4.3% and 7.7% lower respectively. Relative to pruned joint recovery the ratios were 0.683125 and 0.672935. In the nonrepeated regime outcome coverage differs, so CPU ratios are not equal-work comparisons. No training mismatches were reported. Each recovered family retained the regime-change evaluation mismatch and two abstention controls; the nonrecovering arm abstained on that mismatch as well. These are descriptive public development results, not statistically significant performance estimates.

**Decision:** reject the claim that the current ODE-X quotient mechanism delivers a unique representational capability relative to conventional structural recovery. It remains an advisory proposer and useful conservative control, not a privileged discovery engine. Retain the successful, pruned joint and consensus competitors; do not silently relax the repeated-witness rule to rescue this result. The ordinary consensus method is more data-efficient on these constructed nonrepeated cases; there is no evidence here of a compensating lower false-promotion rate. The next design must synthesize new compositional representation operators or relations and establish a genuine separation against strong matched controls, not simply recover linear ridge coordinates more cheaply. No stage progression or novelty claim.
