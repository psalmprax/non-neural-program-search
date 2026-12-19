"""Study 34, parts 1 and 3 (exploratory, on study 31's 327 PROSE tasks with held-out examples, already used).

    python scripts/study34_parts13.py [FULL_COPIES_DIR]  -> results/study34/part1_cost.json, part3_hybrid.json

Part 1: cost per right answer, engine CPU against the model's tokens, at cited prices.
Part 3: three routing rules fixed in the approved plan before any was computed; the engine answers when the rule
says so, otherwise the model. Rule R1 compares the two engines' program texts, which study 31 kept outside the
repository (PROSE asks not to be redistributed): pass their directory, default /home/claude/data/study31_full.
"""
import json
import os
import statistics as st
import sys
from math import comb

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S31 = os.path.join(ROOT, "results", "study31")
OUT = os.path.join(ROOT, "results", "study34")
CPU_USD_PER_CORE_S = 0.006 / 2 / 60      # GitHub standard Linux 2-core x64 runner, $0.006 a minute (read 19 Dec 2026)
TOK_LOW, TOK_HIGH = 0.50e-6, 2.20e-6      # Nemotron 3 Ultra, cheapest hosted: $0.50/M input, $2.20/M output
SOURCES = ["https://docs.github.com/billing/managing-billing-for-your-products/managing-billing-for-github-actions",
           "https://getdeploying.com/llms/nemotron-3-ultra-550b-a55b"]


def exact_mcnemar(b, c):
    n = b + c
    return 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)


