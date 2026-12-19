# Study 34 results: cost per right answer, answers that come with proofs, and a hybrid with a language model

Run on 19 December 2026. Registration: [prereg_study34.md](prereg_study34.md) (commit `d4f06f5`, pushed before any
test task was made). Code: `src/run34.py`, `src/mba_tasks.py`, `scripts/study34_parts13.py`, `src/llm_repair34.py`.
Results: `results/study34/`.

The owner chose three claims to pursue at once: cost per correct program against a language model, answers that
come with proofs, and a hybrid where a language model proposes and the engine checks. Only the second could be
tested on fresh tasks without spending the owner's credits, so it is the confirmatory part; the other two reuse
study 31's tasks and are exploratory.

## Part 2 (confirmatory): answers that come with proofs

60 test tasks of seed 3401, each a 64-bit program of 1 to 3 lines (20, 24 and 16 tasks; 29 with one input, 31 with
two) hidden behind 2 to 4 mixed boolean-arithmetic rewrites. `superopt.py`'s loop searches on examples and answers
only when Z3 proves the program equal to the specification for every input. No candidate was skipped at generation.

| | registered criterion | result | |
|---|---|---|---|
| **Q1** (primary) | partner arm proves a program no longer than the planted target on 54 of 60 or more | **60 of 60** (Wilson 95% 0.940 to 1.000) | pass |
| Q2 | every returned program proves equal to its specification again | **120 of 120** | pass |
| Q3 | fewer IR instructions than clang -O2's compilation of the specification on 15 or more, more on 3 or fewer | **fewer on 26, more on 0** | pass |
| Q4 | partner ahead of plain within target, exact McNemar p below 0.05 | **60 against 37** (23 to 0 discordant, p = 2.4 × 10⁻⁷) | pass |

- clang -O2 alone brings the specification to the planted target's size on 34 of 60 tasks; on the other 26 the
  proved program is smaller than clang's output. The plain arm is never larger than clang's output either, but
  returns a program longer than the planted target on 23 tasks; partner lookup with shrinking fixes all of them.
- CPU per task: median 0.021 s (partner) and 0.018 s (plain), at most 5.0 and 5.3 s, under the 60 s budget.
- Development (seeds 1 and 2, 40 tasks) gave the same picture: partner within target on 40 of 40, plain on 25,
  fewer instructions than clang on 16, more on none, 80 of 80 proofs reproduced.

**What it shows.** On this family, the search returns only programs proved correct for all 2^64 (or 2^128) inputs,
recovers the hidden program every time, and beats an industrial compiler's simplification on 43% of tasks without
ever being worse. **What it does not show.** The tasks are synthetic and easy for the search (no answer took more
than about 5 s; targets have at most three lines); the search never sees the obfuscated expression, only examples,
so the obfuscation is a test of the compiler, not of the search. MUL was left out of the planted operations because
Z3 could not prove hidden 64-bit products within 20 s in development. One compiler, one version, one flag. No
language model was tested on these tasks.

## Part 1 (exploratory): cost per right answer

Study 31's 327 PROSE tasks with held-out examples, already used. Prices read on 19 December 2026: GitHub's standard
Linux 2-core runner, $0.006 a minute ($0.00005 per core-second); Nemotron 3 Ultra's cheapest hosted price, $0.50 per
million input tokens and $2.20 per million output tokens (study 31 kept total tokens only, so costs are ranges).

| | right | per right answer | cost per right answer |
|---|---|---|---|
| study 31's engine (registered) | 143 (43.7%) | 9.99 CPU-seconds | $0.0005 |
| plain search (study 30's engine) | 82 (25.1%) | 25.36 CPU-seconds | $0.0013 |
| Nemotron 3 Ultra 550B | 249 (76.1%) | 5,704 tokens, 176 s of wall time | $0.0029 to $0.0125 |

The model costs 5.7 to 25 times more per right answer; it would match the engine at $0.088 per million tokens. But
it is right on 106 more tasks, so cost per right answer is not the same as being better: the engine is cheap on
the tasks it can do.

## Part 3 (exploratory): routing hybrid

Same tasks. The engine answers when a rule fixed in the approved plan says so, otherwise the model.

| rule | sent to the engine | right | against the model alone | model tokens used |
|---|---|---|---|---|
| model alone | 0 | 249 (76.1%) | | 100% |
| R1: both string engines return the same fitting program | 103 | 237 (72.5%) | -3.7 points (+4/-16, p = 0.012) | 74% |
| R3: a fitting program of weight 10 or less | 156 | 232 (71.0%) | -5.2 points (+10/-27, p = 0.0076) | 65% |
| R2: any fitting program | 265 | 182 (55.7%) | -20.5 points (+13/-80, p = 6 × 10⁻¹³) | 24% |
| perfect router (ceiling) | | 262 (80.1%) | +4.0 points | |

**No rule beats the model alone.** A program that fits the three examples is not a reliable sign that it is right,
the weakness studies 30 and 31 found. The engine is right on 13 tasks the model misses, so a router that knew when
to trust it would gain 4 points; none of these rules does.

## The proposer run (written, not run)

`src/llm_repair34.py` and `scripts/llm34/run_propose_repair.py`: the model writes Python programs, slm_hybrid's
filter and restricted runner check them against the training examples, and if none fits, the engine searches again
with the constants in the model's code. Six tests with a fake model cover each path, including unsafe code. It has
not been run: it spends the owner's credits. At study 31's measured tokens per call, 327 tasks at five proposals
each would cost $3.55 to $15.62. Confirming parts 1 and 3 also needs tasks study 31 has not used.

## Changes from the approved plan

MUL left out of the planted operations, and the generator skips candidates Z3 cannot settle (none were skipped in
the test). Nothing else.
