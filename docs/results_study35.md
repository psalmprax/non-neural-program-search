# Study 35: the language model writes programs, the engine checks and repairs them (19 December 2026)

Registered in [`prereg_study35.md`](prereg_study35.md) (commit `4ba4b65`, pushed before the run). Run in
psalmprax/science's CI, actions run 50421887568, branch `nnps35-test-1` (holding only the workflow, never merged): 4
shards, all completed, rows for 127 of 127 tasks. Rows: [`results/study35/rows.json`](../results/study35/rows.json)
(per task: each call's tokens, seconds and check, the engine's programs, and the model's code). Analysis, as
registered: `src/analyze35.py` → [`results/study35/analysis.json`](../results/study35/analysis.json). Every program
behind the arms was run again on the study machine from the rows (`scripts/llm35/reexecute35.py`: the model's code
behind the same filter and limits, the engine's programs parsed back from their text): the same right and wrong on
every task (L1 123, H 127, E 96).

## In short

Nemotron 3 Ultra, writing Python programs from each task's training examples, was right on the held-out examples of
**123 of the 127 tasks with its first program**, and on **all 127** once its programs were checked against the
training examples and a second try was allowed (4 tasks needed one). The engine's repair was never called: on every
task one of the model's programs passed the check, so the hybrid and the model with the check gave the same answers.
**Both registered tests are inconclusive**: P1 (hybrid against the first program) 4 tasks to 0, p = 0.125 (forecast:
hybrid ahead; not reached); P2 (hybrid against the model with the check) 0 to 0 (forecast: inconclusive). The engine
alone was right on 96 (75.6%), the same count as study 30 on another machine. Every one of the 127 answers that passed
the check was right. Exploratory, not registered: when the engine answers first if it finds a program that passes
the check within 1 to 10 CPU seconds, and the model is called only for the rest, all 127 stay right and the model's
tokens fall to 34-47% of the model-only run.

## The arms

Right: every held-out output exactly equal. Intervals: Wilson 95%.

| arm | right | share | interval | BUSTLE (38) | SyGuS (89) |
|---|---|---|---|---|---|
| L1: the model's first program | 123 | 96.9% | 92.2% to 98.8% | 37 | 86 |
| LC: the first program that passes the check | 127 | 100% | 97.1% to 100% | 38 | 89 |
| H: the hybrid (LC, with the engine where nothing passes) | 127 | 100% | 97.1% to 100% | 38 | 89 |
| E: the engine alone (study 30's plain search, 30 s) | 96 | 75.6% | 67.4% to 82.2% | 28 | 68 |

## The registered tests

| test | arms | tasks only the first is right on | only the second | exact McNemar p | verdict (Holm) | forecast |
|---|---|---|---|---|---|---|
| P1 | H against L1 | 4 | 0 | 0.125 | inconclusive | H ahead: not reached |
| P2 | H against LC | 0 | 0 | 1 | inconclusive | inconclusive: as forecast |

No call failed (no HTTP error, no failure in transit, no token guard), so the registered sensitivity analysis is the
same. Within the sets: P1 1 to 0 on BUSTLE, 3 to 0 on SyGuS.

**What the four misses of the first program were.** In each case the second program passed the check and was right.

| task | set | first program |
|---|---|---|
| `lastNameFirstColumn` | BUSTLE | none: the reply was cut at the 8,192-token limit |
| `35744094.sl` | SyGuS | refused by the runner's filter: it imported `urllib.parse` |
| `most-frequently-occurring-text.sl` | SyGuS | refused by the runner's filter: it imported `collections` |
| `phone-3.sl` | SyGuS | ran, but did not reproduce the training examples |

Three of the four came from the protocol's limits (the filter allows only `re`, `math`, `datetime`, `calendar` and
`string`; the token limit), one from the model's program. Where the first program ran, it was right on 123 of 124
tasks.

## Reported without a pass mark

- **Where H's answers came from**: the first program on 123 tasks (all right), the second on 4 (all right); no
  repair, no engine program, no unchecked answer.
- **Answers that passed the check**: 127, all right (97.1% to 100%). L1, where its program ran: 123 of 124 right.
- **E against H**: 0 to 31 (p = 9.3e-10). **LC against L1**: 4 to 0 (p = 0.125); LC equals H here.
- **The engine alone**: 98 programs passed the check and 96 were right. The two wrong ones (`containsString`,
  `countStringOccurrences`) were the slowest it found (after 13.1 and 21.9 CPU seconds, weights 9 and 11). No
  search failed.
- **The proposals**: 131 calls (1.03 a task); 130 replies held a program, 2 were refused by the filter, 128 ran, 127
  fitted the training examples and passed; one reply was cut at the token limit; no API error.

**Costs** (list prices as registered: $0.50 a million prompt tokens, $2.20 a million completion tokens; engine CPU at
$0.006 a minute for GitHub's 2-core runner):

| arm | prompt tokens | completion tokens | engine CPU | dollars | per right answer |
|---|---|---|---|---|---|
| L1 | 32,617 | 214,982 | | 0.489 | 0.0040 |
| LC | 33,688 | 221,341 | | 0.504 | 0.0040 |
| H | 33,688 | 221,341 | 0 s (never needed) | 0.504 | 0.0040 |
| E | | | 764.5 s | 0.038 | 0.0004 |

The whole run used 255,029 tokens. The model's calls took 4,382.7 s in all; a task's calls took 25.1 s at the median
and 169.3 s at most.

## Exploratory: the engine first, the model only where the engine has nothing

Not registered; the budgets were chosen after the run, and the numbers are computed from the rows
([`results/study35/exploratory_routing.json`](../results/study35/exploratory_routing.json)). The engine answers when
its program passes the check within the budget (its recorded CPU time); otherwise the hybrid's answer is used. Engine
CPU is counted at the full budget on the tasks it does not answer.

| engine budget | engine answers | of them wrong | tasks for the model | right | model tokens (share) | dollars | per right answer |
|---|---|---|---|---|---|---|---|
| 1 s | 76 | 0 | 51 | 127 | 119,056 (46.7%) | 0.239 | 0.0019 |
| 3 s | 85 | 0 | 42 | 127 | 102,851 (40.3%) | 0.213 | 0.0017 |
| 10 s | 94 | 0 | 33 | 127 | 85,823 (33.7%) | 0.192 | 0.0015 |
| 30 s | 98 | 2 | 29 | 125 | 75,610 (29.6%) | 0.190 | 0.0015 |

Against the model with the check alone (127 right, $0.504, $0.0040 per right answer), the engine first with a 1 to 10
s budget kept every answer right at 38% to 47% of the cost. The time spent waiting for the engine before calling the
model is not priced here. In study 34, on study 31's tasks and against the model predicting outputs directly, the
closest rule (any fitting program, no time limit) lost 20.5 points; the engine alone was right on far fewer of those
tasks (43.7%) than of these (75.6%).

## What this means

- **On these tasks the engine is not better than the language model.** A model that writes programs and has them
  checked was right on all 127; the engine alone on three in four. The engine's place here is a cheap first try: it
  answered most tasks for a tenth of the model's cost per right answer and, when it answered within 10 s, it was
  never wrong.
- **The hybrid's repair was not tested.** It runs only where every program fails the check, and that never happened.
  A test of repair needs tasks on which the model's programs fail the check.
- **The check earned its place.** It caught the 4 first programs that would have been wrong and cost nothing on the
  other 123.

## Limits

- The tasks are public; the model may have met them, or their sources, in training.
- One model, one run (temperature 0, then 0.4); 127 tasks. A 4-to-0 split cannot be told from chance at the
  registered level.
- Two of the four first-program misses come from the runner's module list, one from the token limit: a wider list or
  a higher limit would raise L1 and narrow the gap that P1 measured.
- Prices are list prices for hosted access; what NVIDIA's API charges this key may differ. CPU time was measured on
  GitHub's runners and includes Python's overhead.
- The exploratory routing table is post hoc and needs a fresh test before it is claimed.
