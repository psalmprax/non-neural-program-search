"""Hybrid synthesis benchmark over sx.c top-K exact fits:
  - Explicitly separates IDENTIFIABLE tasks (solvable from train_in, train_out, unlabeled te_in with ZERO
    LLM calls and ZERO clicks) from genuinely AMBIGUOUS tasks (information-theoretically unidentifiable
    without a user click or external prior).
  - Evaluates real non-peeking methods (ZERO cheating NoisyOracleSLM):
      * Legacy Study 31 (`full_column_views=False`, `top_k=1`)
      * Arm A: views.py full-column fix + lightest-first (`top_k=1`, 0 LLM, 0 clicks)
      * Arm A+: Zero-LLM FlashFill-style syntactic AST + token-boundary ranker (`top_k=8`, 0 LLM, 0 clicks)
      * Arm E1 / E2: 1-click & 2-click Version-Space Active Disambiguation (evaluated strictly on the
        UNQUERIED held-out test rows to prevent any train/query overlap!)
      * Optional real SLM arms (`--backend ollama` or `--backend openai`):
          - Arm B: Direct SLM transduction
          - Arm C: Sandboxed Python pass@5 (receiving unlabeled `te_in` symmetrically with sx.c)
          - Arm D: Contrastive Multiple-Choice SLM with logprob-margin abstention

Usage:
  python3 bench_hybrid31.py --set realistic --t 2.0
  python3 bench_hybrid31.py --set identifiable --t 2.0
  python3 bench_hybrid31.py --set ambiguous --t 2.0
  python3 bench_hybrid31.py --set dates --t 2.0
"""
import argparse
import calendar
import datetime as dt
import json
import math
import os
import random
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
RES = os.path.join(HERE, "..", "results")

import devtasks31  # noqa: E402
import slm_hybrid as H  # noqa: E402
from nnps.strings import synthesize_strings  # noqa: E402


_EU_FMTS = [
    ("iso", lambda d: d.strftime("%Y-%m-%d")),
    ("monthname", lambda d: calendar.month_name[d.month]),
    ("mon_yr", lambda d: f"{calendar.month_abbr[d.month]} {d.year}"),
    ("quarter", lambda d: f"Q{(d.month - 1) // 3 + 1}-{d.year}"),
    ("day_mon", lambda d: f"{d.day} {calendar.month_abbr[d.month]}"),
]


