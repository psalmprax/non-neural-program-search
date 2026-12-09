# Study 32 result: the state-aware search through the package, at equal CPU time

9 December 2026. The registration is [`prereg_study32.md`](prereg_study32.md) and
[`prereg_study32.json`](prereg_study32.json), committed as `9264517` and pushed before any task, guide or model of
the test seeds 50, 51 and 52 was made. The code is `src/run32.py`. Raw results are in
`results/results32_test_50.json`, `results32_test_51.json` and `results32_test_52.json`. The registered analysis is
`results/summary_study32.json`; the descriptive numbers the registration lists are in
`results/study32_report.json` (`scripts/phase1/report_study32.py`).

## Verdict

All four registered tests pass, the gate test among them. Phase 1's gate is met: the state-aware search is
selectable through the package's configuration, it reproduces the earlier studies' candidates (see
[`nnps_search.md`](nnps_search.md)), and on fresh tasks at an equal CPU budget it solves more 4- and 5-line tasks
without solving fewer 3-line ones.

The table gives the difference in the share of tasks right within 1 s of CPU, in percentage points, with 95%
bootstrap intervals. Tasks are paired, the three seeds are pooled, and each family holds 450 tasks.

| Test | Comparison | L3 | L4 | L5 | Verdict |
|---|---|---|---|---|---|
| **Q1 (gate)** | H against P | +2.2 (+0.2 to +4.2) | +32.2 (+27.6 to +36.9) | +25.1 (+20.9 to +29.3) | **PASS** |
| Q2 | G against P | +1.3 (-0.7 to +3.3) | +28.0 (+23.3 to +32.4) | +22.2 (+18.2 to +26.2) | PASS |
| Q3 | H against A | +0.9 (-0.9 to +2.7) | +30.2 (+25.6 to +34.9) | +23.3 (+19.1 to +27.8) | PASS |
| Q4 | H against B | +38.0 (+33.6 to +42.4) | +47.3 (+42.7 to +52.0) | +36.7 (+32.2 to +41.3) | PASS |

P is the package before Phase 1 (`Config()`), A the same with study 20's engine changes and no state model,
H the state model on the hand-written relations (`Config(state_model="hand")`), G the state model on relations the
system selects itself (`Config(state_model="generated")`), and B blind enumeration with a uniform prior.

## Shares right within 1 s of CPU (percent of tasks)

| Family | Tasks | P | A | H | G | B |
|---|---:|---:|---:|---:|---:|---:|
| 3 lines (L3) | 450 | 92.7 | 94.0 | **94.9** | 94.0 | 56.9 |
| 4 lines (L4) | 450 | 46.7 | 48.7 | **78.9** | 74.7 | 31.6 |
| 5 lines (L5) | 450 | 32.2 | 34.0 | **57.3** | 54.4 | 20.7 |
| All | 1,350 | 57.2 | 58.9 | **77.0** | 74.4 | 36.4 |
| Two-variable wiring (W) | 760 | 48.3 | 49.9 | **68.6** | 65.8 | 33.4 |
| Nested, 4 or more dependent lines (N) | 703 | 40.4 | 42.4 | **69.7** | 66.7 | 26.7 |

H against P on the subgroups, which carry no decision: W +20.3 (+17.2 to +23.4), N +29.3 (+25.7 to +32.9).

**At smaller budgets**, all tasks, percent right:

| CPU per task | P | A | H | G | B |
|---|---:|---:|---:|---:|---:|
| 0.1 s | 46.7 | 48.0 | 62.6 | 61.7 | 24.9 |
| 0.3 s | 52.4 | 53.6 | 70.1 | 69.0 | 26.7 |
| 1.0 s | 57.2 | 58.9 | 77.0 | 74.4 | 36.4 |

At 0.1 s the 5-line tasks go from 23.1% (P) to 40.0% (H), and the 4-line tasks from 37.6% to 59.3%.

**Per seed**, percent right within 1 s:

| Seed | Family | P | A | H | G | B |
|---|---|---:|---:|---:|---:|---:|
| 50 | L3 / L4 / L5 | 92.7 / 45.3 / 30.0 | 92.7 / 47.3 / 33.3 | 91.3 / 80.7 / 58.0 | 90.7 / 75.3 / 58.7 | 58.7 / 36.0 / 22.7 |
| 51 | L3 / L4 / L5 | 93.3 / 43.3 / 32.0 | 96.7 / 44.7 / 32.0 | 97.3 / 70.0 / 52.0 | 96.0 / 66.7 / 52.0 | 54.7 / 26.7 / 20.0 |
| 52 | L3 / L4 / L5 | 92.0 / 51.3 / 34.7 | 92.7 / 54.0 / 36.7 | 96.0 / 86.0 / 62.0 | 95.3 / 82.0 / 52.7 | 57.3 / 32.0 / 19.3 |

On seed 50's 3-line tasks H is 1.4 points below P. Pooled over the three seeds it is 2.2 points above, with an
interval that excludes zero.

## What it costs

**Per candidate.** The state model doubles the CPU time of a candidate: 32.6 µs for H and 34.8 µs for G,
against 17.3 µs for P, 17.1 µs for A and 14.5 µs for B (all searches, scoring included). It more than pays for
that in candidates. Among the solutions found within 1 s, the median was 131.5 candidates for H, 154.5 for G,
375 for P, 444 for A and 1,340 for B. The median CPU time at a solution was 8 to 9 ms for P, A, H and G, and
20 ms for B.

**Training, once per seed.** The per-line guide, which every arm but B uses, took about 330 s of CPU. The traces
for the state models took 470 to 517 s and the hand-written model's fit 10 to 14 s. The generated model needed
another 75 to 83 s to select its 240 relations and 57 to 59 s to fit. None of this is charged to the searches, as
registered. Spread over the 450 tasks of a seed, the state model's training is about 1.1 s per task, more than a
search's budget. It is a one-time cost and does not grow with the number of tasks solved. A user who solves only a
few tasks pays for it all the same.

## What else the data shows

- **Solutions that fit the examples but fail on fresh inputs**, among those found within 1 s: P 58 of 830 (7.0%),
  A 62 of 857 (7.2%), H 84 of 1,124 (7.5%), G 74 of 1,078 (6.9%), B 35 of 526 (6.7%). H finds many more
  solutions without a higher share of wrong ones.
- **The engine changes alone** (A against P) add 1.7 points overall. Almost all of the gain is the state model's
  (Q3).
- **The system's own relations** (G) are 2.6 points behind the hand-written ones overall, and 0.9 points behind at
  0.1 s. No test of G against H was registered.
- **No search raised an error** in any arm. Every program found was re-executed on its task's examples.
- Studies 20 to 22 compared arms at 0.112 s per task with other guides and seeds. Their numbers and these measure
  related but different things and are not compared here.

## Deviations from the registration

- The preparation of seeds 50 and 51 ran side by side. The machine's memory limit stopped seed 51's while it
  selected the generated relations, after its hand-written model had been saved. That preparation was run again
  alone, and seed 52's after it. The rerun gave the same hand-written model, array for array. The preparation is
  not timed, so the test stage is not affected.
- None in the test stage. It ran one seed at a time with nothing else on the machine, without interruption.

## Limits

- One generator and one vocabulary, the DeepCoder-style language, with programs of at most 5 lines. As
  registered, 6- and 8-line programs, longer examples and unused inputs could not be formed from these tasks.
- The comparison is inside the package's Python search. Study 25 found a plain bottom-up enumerator in C far
  ahead of the learned Python searches per CPU second on the benchmark it used. The C enumerator could not run on
  this generator's value range, so this study does not show that the package's search is the fastest available,
  only that the state model makes it better at equal time. A compiled engine is Phase 2.
- One run per task and arm, on a shared two-core machine. CPU times vary from run to run.
- Training cost is excluded from the per-task budget, as registered.

## What follows

The state model stays off by default, so that the default configuration still reproduces the earlier studies;
`Config(state_model="hand")` or `"generated"` selects it. The rest of Phase 1 is not built: the feature contract,
the remaining-cost scorer, cheaper scoring of selected states, guide heads per depth, a bottom-up interface, meet
in the middle, a shortest-program curriculum, and strategies A to D. Each needs its own registered comparison;
they are listed in [`nnps_search.md`](nnps_search.md) and the status register.
