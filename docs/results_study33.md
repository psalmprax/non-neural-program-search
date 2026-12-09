# Study 33 result: the state model on another group's tasks, as the package ships it

9 December 2026. The registration is [`prereg_study33.md`](prereg_study33.md) and
[`prereg_study33.json`](prereg_study33.json), committed as `65d78fe` and pushed (16:07:10 UTC) before any search of
this study on the benchmark's tasks and before any guide or model of the test seeds 60, 61 and 62 was made. The code
is `src/run33.py`. Raw results are in `results/results33_test_60.json`, `results33_test_61.json` and
`results33_test_62.json`. The registered analysis is `results/summary_study33.json`; the descriptive numbers the
registration lists are in `results/study33_report.json` (`scripts/phase1/report_study33.py`). The log is
`logs/study33_test.log`.

## Verdict

**Q1 fails, so the package's default stays `state_model="off"`.** The registration fixed that consequence in advance.

On the ExeDec benchmark's 6,000 DeepCoder tasks, at 1 s of CPU per task, the hand state model is right on 51.9% of
the tasks against 43.4% for the default search (+8.6 points, +7.6 to +9.6). It is ahead on 3-, 4- and 5-line tasks
and in every one of the six files. But on 2-line tasks it is right 5.1 points less often (87.6% against 92.7%), and
the whole 95% interval of that loss, -6.5 to -3.7 points, lies below the registered margin of -3 points. Under
study 32's rule a loss that clear on one family is a failure, however large the gains elsewhere.

The table gives the difference in the share of tasks right within 1 s of CPU, H minus P, in percentage points, with
95% bootstrap intervals. Tasks are paired and the three seeds are pooled.

| Family | Tasks | P right | H right | H minus P |
|---|---:|---:|---:|---|
| 1 line (L1) | 380 | 97.6 | 97.6 | +0.0 (+0.0 to +0.0) |
| 2 lines (L2) | 1,314 | 92.7 | 87.6 | **-5.1 (-6.5 to -3.7)** |
| 3 lines (L3) | 1,402 | 61.8 | 68.4 | +6.6 (+3.9 to +9.2) |
| 4 lines (L4) | 1,704 | 8.5 | 32.3 | +23.8 (+21.7 to +26.1) |
| 5 lines (L5) | 1,200 | 0.0 | 7.0 | +7.0 (+5.6 to +8.5) |
| All | 6,000 | 43.4 | 51.9 | +8.6 (+7.6 to +9.6) |

P is the package's default (`Config(state_model="off")`: per-line guide, the search of study 16); H is
`Config(state_model="hand")` (study 20's hand-written relations and engine, study 32's arm H). Both were trained as
the package ships, on its own generator and interpreter; nothing of the benchmark or its format was used.

## Why the 2-line tasks are lost: programs that fit 3 examples but are wrong

With 3 examples per task, many programs fit that are not the reference program. The state model finds a program
that fits much more often, but the program it finds first is wrong more often.

| | P | H |
|---|---:|---:|
| tasks with a program that fits within 1 s (solved) | 2,919 (48.6%) | 4,039 (67.3%) |
| of these, wrong on fresh inputs | 318 (10.9%) | 923 (22.9%) |
| 2-line tasks solved | 1,314 of 1,314 | 1,306 of 1,314 |
| 2-line programs found that are wrong | 96 | 155 |

On the 2-line tasks P is right and H not on 81 tasks, and the reverse on 14. On 73 of those 81, both arms found a
program that fits the examples and only P's is right. So the loss is not a search that fails: H finds a fitting
2-line program as often as P, and picks a wrong one more often. On 5-line tasks, 135 of H's 219 solutions are wrong.

## Shares within 1 s of CPU, by file and subgroup (percent of tasks)

| Group | Tasks | P right | H right | H minus P | P solved | H solved |
|---|---:|---:|---:|---|---:|---:|
| `NONE` | 1,000 | 52.3 | 59.1 | +6.8 (+4.7 to +9.0) | 57.5 | 72.6 |
| `LENGTH_GENERALIZATION` | 1,000 | 0.0 | 6.8 | +6.8 (+5.3 to +8.4) | 0.0 | 17.6 |
| `COMPOSE_DIFFERENT_CONCEPTS` | 1,000 | 50.9 | 60.3 | +9.4 (+6.6 to +12.2) | 59.3 | 81.8 |
| `SWITCH_CONCEPT_ORDER` | 1,000 | 52.2 | 57.8 | +5.6 (+2.9 to +8.3) | 60.0 | 77.0 |
| `COMPOSE_NEW_OP` | 1,000 | 47.0 | 59.1 | +12.1 (+9.5 to +14.7) | 52.5 | 74.3 |
| `ADD_OP_FUNCTIONALITY` | 1,000 | 57.7 | 68.5 | +10.8 (+8.1 to +13.5) | 62.6 | 80.6 |
| Unused input (U) | 2,220 | 42.7 | 55.5 | +12.7 (+11.1 to +14.4) | 47.1 | 68.1 |
| Two-variable wiring (W) | 2,673 | 14.9 | 25.4 | +10.5 (+9.1 to +11.9) | 18.8 | 41.6 |
| Nested, 4 or more dependent lines (N) | 2,024 | 4.7 | 22.6 | +17.9 (+16.2 to +19.7) | 7.0 | 37.8 |