def make_identifiable_tasks(seed=31, n_test=22):
    """40 tasks where (train_in, train_out, unlabeled te_in) genuinely contains enough format-coverage or
    token-boundary information to identify the exact generalizing program with ZERO LLM calls and ZERO clicks:
      - DateTime_Coverage (10): DD/MM/YYYY dates where train has day <= 12, test has day 13..28
      - Substring_Overfit (12): variable-length names/emails/codes where train rows share 3-char first tokens
      - Multicolumn_Split (10): multi-column split formatting with uniform 3-char train first names
      - NumericRange_Identifiable (8): 50-wide range bucketing ("104" -> "100-149")
    """
    rng = random.Random(seed)
    tasks = []

    # 1. EU DD/MM/YYYY where training rows all have day <= 12, held-out have day 13..28
    for i in range(10):
        tag, fn = _EU_FMTS[i % len(_EU_FMTS)]
        tr_d = [dt.datetime(rng.randint(2015, 2025), rng.randint(1, 12), rng.randint(1, 12)) for _ in range(3)]
        te_d = [dt.datetime(rng.randint(2015, 2025), rng.randint(1, 12), rng.randint(13, 28) if j < 15 else rng.randint(1, 12))
                for j in range(n_test)]
        tasks.append({
            "name": f"eu_date_{tag}_{i:02d}", "category": "DateTime_Coverage", "split": "identifiable",
            "train_in": [[d.strftime("%d/%m/%Y")] for d in tr_d], "train_out": [fn(d) for d in tr_d],
            "test_in": [[d.strftime("%d/%m/%Y")] for d in te_d], "test_out": [fn(d) for d in te_d],
        })

    # 2. Substring overfitting: 3 training rows share identical first-token length (3 chars)
    short_names = ["Ann", "Bob", "Tim", "Sam", "Joe", "Amy", "Ben", "Eve", "Max", "Zoe"]
    long_names = ["Christopher", "Elizabeth", "Alexander", "Benjamin", "Victoria", "Al", "Jo", "Maria", "Li", "Catherine", "Matthew", "Olivia"]
    lasts = ["Smith", "Lee", "Diaz", "Gonzalez", "Wu", "Patel", "OConnor", "Kim", "Brown", "Miller", "Clark", "Wright"]
    domains = ["acme.com", "globex.org", "initech.net", "hooli.io", "umbrella.co"]
    for i in range(12):
        mode = i % 6
        tr_in, tr_out, te_in, te_out = [], [], [], []
        if mode == 0:
            for _ in range(3):
                first, last = rng.choice(short_names), rng.choice(lasts)
                tr_in.append([f"{first} {last}"])
                tr_out.append(first)
            for _ in range(n_test):
                first, last = rng.choice(long_names), rng.choice(lasts)
                te_in.append([f"{first} {last}"])
                te_out.append(first)
        elif mode == 1:
            for _ in range(3):
                first, last, dm = rng.choice(short_names).lower(), rng.choice(lasts).lower(), rng.choice(domains)
                tr_in.append([f"{first}.{last}@{dm}"])
                tr_out.append(first.upper())
            for _ in range(n_test):
                first, last, dm = rng.choice(long_names).lower(), rng.choice(lasts).lower(), rng.choice(domains)
                te_in.append([f"{first}.{last}@{dm}"])
                te_out.append(first.upper())
        elif mode == 2:
            for _ in range(3):
                first, last = rng.choice(short_names), rng.choice(lasts)
                tr_in.append([f"{first} {last}"])
                tr_out.append(last)
            for _ in range(n_test):
                first, last = rng.choice(long_names), rng.choice(lasts)
                te_in.append([f"{first} {last}"])
                te_out.append(last)
        elif mode == 3:
            for _ in range(3):
                p, num = "".join(rng.choices("ABCDEFGH", k=3)), str(rng.randint(100, 999))
                tr_in.append([f"{p}-{num}"])
                tr_out.append(p)
            for _ in range(n_test):
                p, num = "".join(rng.choices("ABCDEFGH", k=rng.choice([2, 4, 5, 6]))), str(rng.randint(10, 9999))
                te_in.append([f"{p}-{num}"])
                te_out.append(p)
        elif mode == 4:
            for _ in range(3):
                p, sfx = "".join(rng.choices("ABCDEFGH", k=3)), str(rng.randint(100, 999))
                tr_in.append([f"{p}-{sfx}"])
                tr_out.append(sfx)
            for _ in range(n_test):
                p, sfx = "".join(rng.choices("ABCDEFGH", k=rng.choice([2, 4, 5]))), str(rng.randint(10, 99999))
                te_in.append([f"{p}-{sfx}"])
                te_out.append(sfx)
        else:
            # Domain after '@' where local part is coincidentally 7 chars on train
            for _ in range(3):
                first, dm = rng.choice(short_names).lower() + "." + rng.choice(["lee", "kim", "wu1"]), rng.choice(domains)
                tr_in.append([f"{first}@{dm}"])
                tr_out.append(dm)
            for _ in range(n_test):
                first, last, dm = rng.choice(long_names).lower(), rng.choice(lasts).lower(), rng.choice(domains)
                te_in.append([f"{first}.{last}@{dm}"])
                te_out.append(dm)
        tasks.append({"name": f"substr_overfit_{mode}_{i:02d}", "category": "Substring_Overfit", "split": "identifiable",
                      "train_in": tr_in, "train_out": tr_out, "test_in": te_in, "test_out": te_out})

    # 3. Multi-column split formatting with coincidentally uniform 3-char train first names (distinct cities on train!)
    cities = ["NYC", "LA", "Boston", "Austin", "San Francisco", "Rome", "Tokyo", "Berlin"]
    for i in range(10):
        mode = i % 2
        tr_in, tr_out, te_in, te_out = [], [], [], []
        tr_cities = rng.sample(cities[:5], 3)
        if mode == 0:
            for c in tr_cities:
                first, last = rng.choice(short_names), rng.choice(lasts)
                tr_in.append([f"{first} {last}", c])
                tr_out.append(f"{last}, {first[0]}. ({c})")
            for _ in range(n_test):
                first, last, c = rng.choice(long_names), rng.choice(lasts), rng.choice(cities)
                te_in.append([f"{first} {last}", c])
                te_out.append(f"{last}, {first[0]}. ({c})")
        else:
            for c in tr_cities:
                first, last = rng.choice(short_names), rng.choice(lasts)
                tr_in.append([f"{first} {last}", c])
                tr_out.append(f"{first.lower()}.{last.lower()}@{c.lower()}.org")
            for _ in range(n_test):
                first, last, c = rng.choice(long_names), rng.choice(lasts), rng.choice(cities)
                te_in.append([f"{first} {last}", c])
                te_out.append(f"{first.lower()}.{last.lower()}@{c.lower()}.org")
        tasks.append({"name": f"multicol_{mode}_{i:02d}", "category": "Multicolumn_Split", "split": "identifiable",
                      "train_in": tr_in, "train_out": tr_out, "test_in": te_in, "test_out": te_out})

    # 4. Identifiable 50-wide numeric range bucketing ("134" -> "100-149") with offsets spanning > 25 so floor50 is unique
    def _range50(v):
        lo = math.floor(v / 50) * 50
        return f"{lo}-{lo + 49}"

    for i in range(8):
        bases = rng.sample([50, 100, 150, 200, 250, 300], 3)
        offsets = [rng.randint(1, 9), rng.randint(12, 24), rng.randint(26, 48)]
        rng.shuffle(offsets)
        tr_v = [b + off for b, off in zip(bases, offsets)]
        te_v = [round(rng.uniform(1, 500), rng.choice([0, 1])) for _ in range(n_test)]
        tasks.append({
            "name": f"num_range50_{i:02d}", "category": "NumericRange_Identifiable", "split": "identifiable",
            "train_in": [[f"{v:g}"] for v in tr_v], "train_out": [_range50(v) for v in tr_v],
            "test_in": [[f"{v:g}"] for v in te_v], "test_out": [_range50(v) for v in te_v],
        })

    return tasks


