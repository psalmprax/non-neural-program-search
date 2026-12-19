"""Study 34, part 3: run the proposer (src/llm_repair34.py) on a task file. Without --run it prints only the cost
estimate; no model is called and no model-written code runs.

    python scripts/llm34/run_propose_repair.py TASKS.json [--k 5] [--model nvidia/nemotron-3-ultra-550b-a55b]
        [--base-url https://integrate.api.nvidia.com/v1] [--run --allow-model-code] [--out results.json]

TASKS.json: a list of {"name", "train_in": [[str, ...], ...], "train_out": [str, ...], "test_in": [...],
"test_out": [...] (for scoring, optional)}. The key comes from the environment variable for the endpoint's host
(NVIDIA_API_KEY for NVIDIA's API) and is sent to that host only. Like study 31, the output holds names and scores,
never task text, since some benchmarks ask not to be redistributed.
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "src"))

import llm_repair34 as lr  # noqa: E402
import slm_hybrid  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("tasks")
    ap.add_argument("--k", type=int, default=5)
    ap.add_argument("--model", default="nvidia/nemotron-3-ultra-550b-a55b")
    ap.add_argument("--base-url", default="https://integrate.api.nvidia.com/v1")
    ap.add_argument("--max-tokens", type=int, default=4096)
    ap.add_argument("--time-limit", type=float, default=3.0)
    ap.add_argument("--run", action="store_true", help="call the model (spends credits)")
    ap.add_argument("--allow-model-code", action="store_true", help="run model-written code in the restricted runner")
    ap.add_argument("--out")
    args = ap.parse_args(argv)
    tasks = json.load(open(args.tasks))
    est = lr.estimate_cost(len(tasks), k=args.k)
    print(json.dumps({"estimate": est, "model": args.model, "base_url": args.base_url}))
    if not args.run:
        return 0
    if not args.allow_model_code:
        sys.exit("--run also needs --allow-model-code: the proposals are Python that runs on this machine")
    llm = slm_hybrid.OpenAICompatBackend(args.model, base_url=args.base_url, timeout=600)
    rows = []
    for t in tasks:
        rec = lr.solve_task(t["train_in"], t["train_out"], t["test_in"], llm=llm, k=args.k,
                            time_limit=args.time_limit, allow_model_code=True, max_tokens=args.max_tokens)
        row = {"name": t["name"], "source": rec["source"], "proposals": rec["proposals"],
               "llm_sec": round(rec["llm_sec"], 1)}
        if "test_out" in t and rec["outputs"] is not None:
            right = [a == b for a, b in zip(rec["outputs"], t["test_out"])]
            row.update(right=all(right) and len(right) == len(t["test_out"]), share=sum(right) / len(t["test_out"]))
        rows.append(row)
        print(json.dumps(row), flush=True)
    if args.out:
        json.dump({"model": args.model, "k": args.k, "rows": rows}, open(args.out, "w"), indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
