# Study 31, registered before any PROSE task is opened (3 December 2026)

## Question

Can the string search, made stronger after study 30, transform text from examples as well as a large language model?
Two comparisons, on 354 tasks that nobody here has looked at: the new configuration (`etl`) against study 30's plain
search, and against an open language model answering the same tasks directly.

## The test set, and what has been looked at

Microsoft's PROSE benchmarks, `Transformation.Text` (github.com/microsoft/prose-benchmarks, commit `8e3349a`, MIT
licence; downloaded on 3 December with the user's permission). The README asks that the data not be redistributed, so
no task text enters this repository: results name tasks by their folder names. SHA-256 of the list of the 708 files'
SHA-256 (`prose31.py manifest`): `59ccebcd2fcfbb124204275f3e63575eb690e8a5cbeb989d64f767d81145e409`.

Before this registration only the README and these counts were read (no example's text): 354 tasks; examples per task
2 (8 tasks), 3 (18), 4 (19), 5 (64), 6 (23), 7 (4), 8 (30), 9 (4), 10 (59), 11 (7), 12 or more (118); inputs per
example 1 (335 tasks), 2 (11), 3 (6), 4 (1), 5 (1); feature labels from `meta.json`: Substring 139, DateTime 126,
Numeric 83, Concatenation 64, DateTimeRounding 48, NumericRounding 42, Conditional 40, DateTimeRange 40,
Multicolumn 19, Casing 10, NumericRange 7; 346 marked synthetic; 57 examples have an input or output that is not a
string; after dropping them 327 tasks have held-out examples (7,343 in all) and 27 have more than 32 rows.

**Protocol** (`src/prose31.py`): examples in file order; an example whose output or any input is not a string is
dropped; the first 3 examples left are the training examples, the rest are held out. Every arm sees the training
examples; the language model also gets the held-out inputs (it must answer them); the searches do not use them except
to run the program found. **Right**: every held-out example's output exactly equal. Tasks without held-out examples
are run and count only for "solved".

## Arms

- **`plain`**: study 30's search (BUSTLE's language and constants, CrossBeam's order), unchanged. One run (its order
  is fixed). `explore31.py plain prose`.
- **`etl`**: the same search with three additions made after study 30 and chosen on development data only:
  1. **splitting the output** (`sx.c`, `split_search`): after each weight bucket, the stored values that are a
     substring of the target on every training example are pieces; the lightest sequence of pieces that tiles every
     target (Dijkstra over the vector of positions) is a program Concatenate(p1, Concatenate(p2, ...)). Such a program,
     or any fit, is held until no lighter program can come or 2 more buckets pass without a lighter one (patience 2),
     so lightest-first still decides;
  2. **views** (`views.py`): dates, times and numbers parsed from an input column on all training rows, and their
     parts (year, month, month name, weekday, quarter, hour, minute, times rounded to 5-60 minutes, numbers rounded,
     floored, ceiled to 0.5-1000, with commas, ranges), offered as extra input columns of weight 2; only views whose
     value on some training row occurs in that row's output are kept; views equal on the training rows are kept once,
     the coarser or rounder first;
  3. memory caps as in study 30 (20 million values, 3 GB).
  One run. `explore31.py etl prose`.
- **`llm`**: `openai/gpt-oss-120b` through Hugging Face's inference router (provider chosen by the router), run from a
  Hugging Face Job (`src/llm31_job.py`): one prompt per task (up to 40 held-out inputs a request) with the training
  examples and the held-out inputs, asking for a JSON list of outputs; temperature 0; one answer; an answer that is not
  a JSON list of the right length is wrong. It runs only if the user's Hugging Face account gets billing (a request
  on 3 December returned 402 Payment Required); if it does not, the tests with it are reported as not run. Tokens and
  cost are reported.
- **`cvc5`** (a SyGuS solver, `src/cvc5_31.py`) was planned but installing it was refused by the session's permission
  check; it is not part of this registration.

Budgets for the searches: 0.1, 0.3, 1, 3, 10 CPU seconds per task (one run each, read at every budget from the held
program's history); the model has no time limit (its wall time is reported). Every search runs alone on the machine.

## Development (no PROSE task used)

BUSTLE's 38 and SyGuS's 89 tasks (development data since study 30; SyGuS's first 3 examples as training and the rest
held out, 43 tasks), 60 synthetic tasks (seed 100), and 60 synthetic date, time and number tasks written for this
(`devtasks31.py`, seed 100). Right at 10 s, `etl` against `plain`: BUSTLE 30 / 25 of 38; SyGuS 31 / 28 of 43;
synthetic 40 / 33 of 60; dates and numbers 51 / 10 of 60; pooled over 201 tasks +27.9 points (95% interval +21.4 to
+34.3), at 1 s +36.3 (+29.4 to +43.3). Configurations tried and dropped on development (`results/dev31/`): inputs
without outputs inside the search, with and without output-shape penalties (3, 6, 10), the study 30 scorer with
splitting, fewer unlabeled rows; none was better than splitting alone on right. The date tasks were written by the same
person who wrote the views, so their gain is an upper bound.

## Tests

Paired bootstrap over tasks with held-out examples (10,000 resamples), 95% interval and two-sided p; **P1 and P2 by
Holm's correction** (P1 alone if the model does not run); an exact McNemar test beside each; secondary tests by their
interval. Subsets by `meta.json` features: **string only** (all features among Substring, Concatenation, Casing,
Conditional, Multicolumn) and **date, time or number** (any other feature).

| test | primary | comparison | measure | subset | forecast |
|---|---|---|---|---|---|
| P1 | yes | etl − plain | right at 10 s | all | etl ahead |
| P2 | yes | etl − llm | right (etl at 10 s) | all | llm ahead |
| S1 | | etl − plain | right at 1 s | all | etl ahead |
| S2 | | etl − plain | solved at 10 s | all | etl ahead |
| S3 | | etl − plain | right at 10 s | string only | etl ahead |
| S4 | | etl − plain | right at 10 s | date, time or number | etl ahead |
| S5 | | etl − llm | right | string only | inconclusive |
| S6 | | etl − llm | right | date, time or number | llm ahead |
| S7 | | etl − llm | share of held-out examples right | all | llm ahead |

The forecasts against the model are a guess: no model was run on development data. Also reported, without a pass
mark: every budget, both subsets, solved, the share of held-out examples right, CPU seconds against the model's
tokens, cost and wall time.

Code at registration: SHA-256 in `prereg_study31.json`.
