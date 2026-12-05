"""String programs from three examples plus the unlabeled rows: sx.c's k lightest fits, how one is chosen, and
"clicks" (the true output of one or two rows the method picks), each next to the control it needs.

Arms, all without a model (percent of tasks with every held-out row right):
  legacy        study 31's engine: three examples, lightest fit (`full_column_views=False`, `top_k=1`)
  fix           the same with the unlabeled rows in the search and views ranked over all rows (`top_k=1`)
  lightest      the lightest of the k fits (the default order since the check of commit 28761d7)
  ast_ranker    the hand-set ranker of commit 28761d7 over the same k fits (opt-in, `order="ast"`)
  oracle_k      the best possible choice among the k fits: an upper bound for any way of choosing
  click 1, 2    active disambiguation with up to 1 or 2 clicks, judged on the rows not asked about
  same rows     the control for clicks: study 31's engine with the clicked rows as extra examples
  random rows   study 31's engine with as many extra examples drawn at random
A click is an extra labelled example. Without the "same rows" arm a click arm is compared with methods that were
given less; with it, most of the gain turns out to be the example (docs/check_28761d7.md, section 3).

Task sets:
  constructed   64 tasks written together with the ranker (40 "identifiable", 24 "ambiguous"): training rows
                that agree by accident (three names of three letters), held-out rows that do not. Useful to see
                whether a mechanism works; not a sample of real tasks. (`realistic` is its old name.)
  dates         study 31's 60 development tasks (dates, times, numbers; seed 100)
  prose, bustle study 31's test set (used) and study 30's; no program text is written for prose

Budget: `--max-exec N` (default 3,000,000 executed operations a search) gives the same numbers on every machine.
With a time limit (`--max-exec 0 --t 2.0`) the pool of fits, and with it up to 6 of 64 answers, depends on the
speed of the machine.

Optional arms with a model (`--backend ollama|openai`): direct answers (B), model-written Python (C, run only with
`--run-model-code`), multiple choice among the fits (D). None has been run so far.

Usage:
  python3 bench_hybrid31.py --set constructed
  python3 bench_hybrid31.py --set dates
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
    """The 64 constructed tasks: identifiable (40) and ambiguous (24), labelled by `split`."""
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


def mcnemar(a, b):
    """tasks only a has right, tasks only b has right, exact two-sided p"""
    n10 = sum(bool(x) and not y for x, y in zip(a, b))
    n01 = sum(bool(y) and not x for x, y in zip(a, b))
    n = n10 + n01
    p = 1.0 if n == 0 else min(1.0, 2.0 * sum(math.comb(n, i) for i in range(min(n10, n01) + 1)) / 2 ** n)
    return n10, n01, round(p, 4)


def load_tasks(name, limit=None):
    if name in ("constructed", "realistic"):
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


def legacy(ex, t_limit, max_exec=0):
    """study 31's engine, as registered: three (or more) examples, splitting, views from the examples, lightest fit"""
    return synthesize_strings(ex, time_limit=t_limit, max_exec=max_exec, split=True, patience=2,
                              use_views=True, full_column_views=False, top_k=1, unify=False)


def _right(r, te_in, te_out, excl=()):
    return bool(r is not None and _eval_unqueried(r, te_in, te_out, r["view_specs"], list(excl))[0])


ARMS = ("leg_right", "fix_right", "light_right", "ast_right", "oracle_k",
        "active_1c_right", "ctl_same_1c_right", "ctl_random_1c_right",
        "active_2c_right", "ctl_same_2c_right", "ctl_random_2c_right")


