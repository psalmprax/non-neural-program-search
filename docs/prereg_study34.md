# Study 34 registration: answers that come with proofs

Registered on 19 December 2026, before any test task of this study was made. The machine-readable form is
[`prereg_study34.json`](prereg_study34.json); where the two differ, the JSON file holds. The code is
`src/run34.py`; the tasks come from `src/mba_tasks.py`.

## Why this study

A language model's answer comes with no guarantee: in study 31, Nemotron 3 Ultra was right on 76.1% of PROSE's
tasks, and nothing marked the 23.9% it got wrong. This study asks whether this project's search can answer only
with programs proved correct for every input, and how small those programs are next to what an optimizing compiler
makes of the same specification. It is the second of three claims the owner chose on 19 December 2026; the other
two (cost per right answer, and a hybrid with a language model) are exploratory here, below.

## The tasks

Each task hides a short 64-bit program, the planted target (1 to 3 lines of `voc_b64`, operations NOT, NEG, INC,
DEC, SHL1, AND, OR, XOR, ANDN, ADD and SUB), inside a longer expression made by 2 to 4 mixed boolean-arithmetic
(MBA) rewrites, identities true for all inputs modulo 2^64 (`test_mba_tasks.py` proves each with Z3). The
specification is that expression, as a Python function, a Z3 formula and a C function. When a task is made, Z3
proves the planted target equal to the specification; a candidate it cannot settle is skipped and counted.
Constant functions, functions equal to an input, and repeats are dropped.

The test set is seed 3401, 60 tasks, made only by `python src/run34.py test`, which refuses to run until this
registration is committed. Development used seeds 1 and 2 (20 tasks each); the generator's tests use seeds 3, 4,
7 and 8.

**Exclusion fixed in development:** MUL is not a planted operation. Z3 returned unknown after 20 s on a 64-bit
product of variables hidden by MBA, and the loop's final proof uses the same solver, so such tasks would measure
Z3, not the search.

## The search, the arms and the budget

`superopt.py`'s loop, unchanged: draw five inputs, search for the shortest program that fits the specification's
outputs (the study 29 engine, `xe.c`, vocabulary `voc_b64`), ask Z3 for inputs where program and specification
differ, add them and search again, and stop when Z3 proves there are none. The search sees only examples and Z3's
answers, never the expression.

- **partner** (primary): `Superopt(partner=True)`, with superopt.py's shrinking by the plain search.
- **plain** (secondary): `Superopt(partner=False)`, lines in order.

Each arm gets 60 s per task (search CPU plus Z3 wall time, as superopt.py counts), seed 0, and runs alone on the
machine. clang -O2 (Ubuntu clang 18.1.3) compiles the specification, the planted target and each proved program;
size is LLVM IR instructions without the return (`superopt_vs_clang.clang_ir`).

## Questions and what decides them

| | measure | passes if | development |
|---|---|---|---|
| **Q1** (primary) | partner arm returns a Z3-proved program no longer than the planted target | 54 of 60 or more (90%) | 40 of 40 |
| Q2 | every program either arm returns proves equal to its specification again (`run34.py reprove`) | all | 80 of 80 |
| Q3 | partner's program, compiled, has fewer IR instructions than clang -O2's compilation of the specification; and more | fewer on 15 or more of 60 (25%) and more on 3 or fewer (5%) | fewer on 16 of 40, more on 0 |
| Q4 | partner against plain, within the planted target's lines, same tasks | partner ahead, exact two-sided McNemar p below 0.05 | 40 against 25 |

Also reported, without a pass mark: a Wilson 95% interval for Q1, CPU seconds per task for each arm, the tasks
clang -O2 alone brings to the planted target's size, candidates skipped at generation, and every row.

The thresholds come from development, where the tasks proved easy for the search: a pass on Q1 shows the method
works on this family, not that it scales. The study is still informative where it fails.

## Exploratory parts, computed before this registration

On study 31's 327 PROSE tasks with held-out examples, which study 31 already used:

- **Cost per right answer** (`results/study34/part1_cost.json`): study 31's engine, 9.99 CPU-seconds and
  $0.0005 per right answer at GitHub's standard Linux runner price; Nemotron 3 Ultra, 5,704 tokens and $0.0029 to
  $0.0125 per right answer at its cheapest hosted price (input to output rate, as study 31 kept total tokens only).
  The engine is right on 143 tasks, the model on 249.
- **Routing hybrid** (`results/study34/part3_hybrid.json`): three rules fixed in the approved plan before any was
  computed. None beats the model alone (76.1%): 72.5%, 71.0% and 55.7%. A perfect router would reach 80.1%.
- **Proposer run** (`src/llm_repair34.py`, `scripts/llm34/run_propose_repair.py`): the model writes programs, the
  restricted runner checks them, the engine repairs failures with the constants in them. Tested with a fake model;
  not run, because it spends the owner's credits (estimate: $3.55 to $15.62 for 327 tasks at five proposals each).

## What this study cannot show

No language model is tested on these tasks (that needs new runs). The tasks are synthetic and their targets are at
most three lines; `voc_b64` was designed for bit manipulation. The compiler comparison is one compiler, one version,
one flag.
