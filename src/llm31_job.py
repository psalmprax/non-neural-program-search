"""Study 31's language-model baseline, run as a Hugging Face Job (the model is reached through Hugging Face's
inference router; nothing here runs on the study's own machine).

For each task: the training examples and the test inputs go into one prompt; the model answers with the outputs for
the test inputs as a JSON list, in order (transduction: no program is run). Temperature 0, one answer per task.

    python llm31_job.py <tasks.json> <out.json> <model> [max_tasks]

tasks.json: [{"name", "train_in": [[str]], "train_out": [str], "test_in": [[str]]}]; HF_TOKEN in the environment.
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

CHUNK = 40
PROMPT = """You are given examples of a text transformation. Each example has one or more input strings and one output string.

Examples:
{examples}

Apply the same transformation to each of the following inputs. Answer with a JSON list of {n} strings, one output per input, in the same order, and nothing else.

Inputs:
{inputs}
"""


def fmt_row(r):
    return json.dumps(r, ensure_ascii=False)


def ask(model, prompt, token, max_tokens):
    body = json.dumps({"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0, "max_tokens": max_tokens}).encode()
    req = urllib.request.Request("https://router.huggingface.co/v1/chat/completions", data=body,
                                 headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=180) as f:
                return json.load(f)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < 3:
                time.sleep(10 * (attempt + 1))
                continue
            return {"error": f"HTTP {e.code}: {e.read()[:300]!r}"}
        except Exception as e:                      # network
            if attempt < 3:
                time.sleep(10 * (attempt + 1))
                continue
            return {"error": repr(e)[:300]}


def parse(text, n):
    m = re.search(r"\[.*\]", text or "", re.S)
    if not m:
        return None
    try:
        v = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    return [str(x) for x in v] if isinstance(v, list) and len(v) == n else None


def main():
    src, dst, model = sys.argv[1], sys.argv[2], sys.argv[3]
    limit = int(sys.argv[4]) if len(sys.argv) > 4 else None
    tasks = json.load(open(src))[:limit]
    token = os.environ["HF_TOKEN"]
    out = json.load(open(dst)) if os.path.exists(dst) else {"model": model, "rows": []}
    done = {r["name"] for r in out["rows"]}
    for t in tasks:
        if t["name"] in done:
            continue
        ex = "\n".join(f"Input: {fmt_row(i)}  Output: {json.dumps(o, ensure_ascii=False)}" for i, o in zip(t["train_in"], t["train_out"]))
        answer, raws, usage, errors, t0 = [], [], [], [], time.time()
        for a in range(0, len(t["test_in"]), CHUNK):            # at most CHUNK test inputs a request
            part = t["test_in"][a:a + CHUNK]
            prompt = PROMPT.format(examples=ex, n=len(part), inputs="\n".join(fmt_row(i) for i in part))
            r = ask(model, prompt, token, max_tokens=6000 + 48 * len(part))   # room for a reasoning model
            text = (r.get("choices") or [{}])[0].get("message", {}).get("content") if "choices" in r else None
            got = parse(text, len(part))
            answer = None if answer is None or got is None else answer + got
            raws.append((text or "")[:2000]); usage.append(r.get("usage")); errors.append(r.get("error"))
        out["rows"].append({"name": t["name"], "answer": answer, "raw": raws, "usage": usage, "error": [e for e in errors if e],
                            "seconds": round(time.time() - t0, 2)})
        json.dump(out, open(dst, "w"))
        print(t["name"], "ok" if out["rows"][-1]["answer"] else "unparsed", flush=True)
    json.dump(out, open(dst, "w"), indent=1)


if __name__ == "__main__":
    main()