def make_ambiguous_tasks(seed=31, n_test=22):
    """24 genuinely information-theoretically ambiguous tasks under (train_in, train_out, unlabeled te_in) alone.
    No zero-click algorithm can identify these above prior/chance; an honest SLM should abstain and
    1-2 click version-space active disambiguation resolves them:
      - DateTime_Ambiguous (6): ALL rows have day <= 12, train has day == month (US vs EU unidentifiable!)
      - DateTimeRounding_Ambiguous (10): train minutes collide across floor60/floor30/floor15/ceil30/round30
      - NumericRounding_Ambiguous (8): train numbers collide across floor5/floor10/round10/ceil10
    """
    rng = random.Random(seed + 777)
    tasks = []

    # 1. Genuinely ambiguous US vs EU dates (day <= 12 everywhere; train has day == month)
    for i in range(6):
        tag, fn = _EU_FMTS[i % len(_EU_FMTS)]
        tr_d = []
        for _ in range(3):
            m = rng.randint(1, 12)
            tr_d.append(dt.datetime(rng.randint(2018, 2025), m, m))
        te_d = []
        for _ in range(n_test):
            m = rng.randint(1, 12)
            day = rng.choice([x for x in range(1, 13) if x != m])
            te_d.append(dt.datetime(rng.randint(2018, 2025), m, day))
        tasks.append({
            "name": f"ambig_date_{tag}_{i:02d}", "category": "DateTime_Ambiguous", "split": "ambiguous",
            "train_in": [[d.strftime("%d/%m/%Y")] for d in tr_d], "train_out": [fn(d) for d in tr_d],
            "test_in": [[d.strftime("%d/%m/%Y")] for d in te_d], "test_out": [fn(d) for d in te_d],
        })

    # 2. Ambiguous time rounding (train minutes 0..8 collide across multiple rounding granularities)
    time_modes = [("floor30", 30, "floor"), ("floor15", 15, "floor"), ("ceil30", 30, "ceil"), ("round30", 30, "round")]
    for i in range(10):
        tag, step, mode = time_modes[i % len(time_modes)]

        def _tapply(d, step=step, mode=mode):
            m = d.hour * 60 + d.minute
            lo = m - m % step
            hi = lo if m % step == 0 else lo + step
            mm = lo if mode == "floor" else (hi if mode == "ceil" else (lo if (m % step) * 2 < step else lo + step))
            t = dt.datetime(2000, 1, 1) + dt.timedelta(minutes=mm)
            return f"{t.hour:02d}:{t.minute:02d}"

        tr_d = [dt.datetime(2000, 1, 1, rng.randint(8, 20), rng.choice([0, 2, 5, 8]) if mode == "floor" else 0) for _ in range(3)]
        te_d = [dt.datetime(2000, 1, 1, rng.randint(0, 22), rng.randint(0, 59)) for _ in range(n_test)]
        tasks.append({
            "name": f"ambig_time_{tag}_{i:02d}", "category": "DateTimeRounding_Ambiguous", "split": "ambiguous",
            "train_in": [[f"{d.hour:02d}:{d.minute:02d}"] for d in tr_d], "train_out": [_tapply(d) for d in tr_d],
            "test_in": [[f"{d.hour:02d}:{d.minute:02d}"] for d in te_d], "test_out": [_tapply(d) for d in te_d],
        })

    # 3. Ambiguous numeric rounding (train inputs collide across floor5/floor10/round10/ceil10)
    num_specs = [
        ("floor5", lambda v: f"{math.floor(v / 5) * 5}"),
        ("round10", lambda v: f"{math.floor(v / 10 + 0.5) * 10}"),
        ("ceil10", lambda v: f"{math.ceil(v / 10) * 10}"),
    ]
    for i in range(8):
        tag, fn = num_specs[i % len(num_specs)]
        if tag == "floor5":
            tr_v = [rng.choice([10, 20, 30, 40, 50]) + rng.choice([0, 1, 2]) for _ in range(3)]
        else:
            tr_v = [rng.choice([10, 20, 30, 40, 50, 60, 70, 80, 90]) for _ in range(3)]
        te_v = [round(rng.uniform(1, 500), rng.choice([0, 1])) for _ in range(n_test)]
        tasks.append({
            "name": f"ambig_num_{tag}_{i:02d}", "category": "NumericRounding_Ambiguous", "split": "ambiguous",
            "train_in": [[f"{v:g}"] for v in tr_v], "train_out": [fn(v) for v in tr_v],
            "test_in": [[f"{v:g}"] for v in te_v], "test_out": [fn(v) for v in te_v],
        })

    return tasks