def main(full_dir="/home/claude/data/study31_full"):
    load = lambda name: {r["name"]: r for r in json.load(open(os.path.join(S31, name)))["rows"]}
    llm_doc = json.load(open(os.path.join(S31, "llm_prose.json")))
    L, E, P = {r["name"]: r for r in llm_doc["rows"]}, load("etl_prose.json"), load("plain_prose.json")
    shared = sorted(set(L) & set(E) & set(P))
    fin = lambda r: r.get("final") or {}

    def arm(name, right, cpu=None, tokens=None, wall=None):
        k = sum(right)
        out = {"arm": name, "tasks": len(right), "right": k, "right_share": round(k / len(right), 4)}
        if cpu is not None:
            out |= {"cpu_s_total": round(sum(cpu), 2), "cpu_s_median": round(st.median(cpu), 3),
                    "cpu_s_per_right": round(sum(cpu) / k, 3), "usd_per_right": sum(cpu) * CPU_USD_PER_CORE_S / k}
        if tokens is not None:
            out |= {"tokens_total": sum(tokens), "tokens_median": st.median(tokens),
                    "tokens_per_right": round(sum(tokens) / k, 1),
                    "usd_per_right_low": sum(tokens) * TOK_LOW / k, "usd_per_right_high": sum(tokens) * TOK_HIGH / k,
                    "wall_s_total": round(sum(wall), 1), "wall_s_median": round(st.median(wall), 1),
                    "wall_s_per_right": round(sum(wall) / k, 1)}
        return out

    eng = arm("study 31 engine (ETL, registered)", [fin(E[n]).get("right", False) for n in shared],
              cpu=[E[n]["cpu_end"] for n in shared])
    pln = arm("plain search (study 30 engine)", [fin(P[n]).get("right", False) for n in shared],
              cpu=[P[n]["cpu_end"] for n in shared])
    mdl = arm(f"{llm_doc['model']} (study 31)", [L[n]["right"] for n in shared],
              tokens=[L[n]["tokens"] for n in shared], wall=[L[n]["seconds"] for n in shared])
    part1 = {"study": 34, "part": 1, "status": "exploratory (study 31 tasks, already used)", "tasks": len(shared),
             "prices": {"cpu_usd_per_core_s": CPU_USD_PER_CORE_S, "llm_usd_per_token_low": TOK_LOW,
                        "llm_usd_per_token_high": TOK_HIGH, "sources": SOURCES},
             "arms": [eng, pln, mdl],
             "breakeven_llm_usd_per_million_tokens": eng["usd_per_right"] / mdl["tokens_per_right"] * 1e6,
             "llm_over_engine_cost_per_right": [mdl["usd_per_right_low"] / eng["usd_per_right"],
                                                mdl["usd_per_right_high"] / eng["usd_per_right"]]}

    have_full = os.path.isdir(full_dir)
    if have_full:
        PF = {r["name"]: r for r in json.load(open(os.path.join(full_dir, "plain_prose.json")))["rows"]}
        EF = {r["name"]: r for r in json.load(open(os.path.join(full_dir, "etl_prose.json")))["rows"]}
    eng_fit = lambda n: bool(fin(E[n]).get("fits"))
    eng_right = lambda n: bool(fin(E[n]).get("right"))
    llm_right = lambda n: bool(L[n]["right"])

    def same_program(n):
        a, b = PF[n].get("final") or {}, EF[n].get("final") or {}
        return bool(a.get("fits") and b.get("fits") and a.get("program") and a.get("program") == b.get("program"))

    rules = {"R2 any fitting program": eng_fit,
             "R3 fitting program of weight <= 10": lambda n: eng_fit(n) and fin(E[n]).get("weight", 99) <= 10}
    if have_full:
        rules = {"R1 both engines agree": same_program, **rules}
    tok, cpu = {n: L[n]["tokens"] for n in shared}, {n: E[n]["cpu_end"] for n in shared}
    base = sum(llm_right(n) for n in shared)
    rows = []
    for name, use_engine in rules.items():
        routed = [n for n in shared if use_engine(n)]
        right = [eng_right(n) if use_engine(n) else llm_right(n) for n in shared]
        b = sum(1 for n, r in zip(shared, right) if r and not llm_right(n))
        c = sum(1 for n, r in zip(shared, right) if llm_right(n) and not r)
        llm_tokens = sum(tok[n] for n in shared if not use_engine(n))
        usd = sum(cpu.values()) * CPU_USD_PER_CORE_S
        rows.append({"rule": name, "routed_to_engine": len(routed),
                     "engine_right_when_routed": sum(eng_right(n) for n in routed),
                     "llm_right_when_routed": sum(llm_right(n) for n in routed),
                     "right": sum(right), "right_share": round(sum(right) / len(shared), 4),
                     "gain_vs_llm_points": round(100 * (sum(right) - base) / len(shared), 1),
                     "hybrid_only_right": b, "llm_only_right": c, "exact_mcnemar_p": exact_mcnemar(b, c),
                     "llm_tokens": llm_tokens, "llm_token_share_of_llm_alone": round(llm_tokens / sum(tok.values()), 3),
                     "usd_low": usd + llm_tokens * TOK_LOW, "usd_high": usd + llm_tokens * TOK_HIGH})
    ceiling = sum(eng_right(n) or llm_right(n) for n in shared)
    part3 = {"study": 34, "part": 3,
             "status": "exploratory (study 31 tasks; rules fixed in the approved plan before computing)",
             "tasks": len(shared), "llm_alone": {"right": base, "right_share": round(base / len(shared), 4),
                                                 "usd_low": sum(tok.values()) * TOK_LOW,
                                                 "usd_high": sum(tok.values()) * TOK_HIGH},
             "either_right_ceiling": {"right": ceiling, "right_share": round(ceiling / len(shared), 4)},
             "engine_only_right": sum(1 for n in shared if eng_right(n) and not llm_right(n)),
             "rules": rows, "r1_needs_full_copies": not have_full}
    os.makedirs(OUT, exist_ok=True)
    json.dump(part1, open(os.path.join(OUT, "part1_cost.json"), "w"), indent=1)
    json.dump(part3, open(os.path.join(OUT, "part3_hybrid.json"), "w"), indent=1)
    print(json.dumps({"part1": {a["arm"]: a["right"] for a in part1["arms"]},
                      "part3": {r["rule"]: r["right"] for r in rows}, "ceiling": ceiling}))


if __name__ == "__main__":
    main(*sys.argv[1:2])