def run_benchmark(tasks, llm=None, t_limit=2.0, max_exec=0, top_k=8, m_dist=5, scrub_text=False, run_model_code=False,
                  seed=7000):
    rows = []
    T = None if max_exec else t_limit                    # an execution cap replaces the time limit
    for ti, t in enumerate(tasks):
        tr_in, tr_out, te_in, te_out = t["train_in"], t["train_out"], t["test_in"], t["test_out"]
        ex = list(zip(tr_in, tr_out))
        rec = {"name": t["name"], "category": t.get("category", "all"), "split": t.get("split", "all"), "n_test": len(te_out)}

        r_leg = legacy(ex, T, max_exec)
        rec["leg_solved"], rec["leg_right"] = r_leg is not None, _right(r_leg, te_in, te_out)
        r_fix = synthesize_strings(ex, time_limit=T, max_exec=max_exec, unlabeled=te_in, split=True, patience=2,
                                   use_views=True, full_column_views=True, top_k=1, unify=False)
        rec["fix_solved"], rec["fix_right"] = r_fix is not None, _right(r_fix, te_in, te_out)

        r_top, meta = H.synthesize_topk(tr_in, tr_out, te_in, time_limit=T, max_exec=max_exec, top_k=top_k, order="lightest")
        rec.update({"top_solved": r_top is not None, "light_right": False, "ast_right": False, "oracle_k": False, "n_fits": 0,
                    "cpu": round(meta.get("cpu", 0.0), 4), "exec": int(meta.get("exec", 0))})
        asked = {1: [], 2: []}
        for k in (1, 2):
            rec[f"active_{k}c_right"] = False
        if r_top is not None:
            fits, specs = r_top["fits_found"], r_top["view_specs"]
            rec["n_fits"] = len(fits)
            rec["light_right"] = _right(r_top, te_in, te_out)
            f_ast, _ = H.choose_fit(fits, tr_in, tr_out, te_in, view_specs=specs, order="ast")
            rec["ast_right"] = H.eval_fit_rows(f_ast, te_in, view_specs=specs) == te_out
            rec["oracle_k"] = any(H.eval_fit_rows(f, te_in, view_specs=specs) == te_out for f in fits)
            row_to_label = {tuple(r): y for r, y in zip(te_in, te_out)}

            def user_click(row, _opts, lookup=row_to_label):
                return lookup[tuple(row)]

            for k in (1, 2):                             # clicks, judged on the rows that were not asked about
                f_k, ad = H.active_disambiguate(fits, tr_in, tr_out, te_in, user_click, view_specs=specs, max_clicks=k)
                asked[k] = list(ad["queried_rows"])
                rec[f"active_{k}c_right"] = bool(_eval_unqueried(f_k, te_in, te_out, specs, asked[k])[0])
            if not scrub_text:
                rec["program"] = r_top["text"]
        rng = random.Random(seed + ti)
        for k in (1, 2):                                 # the controls: the same number of extra examples for the old engine
            rec[f"active_{k}c_clicks"] = len(asked[k])
            if not asked[k]:
                rec[f"ctl_same_{k}c_right"] = rec[f"ctl_random_{k}c_right"] = rec["leg_right"]
                continue
            rec[f"ctl_same_{k}c_right"] = _right(legacy(ex + [(te_in[j], te_out[j]) for j in asked[k]], T, max_exec), te_in, te_out, asked[k])
            rq = rng.sample(range(len(te_in)), len(asked[k]))
            rec[f"ctl_random_{k}c_right"] = _right(legacy(ex + [(te_in[j], te_out[j]) for j in rq], T, max_exec), te_in, te_out, rq)

        # arms with a model (only with --backend); none has been run so far
        if llm is not None:
            r_d, meta_d = H.synthesize_with_slm(
                tr_in, tr_out, te_in, llm, time_limit=T, max_exec=max_exec, top_k=top_k, m_dist=m_dist,
                use_views=True, full_column_views=True, split=True, patience=2, fallback_constants=True,
            )
            d_right = bool(r_d and [r_d["run"](x) for x in te_in] == te_out)
            b_outs, meta_b = H.arm_direct_transduction(tr_in, tr_out, te_in, llm)
            c_outs, meta_c = H.arm_python_passk(tr_in, tr_out, te_in, llm, k=5, allow_model_code=run_model_code)
            rec.update({
                "arm_b_right": bool(b_outs is not None and b_outs == te_out), "arm_b_calls": meta_b["llm_calls"],
                "arm_c_right": None if meta_c.get("skipped") else bool(c_outs is not None and c_outs == te_out),
                "arm_c_fits": meta_c["fits"],
                "arm_d_right": d_right, "arm_d_calls": meta_d["llm_calls"],
                "arm_d_abstained": bool(meta_d.get("abstained", False)),
            })
        rows.append(rec)
    return rows