def make_realistic_tasks(seed=31, n_test=22):
    """Combined 64-task suite with explicit `split` labels separating identifiable (40) vs ambiguous (24)."""
    return make_identifiable_tasks(seed=seed, n_test=n_test) + make_ambiguous_tasks(seed=seed, n_test=n_test)


def paired_bootstrap(a, b, n_resamp=5000, seed=0):
    rng = np.random.default_rng(seed)
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    d = a - b
    mean = float(d.mean() * 100.0)
    idx = rng.integers(0, len(d), size=(n_resamp, len(d)))
    means = d[idx].mean(axis=1) * 100.0
    lo, hi = float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))
    return mean, lo, hi


def load_tasks(name, limit=None):
    if name == "realistic":
        tasks = make_realistic_tasks()
    elif name == "identifiable":
        tasks = make_identifiable_tasks()
    elif name == "ambiguous":
        tasks = make_ambiguous_tasks()
    elif name == "dates":
        tasks = devtasks31.make(seed=100, n=60)
        for t in tasks:
            t["category"] = t["name"][:4]
            t["split"] = "dates"
    elif name == "prose":
        import prose31
        tasks = [t for t in prose31.load() if t["test_out"]]
        for t in tasks:
            t["category"] = ",".join(t.get("features", [])[:2]) or "PROSE"
            t["split"] = "prose"
    elif name == "bustle":
        import run30
        tasks = run30.load_set("bustle")
        for i, t in enumerate(tasks):
            t.setdefault("name", f"bustle_{i}")
            t["category"] = "BUSTLE"
            t["split"] = "bustle"
    else:
        raise ValueError(f"unknown set: {name}")
    return tasks[:limit] if limit else tasks


