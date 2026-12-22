"""Study 35's registered analysis (docs/prereg_study35.md), from the rows that scripts/llm35/collect35.py gathered:
each arm's right answers, the two primary tests with Holm's correction, the secondary measures and the costs.

    python3 analyze35.py <rows.json> <out.json>

Arms (src/propose35.py): L1 the model's first proposal; LC the first proposal that passes the check, else the first;
H as LC, but where no proposal passes, a program of the engine that passes (repair search, then engine alone);
E the engine alone. Right: every held-out output equal.
"""
import json
import math
import statistics
import sys

EXPECTED = {"bustle": 38, "sygus": 89}
ARMS = ("L1", "LC", "H", "E")
ALPHA = 0.05
PRICE_IN, PRICE_OUT = 0.50e-6, 2.20e-6               # as src/propose35.py (getdeploying.com, 19 December 2026)
CPU_USD_PER_SECOND = 0.006 / 60 / 2                   # GitHub's 2-core Linux runner, $0.006 a minute (study 34)
CHECKED = ("checked1", "checked2", "checked3", "checked4", "checked5", "repaired", "engine")


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def mcnemar(a, b):
    """Exact two-sided McNemar test of arm a against arm b on paired right/wrong lists: (a only, b only, p)."""
    only_a = sum(1 for x, y in zip(a, b) if x and not y)
    only_b = sum(1 for x, y in zip(a, b) if y and not x)
    n = only_a + only_b
    if n == 0:
        return only_a, only_b, 1.0
    tail = sum(math.comb(n, i) for i in range(min(only_a, only_b) + 1)) / 2 ** n
    return only_a, only_b, min(1.0, 2 * tail)


def holm(tests, alpha=ALPHA):
    """tests: {name: (ahead, p)} -> {name: verdict}. Holm's step-down over the family; a rejected test passes only if
    H is ahead."""
    order = sorted(tests, key=lambda t: tests[t][1])
    verdict, going = {}, True
    for rank, name in enumerate(order):
        ahead, p = tests[name]
        level = alpha / (len(order) - rank)
        if going and p < level:
            verdict[name] = "pass" if ahead else "H behind"
        else:
            going = False
            verdict[name] = "inconclusive"
    return verdict


def arm_lists(rows):
    return {a: [bool(r["arms"][a]) for r in rows] for a in ARMS}


def primary(rows):
    L = arm_lists(rows)
    p1 = mcnemar(L["H"], L["L1"])
    p2 = mcnemar(L["H"], L["LC"])
    v = holm({"P1": (p1[0] > p1[1], p1[2]), "P2": (p2[0] > p2[1], p2[2])})
    return {"P1": {"test": "H vs L1", "H_only": p1[0], "L1_only": p1[1], "p": p1[2], "verdict": v["P1"]},
            "P2": {"test": "H vs LC", "H_only": p2[0], "LC_only": p2[1], "p": p2[2], "verdict": v["P2"]}}


