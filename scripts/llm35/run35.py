"""Study 35's run, one shard (psalmprax/non-neural-program-search, docs/prereg_study35.md). The science repository's
CI runs it, since its secrets hold the NVIDIA key; propose35.ChatAPI reads the key from the environment and sends it to
integrate.api.nvidia.com alone. Each task prints one NNPS35_ROW line (names, scores, tokens, seconds, the engine's
programs; no task text) and one NNPS35_CODE line per proposal (the model's code, compressed), for collect35.py.

    python run35.py test <crossbeam data dir> <shard> <of>     the registered test: BUSTLE's 38 and SyGuS's 89 tasks
    python run35.py smoke <tasks.json> <shard> <of>            hand-written development tasks: 2 proposals, 5 s
"""
import base64
import hashlib
import json
import os
import sys
import time
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "..", "src")
sys.path.insert(0, SRC)

import bustle  # noqa: E402
import propose35  # noqa: E402

# The files study 30 registered (docs/prereg_study30.md), from google-research/crossbeam at c43cb52.
FILES = {"bustle": ("new/new_benchmarks.json", "908f224cf8a2f904e057e1baf805c20b61c4eb40f4f7bad9b8d98b6d8920623e", 38),
         "sygus": ("sygus/sygus_benchmarks.json", "e16b74d241acfb7d29a68f543148f360a8c0af177b44ff8dc9f8d6ebcf6ba4ca", 89)}


def test_tasks(data_dir):
    tasks = []
    for name, (rel, sha, n) in FILES.items():
        path = os.path.join(data_dir, rel)
        got = hashlib.sha256(open(path, "rb").read()).hexdigest()
        if got != sha:
            raise SystemExit(f"{rel}: SHA-256 {got} is not the registered {sha}")
        part = bustle.load(path)
        if len(part) != n:
            raise SystemExit(f"{rel}: {len(part)} tasks, not {n}")
        tasks += [{**t, "set": name} for t in part]
    return tasks


def emit(tag, obj):
    print(tag + " " + json.dumps(obj, separators=(",", ":"), ensure_ascii=True), flush=True)


def main():
    mode, src, shard, of = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    if mode == "test":
        tasks, k, secs = test_tasks(src), propose35.K, propose35.ENGINE_SECONDS
    elif mode == "smoke":
        tasks, k, secs = [{**t, "set": "smoke"} for t in json.load(open(src))], 2, 5.0
    else:
        raise SystemExit("mode: test or smoke")
    mine = [t for i, t in enumerate(tasks) if i % of == shard]
    chat = propose35.ChatAPI(model=os.environ.get("MODEL", propose35.MODEL))
    budget = propose35.Budget(propose35.BUDGET_TOKENS // of)
    emit("NNPS35_START", {"mode": mode, "shard": shard, "of": of, "tasks": len(mine), "model": chat.model, "k": k,
                          "engine_seconds": secs, "max_tokens": propose35.MAX_TOKENS, "budget": budget.limit})
    t0 = time.time()
    for t in mine:
        row, codes = propose35.run_task(t, chat=chat, k=k, engine_seconds=secs, allow_model_code=True, budget=budget)
        emit("NNPS35_ROW", row)
        for i, code in enumerate(codes):
            if code:
                emit("NNPS35_CODE", {"name": t["name"], "i": i,
                                     "z": base64.b64encode(zlib.compress(code.encode("utf-8"), 9)).decode("ascii")})
    emit("NNPS35_DONE", {"shard": shard, "tasks": len(mine), "tokens": budget.spent, "seconds": round(time.time() - t0, 1)})


if __name__ == "__main__":
    main()