def make_backend(args):
    if args.backend == "none":
        return None
    if args.backend == "ollama":
        return H.OllamaBackend(model=args.model, host=args.base_url or "http://127.0.0.1:11434")
    if args.backend == "openai":
        return H.OpenAICompatBackend(model=args.model, base_url=args.base_url or "http://127.0.0.1:8080/v1")
    raise ValueError(f"unknown backend: {args.backend}")


def _eval_unqueried(fit, te_in, te_out, view_specs, queried_rows):
    """Evaluate strictly on UNQUERIED held-out test rows (excluding both queried indices and any duplicate
    test rows with identical inputs to a queried row)."""
    qset = set(queried_rows)
    q_inputs = {tuple(te_in[q]) for q in qset if 0 <= q < len(te_in)}
    outs = H.eval_fit_rows(fit, te_in, view_specs=view_specs)
    rem = [(outs[j], te_out[j]) for j in range(len(te_out)) if j not in qset and tuple(te_in[j]) not in q_inputs]
    if not rem:
        return True, 1.0
    right = all(a == b for a, b in rem)
    share = sum(a == b for a, b in rem) / len(rem)
    return right, share


def run_benchmark(tasks, llm=None, t_limit=2.0, top_k=8, m_dist=5, scrub_text=False):
    rows = []
    for t in tasks:
        tr_in, tr_out, te_in, te_out = t["train_in"], t["train_out"], t["test_in"], t["test_out"]
        ex = list(zip(tr_in, tr_out))

        # 1. Legacy Study 31 baseline (full_column_views=False, no unlabeled, top_k=1)
        r_leg = synthesize_strings(ex, time_limit=t_limit, split=True, patience=2,
                                   use_views=True, full_column_views=False, top_k=1, unify=False)
        leg_solved = r_leg is not None
        leg_right = bool(r_leg and all(r_leg["run"](x) == y for x, y in zip(te_in, te_out)))

        # 2. Arm A: views.py full-column fix + lightest-first (top_k=1, 0 LLM, 0 clicks)
        r_fix = synthesize_strings(ex, time_limit=t_limit, unlabeled=te_in, split=True, patience=2,
                                   use_views=True, full_column_views=True, top_k=1, unify=False)
        fix_solved = r_fix is not None
        fix_right = bool(r_fix and all(r_fix["run"](x) == y for x, y in zip(te_in, te_out)))

        # 3. Arm A+: Zero-LLM FlashFill-style syntactic AST + token-boundary ranker over sx.c top-K fits
        r_ast, meta_ast = H.synthesize_with_ast_ranker(
            tr_in, tr_out, te_in, time_limit=t_limit, top_k=top_k,
            use_views=True, full_column_views=True, split=True, patience=2,
        )
        oracle_k = False
        ast_solved = r_ast is not None
        ast_right = False
        ast_row_share = 0.0
        n_fits = 0
        e1_right, e1_clicks = False, 0
        e2_right, e2_clicks = False, 0

        if r_ast is not None:
            fits = r_ast["fits_found"]
            specs = r_ast["view_specs"]
            n_fits = len(fits)
            for f in fits:
                if H.eval_fit_rows(f, te_in, view_specs=specs) == te_out:
                    oracle_k = True
                    break
            ast_outs = [r_ast["run"](x) for x in te_in]
            ast_right = ast_outs == te_out
            ast_row_share = sum(a == b for a, b in zip(ast_outs, te_out)) / max(1, len(te_out))

            # 4. Arm E1 & E2: 1-click and 2-click Version-Space Active Disambiguation (no peeking!)
            row_to_label = {tuple(r): y for r, y in zip(te_in, te_out)}

            def user_click(row, _opts, lookup=row_to_label):
                return lookup[tuple(row)]

            f1_ch, ad1 = H.active_disambiguate(fits, tr_in, tr_out, te_in, user_click, view_specs=specs, max_clicks=1)
            e1_right, _ = _eval_unqueried(f1_ch, te_in, te_out, specs, ad1["queried_rows"])
            e1_clicks = ad1["clicks"]

            f2_ch, ad2 = H.active_disambiguate(fits, tr_in, tr_out, te_in, user_click, view_specs=specs, max_clicks=2)
            e2_right, _ = _eval_unqueried(f2_ch, te_in, te_out, specs, ad2["queried_rows"])
            e2_clicks = ad2["clicks"]

        rec = {
            "name": t["name"],
            "category": t.get("category", "all"),
            "split": t.get("split", "all"),
            "n_test": len(te_out),
            "leg_solved": leg_solved, "leg_right": leg_right,
            "fix_solved": fix_solved, "fix_right": fix_right,
            "oracle_k": oracle_k, "n_fits": n_fits,
            "ast_solved": ast_solved, "ast_right": ast_right, "ast_row_share": round(ast_row_share, 4),
            "ast_cpu": round(meta_ast.get("cpu", 0.0), 4),
            "active_1c_right": e1_right, "active_1c_clicks": e1_clicks,
            "active_2c_right": e2_right, "active_2c_clicks": e2_clicks,
        }

        # Optional real SLM arms (only when a live --backend ollama / openai is configured!)
        if llm is not None:
            r_d, meta_d = H.synthesize_with_slm(
                tr_in, tr_out, te_in, llm, time_limit=t_limit, top_k=top_k, m_dist=m_dist,
                use_views=True, full_column_views=True, split=True, patience=2, fallback_constants=True,
            )
            d_right = bool(r_d and [r_d["run"](x) for x in te_in] == te_out)
            b_outs, meta_b = H.arm_direct_transduction(tr_in, tr_out, te_in, llm)
            b_right = bool(b_outs is not None and b_outs == te_out)
            c_outs, meta_c = H.arm_python_passk(tr_in, tr_out, te_in, llm, k=5)
            c_right = bool(c_outs is not None and c_outs == te_out)
            rec.update({
                "arm_b_right": b_right, "arm_b_calls": meta_b["llm_calls"],
                "arm_c_right": c_right, "arm_c_fits": meta_c["fits"],
                "arm_d_right": d_right, "arm_d_calls": meta_d["llm_calls"],
                "arm_d_abstained": bool(meta_d.get("abstained", False)),
            })

        if not scrub_text and r_ast is not None:
            rec["ast_program"] = r_ast["text"]
        rows.append(rec)
    return rows