def summarize(doc):
    rows = doc["rows"]
    names = [r["name"] for r in rows]
    by_set = {s: [r for r in rows if r["set"] == s] for s in EXPECTED}
    check = {"rows": len(rows), "unique": len(set(names)), "per_set": {s: len(v) for s, v in by_set.items()},
             "complete": all(len(by_set[s]) == n for s, n in EXPECTED.items()) and len(set(names)) == len(rows)}
    n = len(rows)
    L = arm_lists(rows)
    arms = {a: {"right": sum(L[a]), "share": round(sum(L[a]) / n, 4) if n else None, "wilson95": wilson(sum(L[a]), n),
                "per_set": {s: sum(bool(r["arms"][a]) for r in v) for s, v in by_set.items()}} for a in ARMS}
    out = {"check": check, "n": n, "arms": arms, "primary": primary(rows)}
    sec = {}
    for name, (x, y) in {"E_vs_H": ("E", "H"), "LC_vs_L1": ("LC", "L1"), "H_vs_E": ("H", "E")}.items():
        a, b, p = mcnemar(L[x], L[y])
        sec[name] = {f"{x}_only": a, f"{y}_only": b, "p": p}
    for s, v in by_set.items():
        Ls = arm_lists(v)
        for x, y in (("H", "L1"), ("H", "LC")):
            a, b, p = mcnemar(Ls[x], Ls[y])
            sec[f"{x}_vs_{y}_{s}"] = {f"{x}_only": a, f"{y}_only": b, "p": p}
    out["secondary"] = sec
    # where H's answer came from, and how often each source was right
    src = {}
    for r in rows:
        d = src.setdefault(r["source"], {"tasks": 0, "right": 0})
        d["tasks"] += 1
        d["right"] += bool(r["arms"]["H"])
    out["sources"] = dict(sorted(src.items()))
    answered = [r for r in rows if r["source"] in CHECKED]
    k_ans = sum(bool(r["arms"]["H"]) for r in answered)
    l1_answered = [r for r in rows if r["props"] and r["props"][0].get("ran")]
    out["checked_answers"] = {
        "answered": len(answered), "coverage": round(len(answered) / n, 4) if n else None,
        "right": k_ans, "precision": round(k_ans / len(answered), 4) if answered else None,
        "precision_wilson95": wilson(k_ans, len(answered)),
        "L1_ran": len(l1_answered), "L1_right": sum(bool(r["arms"]["L1"]) for r in l1_answered),
        "L1_precision": round(sum(bool(r["arms"]["L1"]) for r in l1_answered) / len(l1_answered), 4) if l1_answered else None}
    # the proposals
    props = [p for r in rows for p in r["props"]]
    errs = {}
    for p in props:
        if p.get("err"):
            errs[p["err"]] = errs.get(p["err"], 0) + 1
    fin = {}
    for p in props:
        fin[str(p.get("finish"))] = fin.get(str(p.get("finish")), 0) + 1
    out["proposals"] = {"calls": len(props), "per_task_mean": round(len(props) / n, 3) if n else None,
                        "parsed": sum(bool(p["parsed"]) for p in props), "refused": sum(bool(p["refused"]) for p in props),
                        "ran": sum(bool(p.get("ran")) for p in props), "fits": sum(bool(p["fits"]) for p in props),
                        "passes": sum(bool(p["passes"]) for p in props), "errors": errs, "finish": fin,
                        "first_parsed": sum(bool(r["props"] and r["props"][0]["parsed"]) for r in rows)}
    # costs
    def toks(ps):
        return sum(p["ptok"] for p in ps), sum(p["ctok"] for p in ps)
    first = [r["props"][0] for r in rows if r["props"]]
    pin1, pout1 = toks(first)
    pin, pout = toks(props)
    usd1, usd = pin1 * PRICE_IN + pout1 * PRICE_OUT, pin * PRICE_IN + pout * PRICE_OUT
    eng_cpu = sum(r["engine"]["cpu"] for r in rows)
    fallback = [r for r in rows if not any(p["passes"] for p in r["props"])]
    h_cpu = sum(r["engine"]["cpu"] + (r["repair"]["cpu"] if r.get("repair") else 0.0) for r in fallback)
    cost = {"L1": {"prompt_tokens": pin1, "completion_tokens": pout1, "usd": usd1},
            "LC": {"prompt_tokens": pin, "completion_tokens": pout, "usd": usd},
            "H": {"prompt_tokens": pin, "completion_tokens": pout, "engine_cpu_s": round(h_cpu, 2),
                  "usd": usd + h_cpu * CPU_USD_PER_SECOND},
            "E": {"engine_cpu_s": round(eng_cpu, 2), "usd": eng_cpu * CPU_USD_PER_SECOND}}
    for a in ARMS:
        k = arms[a]["right"]
        cost[a]["usd"] = round(cost[a]["usd"], 6)
        cost[a]["usd_per_right"] = round(cost[a]["usd"] / k, 6) if k else None
        if "prompt_tokens" in cost[a]:
            cost[a]["tokens_per_right"] = round((cost[a]["prompt_tokens"] + cost[a]["completion_tokens"]) / k, 1) if k else None
    secs = [sum(p["sec"] for p in r["props"]) for r in rows if r["props"]]
    out["cost"] = cost
    out["model_seconds"] = {"total": round(sum(secs), 1), "median_per_task": round(statistics.median(secs), 2) if secs else None,
                            "max_per_task": round(max(secs), 1) if secs else None}
    out["engine"] = {"cpu_total_s": round(eng_cpu, 2), "fits": sum(bool(r["engine"]["fits"]) for r in rows),
                     "passes": sum(bool(r["engine"]["passes"]) for r in rows), "errors": sum(bool(r["engine"].get("err")) for r in rows),
                     "repairs_run": sum(1 for r in rows if r.get("repair")),
                     "repairs_passing": sum(1 for r in rows if r.get("repair") and r["repair"]["passes"]),
                     "repairs_right": sum(1 for r in rows if r.get("repair") and r["repair"]["right"])}
    # sensitivity: the primary tests on tasks where no call failed
    clean = [r for r in rows if not any(p.get("err") for p in r["props"])]
    out["sensitivity_no_call_errors"] = {"tasks": len(clean), **primary(clean)} if clean else None
    return out


def main():
    doc = json.load(open(sys.argv[1]))
    res = summarize(doc)
    res["source_rows"] = sys.argv[1]
    with open(sys.argv[2], "w") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"check": res["check"], "arms": {a: res["arms"][a]["right"] for a in ARMS}, "primary": res["primary"]}, indent=1))


if __name__ == "__main__":
    main()
