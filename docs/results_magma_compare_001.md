# MAGMA-COMPARE-001 results: our model finder against Mace4 and Vampire (23 December 2026)

**Registration:** [prereg_magma_compare_001.md](prereg_magma_compare_001.md), commit `fd34a0c`, pushed before the run. **Rows:**
`results/magma_compare_001/rows.jsonl`. 80 laws, 45 s a tool on one core. The registered files were unchanged at the end.

## Result: go on with our finder

| tool | laws solved, of 80 | largest models found | slowest success |
|---|---|---|---|
| **ours** | **71** | 17 elements (4 laws) | 0.42 s |
| Vampire 5.1.2, finite-model builder | 69 | 17 (2 laws) | 3.2 s |
| Mace4, LADR 2026-8A | 61 | 9 (1 law) | 29 s |

- The rule was "at least as many as the better rival, or three that both miss". The first half holds (71 against 69). The second does not (2).
- **Neither rival solved a law that ours missed.** Against Mace4 it is 10 to 0 (exact sign test p = 0.002). **Against Vampire it is 2 to 0, which is no
  evidence of a difference** (p = 0.5).
- 61 laws fell to all three, nine to none. The two that only ours solved have 17-element models, one with a 17-cycle, one with a fixed element and
  a 16-cycle.
- Every reported table passed plain evaluation.

## What it says about the redesign

The plan was to redesign the finder for models with little symmetry. **This sample gives no sign that this is where it loses.** Every law that any tool
solved has a model with a symmetry that ours tries in its first two rounds, all within half a second. The 45 s that followed added nothing. If
the nine unsolved laws have models, all three tools miss them, and nobody knows whether they are large, unsymmetric or absent.

So: keep the finder, use Vampire beside it as an independent check, and look at the nine unsolved laws before building anything for weak symmetry.

## Limits

- Vampire and Mace4 ran at default settings. Mace4 users report large gains from tuning. Longer limits could change the order.
- The comparison rewards what ours is built for: laws of order 5 with one binary operation. Vampire and Mace4 handle all of first-order logic.
- The laws were drawn from those that Vampire could not prove trivial. That removes laws without models and favours no model finder by design.
- Ours is not blind to this kind of law: 400 others from the same pool were used in its development.
- Each tool ran once on each law, two at a time on a two-core machine.

## Forecast

"Vampire solves the most": wrong. "We solve at least one law that both rivals miss": right, two.

## Tools

Mace4: github.com/AlgorithmicTruth/Prover9, commit `62ae6ff`, GPL 2. Vampire: github.com/vprover/vampire, tag v5.1.2, BSD. Both were built from
source outside this repository, and neither is included here.