def _sub_summary(sub):
    n = max(1, len(sub))

    def pct(k):
        return round(100.0 * sum(bool(r[k]) for r in sub) / n, 1)

    out = {
        "n": len(sub),
        "leg_right": pct("leg_right"),
        "fix_right": pct("fix_right"),
        "ast_ranker_right": pct("ast_right"),
        "active_1c_right": pct("active_1c_right"),
        "active_1c_mean_clicks": round(sum(r["active_1c_clicks"] for r in sub) / n, 2),
        "active_2c_right": pct("active_2c_right"),
        "active_2c_mean_clicks": round(sum(r["active_2c_clicks"] for r in sub) / n, 2),
        "oracle_k_right": pct("oracle_k"),
    }
    if sub and "arm_d_right" in sub[0]:
        out.update({
            "arm_b_right": pct("arm_b_right"),
            "arm_c_right": pct("arm_c_right"),
            "arm_d_mc_right": pct("arm_d_right"),
            "arm_d_abstain_rate": pct("arm_d_abstained"),
        })
    return out


def summarize(rows, label=""):
    n = len(rows)

    def pct(k):
        return round(100.0 * sum(bool(r[k]) for r in rows) / max(1, n), 1)
    by_split = {sp: _sub_summary([r for r in rows if r["split"] == sp]) for sp in sorted({r["split"] for r in rows})}
    by_cat = {cat: _sub_summary([r for r in rows if r["category"] == cat]) for cat in sorted({r["category"] for r in rows})}

    ident_rows = [r for r in rows if r["split"] == "identifiable"] or rows
    ast_vs_fix = paired_bootstrap([r["ast_right"] for r in ident_rows], [r["fix_right"] for r in ident_rows])
    ast_vs_leg = paired_bootstrap([r["ast_right"] for r in ident_rows], [r["leg_right"] for r in ident_rows])
    e2_vs_ast = paired_bootstrap([r["active_2c_right"] for r in rows], [r["ast_right"] for r in rows])

    return {
        "label": label,
        "n_tasks": n,
        "mean_test_rows": round(sum(r["n_test"] for r in rows) / max(1, n), 2),
        "overall": _sub_summary(rows),
        "mean_fits_collected": round(sum(r["n_fits"] for r in rows) / max(1, n), 2),
        "mean_cpu_s": round(sum(r["ast_cpu"] for r in rows) / max(1, n), 3),
        "diffs_pp_95ci": {
            "identifiable: ast_ranker - legacy": [round(x, 1) for x in ast_vs_leg],
            "identifiable: ast_ranker - fix": [round(x, 1) for x in ast_vs_fix],
            "all: active_2c - ast_ranker": [round(x, 1) for x in e2_vs_ast],
        },
        "by_split": by_split,
        "by_category": by_cat,
        "leg_solved_pct": pct("leg_solved"),
        "fix_solved_pct": pct("fix_solved"),
        "ast_solved_pct": pct("ast_solved"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", dest="dataset", default="realistic",
                    choices=["realistic", "identifiable", "ambiguous", "dates", "prose", "bustle"])
    ap.add_argument("--backend", default="none", choices=["none", "ollama", "openai"])
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--t", type=float, default=2.0)
    ap.add_argument("--topk", type=int, default=8)
    ap.add_argument("--m", type=int, default=5)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    tasks = load_tasks(args.dataset, limit=args.limit)
    llm = make_backend(args)
    scrub = args.dataset == "prose"
    t0 = time.time()
    rows = run_benchmark(tasks, llm=llm, t_limit=args.t, top_k=args.topk, m_dist=args.m, scrub_text=scrub)
    bname = llm.name if llm else "zero_llm_plus_active"
    summary = summarize(rows, label=f"{args.dataset} | {bname} | topk={args.topk} t={args.t}s")
    summary["wall_seconds"] = round(time.time() - t0, 2)
    out_path = args.out or os.path.join(RES, f"bench_hybrid31_{args.dataset}.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    json.dump({"summary": summary, "rows": rows}, open(out_path, "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