def _sub_summary(sub):
    n = max(1, len(sub))

    def pct(k):
        return round(100.0 * sum(bool(r[k]) for r in sub) / n, 1)

    out = {"n": len(sub)}
    out.update({k: pct(k) for k in ARMS})
    out["active_1c_mean_clicks"] = round(sum(r["active_1c_clicks"] for r in sub) / n, 2)
    out["active_2c_mean_clicks"] = round(sum(r["active_2c_clicks"] for r in sub) / n, 2)
    if sub and "arm_d_right" in sub[0]:
        out.update({"arm_b_right": pct("arm_b_right"), "arm_d_mc_right": pct("arm_d_right"), "arm_d_abstain_rate": pct("arm_d_abstained")})
        if sub[0]["arm_c_right"] is not None:
            out["arm_c_right"] = pct("arm_c_right")
    return out


COMPARISONS = (("lightest of k - legacy", "light_right", "leg_right"),
               ("ranker - lightest of k", "ast_right", "light_right"),
               ("click 1 - same rows", "active_1c_right", "ctl_same_1c_right"),
               ("click 2 - same rows", "active_2c_right", "ctl_same_2c_right"),
               ("same rows - random rows, 1", "ctl_same_1c_right", "ctl_random_1c_right"),
               ("same rows - random rows, 2", "ctl_same_2c_right", "ctl_random_2c_right"))


def summarize(rows, label=""):
    n = len(rows)
    diffs = {}
    for i, (name, a, b) in enumerate(COMPARISONS):
        xa, xb = [r[a] for r in rows], [r[b] for r in rows]
        d, lo, hi = paired_bootstrap(xa, xb, seed=i)
        only_a, only_b, p = mcnemar(xa, xb)
        diffs[name] = {"points": round(d, 1), "ci95": [round(lo, 1), round(hi, 1)], "only first": only_a, "only second": only_b, "mcnemar p": p}
    return {
        "label": label,
        "n_tasks": n,
        "mean_test_rows": round(sum(r["n_test"] for r in rows) / max(1, n), 2),
        "overall": _sub_summary(rows),
        "mean_fits_collected": round(sum(r["n_fits"] for r in rows) / max(1, n), 2),
        "mean_cpu_s": round(sum(r["cpu"] for r in rows) / max(1, n), 3),
        "paired": diffs,
        "by_split": {sp: _sub_summary([r for r in rows if r["split"] == sp]) for sp in sorted({r["split"] for r in rows})},
        "by_category": {c: _sub_summary([r for r in rows if r["category"] == c]) for c in sorted({r["category"] for r in rows})},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", dest="dataset", default="constructed",
                    choices=["constructed", "realistic", "identifiable", "ambiguous", "dates", "prose", "bustle"])
    ap.add_argument("--backend", default="none", choices=["none", "ollama", "openai"])
    ap.add_argument("--model", default="qwen2.5:3b")
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--max-exec", type=int, default=3_000_000, help="executed operations a search (0: use the time limit --t)")
    ap.add_argument("--t", type=float, default=2.0, help="CPU seconds a search, used only with --max-exec 0")
    ap.add_argument("--topk", type=int, default=8)
    ap.add_argument("--m", type=int, default=5)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--run-model-code", action="store_true", help="arm C: run Python written by the model (see slm_hybrid.eval_python_restricted)")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    name = "constructed" if args.dataset == "realistic" else args.dataset
    tasks = load_tasks(name, limit=args.limit)
    llm = make_backend(args)
    t0 = time.time()
    rows = run_benchmark(tasks, llm=llm, t_limit=args.t, max_exec=args.max_exec, top_k=args.topk, m_dist=args.m,
                         scrub_text=name == "prose", run_model_code=args.run_model_code)
    budget = f"{args.max_exec} executions" if args.max_exec else f"{args.t} s"
    summary = summarize(rows, label=f"{name} | {llm.name if llm else 'no model'} | k={args.topk} | {budget} a search")
    summary["wall_seconds"] = round(time.time() - t0, 2)
    out_path = args.out or os.path.join(RES, f"bench_hybrid31_{name}.json")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    json.dump({"summary": summary, "rows": rows}, open(out_path, "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
