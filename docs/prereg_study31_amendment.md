# Study 31, amendment 1 (3 December 2026, after the searches' results; before any PROSE task is sent to a model)

**Why.** The registered language-model arm, `openai/gpt-oss-120b` through Hugging Face's router, cannot run: the
Hugging Face account has no billing (402 Payment Required). The owner pointed to the language models already used in
his `psalmprax/science` repository's CI, which reaches NVIDIA's hosted API with the secret `NVIDIA_API_KEY`.
NVIDIA's catalogue for that key does not include `gpt-oss-120b`.

**How the model was chosen, on development tasks only.** A run branch of `psalmprax/science`
(`nnps-llm-smoke-1`, workflow `nnps-llm-smoke.yml`, never merged) listed the models the key reaches and tried each
general chat model with the registered prompt on 30 development tasks (15 date and number tasks written here, 15
BUSTLE tasks; no PROSE task), temperature 0, one answer:

| model | tasks right | mean share of held-out examples right | mean wall seconds per task |
|---|---|---|---|
| `nvidia/nemotron-3-ultra-550b-a55b` | 26 / 30 | 0.924 | 28.7 |
| `z-ai/glm-5.3-flash` | 26 / 30 | 0.916 | 25.6 |
| `minimaxai/minimax-m3.1-flash` | 25 / 30 | 0.893 | 55.1 |
| `moonshotai/kimi-k3.1-pro` | 23 / 30 | 0.870 | 81.8 |
| `mistralai/mistral-large-4-1t-a52b` | had not finished after 90 minutes | | |

The rule, fixed before the table was read: most tasks right, then the higher share. **The language-model arm is
`nvidia/nemotron-3-ultra-550b-a55b`.** On the same 30 tasks the new engine (`etl`) was right on 23 and study 30's
search on 11.

**What changes.** Only the arm's model and route: NVIDIA's API (`https://integrate.api.nvidia.com/v1`), called from
a run branch of `psalmprax/science` (`nnps-llm-run-*`, workflow `nnps-llm-run.yml`, never merged), 8 shards of the
tasks in parallel. Prompt, temperature 0, one answer, 40 inputs a request, `max_tokens` 6000 + 48 per input: as
registered. The answer parser takes the first JSON list of the right length among: the whole reply, the span from
its first `[` to its last `]`, and each bracketed span from the last one back; text inside `<think>` tags is
dropped first. A reply with none is wrong.

**Data.** The workflow fetches PROSE from Microsoft's repository at commit
`8e3349ae8575c2615926b76170b287b6dddb5a73`, checks the registered SHA-256 of the file list, applies the registered
protocol (`prose31.py`, copied unchanged), and scores each answer on the runner. Because the science repository is
public, its logs carry only, per task, the name, whether it is right, the share of held-out examples right, whether
the reply parsed, tokens and seconds: no task text and no answer.

Tests, forecasts and statistics are unchanged; P2 and S5-S7 compare the new engine with this model.