**At smaller budgets**, percent right (solved):

| CPU per task | Family | P | H |
|---|---|---|---|
| 0.1 s | L2 / L3 / L4 / all | 89.2 / 29.7 / 1.0 / 33.0 (36.1) | 85.8 / 49.4 / 13.6 / 40.6 (48.7) |
| 0.3 s | L2 / L3 / L4 / all | 91.8 / 45.0 / 3.3 / 37.7 (41.7) | 87.0 / 59.6 / 21.5 / 46.0 (57.2) |
| 1.0 s | L2 / L3 / L4 / all | 92.7 / 61.8 / 8.5 / 43.4 (48.6) | 87.6 / 68.4 / 32.3 / 51.9 (67.3) |

**Per seed**, percent right within 1 s, L1 / L2 / L3 / L4 / L5:

| Seed | P | H |
|---|---|---|
| 60 | 97.5 / 91.2 / 62.7 / 8.9 / 0.0 | 97.5 / 85.7 / 68.8 / 31.4 / 6.0 |
| 61 | 96.0 / 94.1 / 61.3 / 9.2 / 0.0 | 96.0 / 88.2 / 66.2 / 33.5 / 8.2 |
| 62 | 99.3 / 92.7 / 61.4 / 7.5 / 0.0 | 99.3 / 88.8 / 70.4 / 32.1 / 6.9 |

The 2-line loss appears in every seed (-5.5, -5.9 and -3.9 points), and so do the gains on longer tasks.

## Cost

- **Training, per seed** (one core): the per-line guide, which both arms use, 274 to 302 s of CPU; the hand state
  model 364 to 410 s more (traces 345 to 388 s, fit 9 to 12 s; 436 to 598 trees, held-out AUC 0.889 to 0.901).
  Peak memory of the whole preparation 1.09 to 1.18 GB.
- **Searching**: 8.1 µs of CPU per candidate for P and 15.4 µs for H. Over the 6,000 tasks, P used 3,412 s of search
  CPU and H 2,450 s, because H stops earlier on the tasks it solves.
- No search raised an error, and every task had its 20 fresh inputs.

## What it means

- **The default.** By the registration, the default stays off. `Config(state_model="hand")` remains available, and
  for tasks that need programs of 3 or more lines it was ahead on both sources of tasks so far (study 32 and here).
- **Where the gain holds and where it does not.** On this project's own tasks, 5 examples each, study 32 found no
  loss on short programs. On another group's tasks with 3 examples, the state model's preference for states that
  look close to the target picks, among programs that fit, a wrong one more often. The development run on this
  project's own tasks in the benchmark's format showed a similar tendency on 3-line tasks (-3.5 points, -8.0 to
  +1.0), which suggests that the few examples, and not only the other generator, are behind it. That was not tested
  directly.
- **For context only.** On `NONE`, H finds a program that fits within 1 s on 72.6% of the tasks. The ExeDec paper
  reports 46.5% to 64.7% for four neural systems trained on the benchmark's own generator, at beam size 10, as
  recorded in study 24's registration. The searches differ in kind and budget, so this is not a like-for-like
  comparison, and fitting is not being right.

## Limits

- **Not fresh tasks.** Study 24 searched every one of these tasks with study 23's system. No setting of the
  package was chosen with them, but they are not new to the project.
- **One benchmark, one language**, and only the package as it ships (trained on its own format, not on the
  benchmark's). For study 23's system, study 24 found that training on the benchmark's format added 2.4 points
  right (+1.3 to +3.4).
- **What would change the outcome is a new method**, and needs its own registered study on fresh tasks. Two
  candidates: search short programs without the state model first (P was right on 89.2% of the 2-line tasks within
  0.1 s), or choose among the programs that fit, rather than taking the first one. Neither was tried here.

## Deviations from the registration

None. All 6,000 tasks and both arms were run, one seed at a time, with nothing else running during the test stages.
The session that started the runs was interrupted once while seed 60's test stage ran; the runs went on, and no
task was rerun.
