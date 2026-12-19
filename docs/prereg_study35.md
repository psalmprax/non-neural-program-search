# Study 35, registered before any test task is sent to the model (19 December 2026)

## Question

Study 34 found that no fixed routing rule beat Nemotron 3 Ultra alone on study 31's tasks, and wrote, without running
it, another kind of hybrid: the language model writes programs, the engine checks them against the examples, and when
every proposal fails it searches again with the constants in the model's code. Here that hybrid meets tasks people
wrote. **On BUSTLE's 38 and SyGuS's 89 string tasks, is the hybrid right on the held-out examples more often than the
model alone (P1), and more often than the model with the same check and the same proposals but no engine (P2)?**

## The tasks, and what has been looked at

The files of study 30 (`docs/prereg_study30.md`), from `github.com/google-research/crossbeam` (Apache-2.0) at commit
`c43cb523fa9887513fb18bf088eb588f3fec5835`:

| file | tasks | SHA-256 |
|---|---|---|
| `crossbeam/data/new/new_benchmarks.json` (BUSTLE's) | 38 | `908f224cf8a2f904e057e1baf805c20b61c4eb40f4f7bad9b8d98b6d8920623e` |
| `crossbeam/data/sygus/sygus_benchmarks.json` (SyGuS's) | 89 | `e16b74d241acfb7d29a68f543148f360a8c0af177b44ff8dc9f8d6ebcf6ba4ca` |

- **The engine has seen them.** Study 30 ran its plain search on them: at 30 CPU seconds it was right on 28 of 38
  and 68 of 89 tasks (`results/analysis30_test.txt`), with per-task rows in `results/results30_*.json`. The
  engine-alone arm below repeats that measure on another machine; it is not a fresh test.
- **No language model has been run on them in this project.** The files are public (BUSTLE 2021, CrossBeam's
  repository since 2022, the SyGuS tasks older), so the model may have met them in training. That would raise every
  model arm alike and leave less room for the hybrid; the arms are paired on the same proposals, so it does not bias
  P1 or P2 in the hybrid's favour.
- **For this study**, before this registration, only the files' hashes and counts were computed (BUSTLE: 2-8
  training and 4-10 held-out examples a task, 275 held-out in all; SyGuS: 2-16 and 2-16, 372; 1-3 inputs), and the
  prompts' lengths (median 725 characters, longest 1,524). No task's text was printed.
- **The hybrid** was written in study 34 for fresh tasks before these were chosen (`src/llm_repair34.py`); what
  changed for this study is listed below.

## The protocol (`src/propose35.py`)

Per task, from its training examples:

1. **Propose**: up to 5 calls to `nvidia/nemotron-3-ultra-550b-a55b` through NVIDIA's hosted API with study 34's
   prompt (`slm_hybrid.PYTHON_PROMPT`: the training examples, and up to 10 held-out inputs without their outputs, as
   the engine sees unlabeled rows in study 31); the first at temperature 0, the rest at 0.4; at most 8,192 tokens a
   reply. Reasoning (`<think>...</think>`) is removed from a reply, and its first fenced block that defines
   `transform` is the proposal. Proposals stop at the first that passes the check.
2. **Check**: each proposal runs behind `slm_hybrid`'s filter and restricted runner, with its limits (2 CPU seconds,
   512 MB, no new file or socket, 3 s of wall time), on the training inputs and the held-out inputs. It **passes**
   when it reproduces every training output and gives a value on every held-out input. Its held-out outputs are kept
   whether or not it passes.
3. **Engine alone**: study 30's plain search (`nnps.strings.synthesize_strings` with `unify=False` and no unlabeled
   rows: BUSTLE's 22 operations and constant extractor, CrossBeam's order, study 30's caps of 20 million values and
   3 GB) for 30 CPU seconds. Its program passes the same check.
4. **Repair**, only when no proposal passes: the same search, with the string constants (1-30 characters) and
   integer constants (within ±100) of every proposal's code that BUSTLE's extractor does not already give, added at
   weight 1. Skipped when there are none.

