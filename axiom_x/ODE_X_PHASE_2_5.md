# AXIOM-X² / ODE-X: Phase 2.5 development experiment 001

Status: bounded public development study; **not** a novelty, superiority, theorem, or APEDP-X adjudication claim. Keep PR #39 draft against stage. The recursive strategy readiness gates remain binding.

## Research question and mechanism

Can counterexample-driven acquisition of representational constraints reduce search effort without losing correct bounded predictions, relative to exhaustive enumeration and conventional exact elimination?

A sequence x[0:n] is represented by a candidate affine lag operator of order k:
x[t] = c[0] + sum(c[j] * x[t-j], j=1..k).
The declared language is k=1..3 and integer coefficients -2..2. This is a fixed meta-grammar, **not** arbitrary invention of mathematics or new primitives. The initial hypothesis set has 25+125+625=775 possible coefficient vectors across orders. All arms use the first order having at least one consistent vector; they abstain on multiple vectors at that order. This explicit minimal-order bias is not uniqueness across all languages or higher orders.

For each order, define the obstruction as a candidate vector, a training index, the predicted value and observed value, with prediction unequal to observation and all previously acquired constraints satisfied. The proposed algorithm starts with an empty active constraint set, enumerates bounded integer solutions to its exact rational reduced system, and checks each candidate against all training observations. A witnessed failure adds its row and restarts the bounded search. Every added row excludes its failing vector and never excludes any truly consistent vector. There are finitely many distinct rows; a row cannot be added twice, and there is no promotion on budget exhaustion. Two surviving candidates suffice for ambiguity; a single candidate is emitted only after the remaining bounded solutions are exhausted. The independent enumeration audit checks this property empirically on each public fixture, not as a Lean proof.

## Comparisons

- Exhaustive enumeration of the same coefficient domain, with early rejection.
- Conventional exact rational Gaussian elimination using all training rows and bounded free-variable enumeration. This is the strong domain-appropriate baseline, not a deliberately weak primitive arm.
- Obstruction-driven constraint acquisition using the same elimination and coefficient domain.

The three arms receive only ordered training values; labels and evaluation suffix are withheld until audit. The 10 public development fixtures include affine, alternating, order-two and order-three sequences, constant/ambiguous data, insufficient data, an out-of-grammar quartic and an unseen-at-generation regime change. The latter must remain a mismatch, not a successful prediction. Evaluation is free-running from the training suffix without future teacher forcing.

## Assurance and accounting

Independent exhaustive enumeration checks the minimal-order bounded status and coefficients without calling the production solver. It is an implementation-level cross-check with shared specification, not independent review. An independent replay validates each counterexample and prior active constraints, along with a hash chain bound to the training sequence. The chain is emitted in a CI JSON artifact; it has no external trust anchor and is not an immutable, durable cross-task knowledge store. No APEDP-X governance files, Lean kernel, or scientific verdict promotion rules are changed.

All arms share a declared 100,000 logical work-unit cap per task and identical training/evaluation splits. Count coefficient visits, row-check width charges and selected algebra-operation charges. These counters are **not** identical CPU instructions or a wall-clock budget. Record discovery, audit and total elapsed time plus process CPU; the Python experiment is single-process. Three rotated-order rounds produce 90 raw records. Exact arithmetic and audit are included in measured costs; source generation, interpreter startup, external review, RSS and energy are not included. An audit that is too expensive to use in production must not be hidden in comparative conclusions.

## Decision gates

- Any oracle disagreement, false budget promotion or invalid counterexample is an implementation failure.
- If obstruction search is slower or uses more work than direct elimination, retain the negative result; do not claim a new superior solver. A win against exhaustive search alone is insufficient.
- Public controls cannot establish generalisation or scientific novelty. The next experiment needs frozen independent task families and a fair strong baseline, with a precommitted improvement threshold, confidence intervals and equivalent verification coverage.
- Do not use this experiment to bypass existing readiness gates for Stage 3–7.

## Phase 2.5 mapping

| Gate | Development status |
|---|---|
| 2.5A obstruction specification | Bounded affine-lag fragment specified |
| 2.5B obstruction memory | Per-task replayable trace only; persistent cross-task transfer absent |
| 2.5C representation invention | Coefficient synthesis within fixed grammar only |
| 2.5D verified abstraction compiler | Independent exact bounded evaluation; no Lean certificate or general compiler |
| 2.5E growth experiment | Matched public search arms; no inherited growth experiment yet |

Future work: derive candidate representation transformations from recurring failure patterns across training tasks; compare against static recurrence fitting and other task-appropriate methods; measure acquisition, storage, search and verification over held-out task sequences. Freeze the discovery and test protocols independently before any claims. Related established ideas include counterexample-guided inductive synthesis, exact recurrence fitting and Gaussian elimination; no priority claim is made for this composition.

Run:
```sh
python -m unittest discover -s src -p 'test_axiom_x_obstruction.py' -v
python -m scientia_x.axiom_obstruction_benchmark
```

## Measured result: first execution (2026-12-12)

Code/workflow commit: `e999105d56f3394868531ef745c3fc819e7c0e8c`.
AXIOM-X run #45: https://github.com/psalmprax/non-neural-program-search/actions/runs/48924257064 .
Artifact ID 16595065355, `obstruction-benchmark.json`, downloaded and inspected.
Five unittest methods passed, including 24 seeded randomized cases with three solver arms.

| Arm | Evaluation matches | Evaluation mismatches | Abstentions | Median round logical work | Median round CPU (ns) |
|---|---:|---:|---:|---:|---:|
| Exhaustive | 18 | 3 | 9 | 13840 | 7481154 |
| Direct elimination | 18 | 3 | 9 | 5145 | 6571984 |
| Obstruction | 18 | 3 | 9 | 4660 | 8709967 |

Three rounds repeat the same ten public tasks per arm; these are not 30 independent tasks. Each arm matched six of ten distinct tasks, abstained on three, and mismatched the future regime-change control. No scientific promotion is permitted. ODE-X reduced the declared logical work count by 66.3% versus enumeration and 9.4% versus direct elimination, but used 32.5% more end-to-end CPU than direct elimination. Three rounds on tiny public fixtures do not establish timing significance. The measured result is **negative for a CPU-superiority claim**. The mismatch must remain in the report.

Do not proceed to Stage 3 on the strength of this result. A new experiment must separate repeated elimination overhead from the actual research hypothesis: whether recurring obstructions can induce reusable representations across tasks and amortize their cost. Include strong direct and incremental exact solvers, static feature grammars, an ordinary successful-expression library, and acquisition-inclusive matched controls. If transfer does not beat those baselines on independent families, reject or revise the proposed mechanism. The existing result remains preserved; do not retune its fixture or retroactively declare its work counter the primary success criterion.
