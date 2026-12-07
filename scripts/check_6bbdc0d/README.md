# Scripts of the check of 6bbdc0d

These ran against commit `6bbdc0d` (see `docs/check_6bbdc0d.md`). Later commits change some interfaces they call.
Each takes the path of `src/` first and an output file second; outputs are in `results/check_6bbdc0d/`.

| script | what it measures |
|---|---|
| `qec_core.py SRC OUT` | n, k, d of every proposed code by brute force; exact decoder numbers recomputed |
| `qec_subsystem_and_decoder.py SRC OUT` | Bacon-Shor parameters by brute force; the CSS BP+OSD decoder on every error of weight 1 and 2 |
| `css_decoder_cause.py SRC OUT` | the same decoder with candidates ranked by the noise model, in memory only |
| `extraction_validity.py SRC OUT` | each measured operator pulled back through the extraction circuit |
| `extraction_statevector.py SRC OUT` | one noiseless round simulated exactly on a state in the code space |
| `temporal_single_faults.py SRC OUT ROUNDS` | every single fault decoded by the module and scored two ways |
| `temporal_floor.py SRC OUT` | the same single faults with the best possible lookup decoder |
| `temporal_monte_carlo.py SRC OUT` | the module's own Monte Carlo at two fault rates |
| `qphase_referee.py SRC OUT` | the Z3 referee against exact matrices on 600 circuit pairs and four identities |
| `qphase_capability.py SRC OUT DEPTH` | three synthesizers on random targets, against the true minimum and a small canceller |
| `equation_laws.py SRC OUT` | the equation adapter on twelve noisy textbook relations and two null problems |
| `chem_materials_spot.py SRC OUT` | masses, an isotope envelope, an RRKM rate and two crystal structures against textbook values |

Run again on the repaired code (outputs in `results/check_6bbdc0d/after/`): `qec_core.py`,
`qec_subsystem_and_decoder.py`, `extraction_validity.py`, `extraction_statevector.py`, `temporal_floor.py`,
`temporal_monte_carlo.py`, `equation_laws.py`, and three scripts written for the repaired code:

| script | what it measures |
|---|---|
| `after_temporal.py SRC OUT` | the repaired loop: single-fault audit, exact failure probability over a grid of fault rates, break-even rate, Monte Carlo with both decoders on the same shots, BP+OSD against the exact table on every single and double fault |
| `after_css_decoder.py SRC OUT` | the repaired CSS decoder on every error of weight 1 and 2 of every proposed CSS code |
| `after_scoring_crosscheck.py SRC OUT` | the loop's scoring by logical observables against gauge-group membership of the full residual, shot by shot |

`temporal_single_faults.py` and `css_decoder_cause.py` describe the code as found and are not meant to be run on
the repaired code.


Written for the second round (outputs in `results/check_6bbdc0d/noise/`):

| script | what it measures |
|---|---|
| `noise_adapters.py SRC OUT [--seeds N] [--adapter NAME] [--scenario TEXT] [--rule-on-adjudication-only]` | the dynamics, reaction-network, population and materials adapters on a planted model with 0% to 10% noise, on a target that depends on nothing, and on data from outside the family; counts what is validated and what the term rule turns away. The last option is an ablation: the rule is switched off on the stability splits |
| `noise_summary.py RESULT_DIR [OUT]` | one line per scenario and state of the code from those outputs |
| `term_rule_simulation.py SRC OUT` | how often a term that does nothing passes the 5% rule on one held-out split and on three, by sample size |

`noise_adapters.py` imports whatever `SRC` holds, so the same script measured three states of the code. The
output files are named after the state: `as_found_*` is commit `6bbdc0d`, `before_*` is `e994cf5`, `after_*` is
`2184445`; each state was exported with `git archive <commit> src` into its own directory.
`after_rule_on_adjudication_only_*` is the ablation on `2184445`. The option was added to the script after the
other outputs were written; without it the changed script reproduces all eight `after_*` files exactly, apart
from run times. `equation_laws.py` was run once more on `2184445`; its output there is
`noise/equation_laws.json`.