**Changes from study 34's draft.** (a) Every proposal up to the first that passes is run on the held-out inputs and
its outputs kept, so that the model-alone arm can be scored; (b) a proposal must also give a value on every held-out
input (as `slm_hybrid`'s runner already required for a fit); (c) the engine is study 30's plain search for 30 s: the
draft used `synthesize_strings`' defaults for 3 s, which also build If programs from partial fits (often wrong on new
inputs, by the function's own documentation) and put held-out inputs into the search (tried and dropped in study 31);
(d) when the repair search finds nothing, the engine alone's program may answer; (e) reasoning is removed from
replies, and the reply limit is 8,192 tokens, not 4,096; (f) the API client records prompt and completion tokens,
tries again after a refusal for load (429, 5xx) or a failure in transit (up to 6 attempts, waits 20 s doubling to at
most 300 s), refuses redirects, and sends the key to `integrate.api.nvidia.com` only.

## Arms

Scored on the held-out examples. **Right**: every held-out output exactly equal to the expected string.

| arm | answer |
|---|---|
| **L1** (model alone) | the first proposal, whether or not it passes |
| **LC** (model with the check) | the first proposal that passes; if none passes, the first proposal |
| **H** (hybrid) | as LC, but when no proposal passes: the repair search's program if it passes, else the engine alone's if it passes, else the first proposal |
| **E** (engine alone) | the engine alone's program if it passes; else no answer (wrong) |

A task whose call fails (an HTTP error or a failure in transit after the attempts, or the token guard below) has no
proposal there; an arm with no answer is wrong. No task is excluded.

## Measures and statistics

Each arm's right answers over the 127 tasks, with Wilson 95% intervals. **Primary tests**: exact two-sided McNemar
tests on the tasks where the two arms differ, **Holm's correction over P1 and P2** at α = 0.05; a test passes when it
rejects and H is ahead.

| test | arms | forecast |
|---|---|---|
| **P1** | H against L1 | H ahead (checking and resampling alone should turn some first proposals that fail into right answers) |
| **P2** | H against LC | inconclusive (fewer than 7 tasks are expected where only the engine's program is right) |

**Reported without a pass mark**: E against H; LC against L1 (what the check and resampling add without the engine);
P1 and P2 within each set; where H's answers came from (passing proposal 1-5, repair, engine alone, unchecked first
proposal) and how often each was right; the answers that pass a check (an H that answers only then): how many, and
the share right, against L1's share right where its proposal ran; per arm, prompt and completion tokens, dollars at
$0.50 a million prompt and $2.20 a million completion tokens (the cheapest hosted price, read 19 December 2026, as in
study 34) and the engine's CPU seconds at GitHub's $0.006 a minute for a 2-core runner, per task and per right answer;
the model's seconds per task; proposals parsed, refused by the filter, run, fitting and passing; replies cut at the
token limit; API errors; P1 and P2 again without the tasks where a call failed. Study 30's engine numbers (above) and
study 31's language-model numbers (direct output prediction on other tasks) are context only.

**Analysis**: `src/analyze35.py` on the rows `scripts/llm35/collect35.py` gathers from the run's job logs.

## The run

From psalmprax/science's CI, whose secrets hold the NVIDIA key, on a run branch `nnps35-test-1` that holds only
`scripts/llm35/nnps35-run.yml` with `NNPS_COMMIT` set to this registration's commit (so no other workflow starts),
never merged; 4 shards of the 127 tasks in file order (BUSTLE, then SyGuS; task i goes to shard i mod 4). A guard
stops a shard's calls past 1,750,000 tokens (7,000,000 in all, at most $15.40 even if every token were priced as
completion). Worst case, every task using 5 calls cut at 8,192 tokens: 635 calls, 5.37 million tokens, $11.53.

**Smoke test** (before this registration, commit `99eccc4`, psalmprax/science run 50421205751): six hand-written
development tasks (`scripts/llm35/smoke_tasks.json`, none from the test files), 2 proposals and 5 s of engine a task.
All six first proposals parsed, passed and were right; 4,775 tokens in all; 153-192 prompt and 396-923 completion
tokens and 6.4-23.4 s a call; every reply ended normally.

**If something fails.** A shard that stops before its last task: its unfinished tasks are run once more, with the
same commit, on `nnps35-test-2`, and the first complete row of each task is used. A task still missing: the primary
tests run on the complete tasks, and again with each missing task counted as H wrong and L1 and LC right.

## Not in this study

- Showing the model its failing example and asking again (self-repair): not tried; it might close part of the gap
  the engine fills.
- Other models, repeated runs, more than 5 proposals.
- Confirmatory versions of study 34's cost and routing parts: costs here are reported without a pass mark.

## How the request was followed

On 19 December the user said the repository was performing below expectations, then "address all at once" (study
34's plan, approved unchanged, ended with the step "You: decide whether to spend LLM credits"). Asked "Should I merge
pull request #46 into stage? And may I run the proposer on NVIDIA's API (up to about $16), and with which source of
fresh tasks?", the user answered "yes", and then chose "BUSTLE and SyGuS tasks (Recommended)" for the tasks.

Code at registration: SHA-256 in `prereg_study35.json`.
