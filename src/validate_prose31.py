"""PROSE Transformation.Text (study 31's test set, 327 tasks with held-out examples; used, so exploratory): sx.c's k
lightest fits with the unlabeled rows in the search, and the ways of choosing one of them.

Arms (right: every held-out output exactly equal):
  lightest_topk   the lightest of the k fits (the default order)
  ast_ranker      the hand-set ranker of commit 28761d7 (opt-in)
  oracle_topk     the best possible choice among the k fits: the ceiling of any way of choosing
  active_1c, 2c   up to 1 or 2 clicks (the true output of a row the method picks); judged on the other rows
  same rows       with --controls: study 31's engine with the clicked rows as extra examples, the control a click needs
  slm_mc ...      with a model endpoint: multiple choice among the fits (not run so far)
`etl_ref` is study 31's registered run (results/study31/etl_prose.json); analyze_hybrid31.py adds the language model.

First run, on commit 28761d7 (docs/check_28761d7.md): ranker 32.4%, lightest 44.6%, best possible choice 51.7%,
against 43.7% for study 31's engine and 76.1% for the language model.

Data hygiene (`docs/prereg_study31.md`): PROSE example text, prompts, model replies and program text (which holds
constants taken from the examples) are never written to the output JSON: task folder names, feature labels, row
numbers, counts and scores only. `--save-pools DIR` writes the fits themselves, for experiments with choosing, and
refuses a DIR inside this repository.

Usage:
  python3 src/validate_prose31.py --check-only
  python3 src/validate_prose31.py --dataset prose --only-heldout --controls
  python3 src/validate_prose31.py --dataset prose --top-k 8 --ollama-model qwen2.5:3b
  python3 src/validate_prose31.py --dataset dates --top-k 8 --time-limit 3.0
"""
import argparse
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import bench_hybrid31 as B31  # noqa: E402
import devtasks31  # noqa: E402
import prose31  # noqa: E402
import slm_hybrid as SH  # noqa: E402
from explore31 import answer_at  # noqa: E402
from nnps.strings import synthesize_strings  # noqa: E402

RES = os.path.join(HERE, "..", "results")
EXPECTED_PROSE_SHA256 = "59ccebcd2fcfbb124204275f3e63575eb690e8a5cbeb989d64f767d81145e409"
STRING_ONLY = frozenset({"Substring", "Concatenation", "Casing", "Conditional", "Multicolumn"})


def boot_diff(d, seed, n=10000):
    """Paired bootstrap over tasks matching analyze_study31.py (percentage points, 95% CI, two-sided p)."""
    d = np.asarray(d, dtype=float)
    if len(d) == 0:
        return 0.0, [0.0, 0.0], 1.0
    rng = np.random.default_rng(seed)
    bs = d[rng.integers(0, len(d), (n, len(d)))].mean(1)
    p = min(1.0, 2.0 * min((np.sum(bs <= 0) + 1) / (n + 1), (np.sum(bs >= 0) + 1) / (n + 1))) if d.any() else 1.0
    return (
        round(100.0 * float(d.mean()), 2),
        [round(100.0 * float(np.percentile(bs, 2.5)), 2), round(100.0 * float(np.percentile(bs, 97.5)), 2)],
        round(float(p), 4),
    )


def exact_mcnemar(base_arr, new_arr):
    """Exact two-sided McNemar test: [only_new, only_base, p]."""
    a = np.asarray(base_arr, dtype=int)
    b = np.asarray(new_arr, dtype=int)
    n01 = int(np.sum((a == 0) & (b == 1)))
    n10 = int(np.sum((a == 1) & (b == 0)))
    n = n01 + n10
    if n == 0:
        return [n01, n10, 1.0]
    p = min(1.0, 2.0 * sum(math.comb(n, i) for i in range(min(n01, n10) + 1)) / (2 ** n))
    return [n01, n10, round(p, 4)]


def check_ollama(host, model=None, timeout=3.0):
    url = host.rstrip("/") + "/api/tags"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as f:
            data = json.load(f)
        models = [m.get("name", "") for m in data.get("models", [])]
        has_model = None if not model else any(m == model or m.startswith(model + ":") for m in models)
        return {"reachable": True, "models": models, "has_requested_model": has_model}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"reachable": False, "error": str(exc), "models": [], "has_requested_model": False if model else None}


def check_openai(base_url, api_key=None, timeout=3.0):
    url = base_url.rstrip("/") + "/models"
    headers = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=timeout) as f:
            data = json.load(f)
        models = [m.get("id", "") for m in (data.get("data") or [])]
        return {"reachable": True, "models": models}
    except (urllib.error.URLError, TimeoutError, OSError, json.JSONDecodeError) as exc:
        return {"reachable": False, "error": str(exc), "models": []}


def preflight(prose_root=None, ollama_host="http://127.0.0.1:11434", ollama_model=None, openai_url=None, api_key=None):
    root = prose_root or prose31.ROOT
    info = {
        "prose_root": root,
        "prose_exists": os.path.isdir(root),
        "prose_manifest_ok": False,
        "prose_tasks": 0,
        "etl_ref_exists": os.path.exists(os.path.join(RES, "study31", "etl_prose.json")),
        "ollama": check_ollama(ollama_host, model=ollama_model),
        "openai": check_openai(openai_url, api_key=api_key) if openai_url else None,
    }
    if info["prose_exists"]:
        old_root = prose31.ROOT
        try:
            prose31.ROOT = root
            m, _ = prose31.manifest()
            info["prose_tasks"] = m["tasks"]
            info["prose_manifest_sha256"] = m["sha256 of the list"]
            info["prose_manifest_ok"] = (m["sha256 of the list"] == EXPECTED_PROSE_SHA256)
        except OSError as exc:
            info["prose_error"] = str(exc)
        finally:
            prose31.ROOT = old_root
    return info


def load_dataset(name, prose_root=None):
    if name == "prose":
        old_root = prose31.ROOT
        if prose_root:
            prose31.ROOT = prose_root
        try:
            if not os.path.isdir(prose31.ROOT):
                raise FileNotFoundError(
                    f"PROSE dataset directory not found at {prose31.ROOT!r}. "
                    "Set NNPS_PROSE or pass --prose-root pointing to microsoft/prose-benchmarks/Transformation.Text."
                )
            return prose31.load()
        finally:
            prose31.ROOT = old_root
    if name == "dates":
        return devtasks31.make(seed=100, n=60)
    if name in ("dev", "bustle", "sygus"):
        import explore31
        return explore31.tasks(name)
    raise ValueError(f"Unknown dataset: {name!r}")


def _eval_outputs(outs, test_out, exclude_indices=None):
    if not test_out:
        return {"right": None, "share": None, "right_unqueried": None, "share_unqueried": None}
    if outs is None or len(outs) != len(test_out):
        return {"right": False, "share": 0.0, "right_unqueried": False, "share_unqueried": 0.0}
    matches = [a == b for a, b in zip(outs, test_out)]
    right = all(matches)
    share = round(sum(matches) / len(matches), 4)
    excl = set(exclude_indices or ())
    unq = [m for idx, m in enumerate(matches) if idx not in excl]
    right_unq = all(unq) if unq else None
    share_unq = round(sum(unq) / len(unq), 4) if unq else None
    return {
        "right": right,
        "share": share,
        "right_unqueried": right_unq,
        "share_unqueried": share_unq,
    }


def _make_query_fn(test_in, test_out):
    """Non-peeking simulated user oracle: answers ONLY the actively selected row(s)."""
    by_row = {}
    for idx, (r, o) in enumerate(zip(test_in, test_out)):
        by_row.setdefault(tuple(r), []).append((idx, o))

    def query_fn(row, candidate_outputs):
        entries = by_row.get(tuple(row))
        if not entries:
            raise KeyError("Queried row not present in unlabeled inputs")
        return entries[0][1]

    return query_fn


def _build_llm(args):
    if args.openai_url and args.openai_model:
        return SH.OpenAICompatBackend(
            model=args.openai_model,
            base_url=args.openai_url,
            api_key=args.api_key,
            timeout=args.llm_timeout,
        )
    if args.ollama_model:
        return SH.OllamaBackend(
            model=args.ollama_model,
            host=args.ollama_host,
            timeout=args.llm_timeout,
        )
    return None


def _summarize(rows, etl_ref_rows=None, etl_budget=10.0):
    valid = [r for r in rows if not r.get("skipped")]
    held = [r for r in valid if r.get("test", 0) > 0]

    def is_str_only(r):
        return set(r.get("features") or []) <= STRING_ONLY

    subsets = {"all": held}
    if any(r.get("features") for r in held):
        subsets["string_only"] = [r for r in held if is_str_only(r)]
        subsets["date_time_or_number"] = [r for r in held if not is_str_only(r)]

    arm_names = []
    seen_arms = set()
    for r in held:
        for k in r.get("arms", {}).keys():
            if k not in seen_arms:
                seen_arms.add(k)
                arm_names.append(k)

    summary = {
        "tasks_total": len(valid),
        "tasks_with_heldout": len(held),
        "subsets": {k: len(v) for k, v in subsets.items()},
        "levels": {},
        "paired_vs_etl_ref": {},
        "paired_vs_ast_ranker": {},
    }
    etl_map = {r["name"]: r for r in etl_ref_rows} if etl_ref_rows else {}

    for sub, sub_rows in subsets.items():
        if not sub_rows:
            continue
        lv = {}
        if etl_map and all(r["name"] in etl_map for r in sub_rows):
            etl_fit = [bool(answer_at(etl_map[r["name"]], etl_budget)) for r in sub_rows]
            etl_right = [bool((answer_at(etl_map[r["name"]], etl_budget) or {}).get("right")) for r in sub_rows]
            etl_share = [float((answer_at(etl_map[r["name"]], etl_budget) or {}).get("share") or 0.0) for r in sub_rows]
            lv["etl_ref"] = {
                "fits_pct": round(100.0 * float(np.mean(etl_fit)), 2),
                "right_pct": round(100.0 * float(np.mean(etl_right)), 2),
                "examples_right_pct": round(100.0 * float(np.mean(etl_share)), 2),
            }
        for arm in arm_names:
            arm_rows = [r for r in sub_rows if arm in r.get("arms", {})]
            if not arm_rows:
                continue
            fits = [bool(r["arms"][arm].get("fits")) for r in arm_rows]
            right = [bool(r["arms"][arm].get("right")) for r in arm_rows]
            share = [float(r["arms"][arm].get("share") or 0.0) for r in arm_rows]
            unq_vals = [r["arms"][arm].get("right_unqueried") for r in arm_rows if r["arms"][arm].get("right_unqueried") is not None]
            clicks = [int(r["arms"][arm].get("clicks", 0)) for r in arm_rows]
            llm_calls = [int(r["arms"][arm].get("llm_calls", 0)) for r in arm_rows]
            abstained = [bool(r["arms"][arm].get("abstained", False)) for r in arm_rows]
            entry = {
                "n": len(arm_rows),
                "fits_pct": round(100.0 * float(np.mean(fits)), 2),
                "right_pct": round(100.0 * float(np.mean(right)), 2),
                "examples_right_pct": round(100.0 * float(np.mean(share)), 2),
            }
            if unq_vals:
                entry["right_unqueried_pct"] = round(100.0 * float(np.mean(unq_vals)), 2)
                entry["n_with_unqueried"] = len(unq_vals)
            if any(clicks):
                entry["mean_clicks"] = round(float(np.mean(clicks)), 4)
                entry["pct_clicked"] = round(100.0 * float(np.mean([c > 0 for c in clicks])), 2)
            if any(llm_calls):
                entry["total_llm_calls"] = int(sum(llm_calls))
                entry["mean_llm_calls"] = round(float(np.mean(llm_calls)), 4)
                entry["abstained_pct"] = round(100.0 * float(np.mean(abstained)), 2)
            lv[arm] = entry
        summary["levels"][sub] = lv

        # Paired comparisons on `all` and subsets
        if etl_map and all(r["name"] in etl_map for r in sub_rows):
            summary["paired_vs_etl_ref"][sub] = {}
            for k_idx, arm in enumerate(arm_names):
                arm_rows = [r for r in sub_rows if arm in r.get("arms", {})]
                if not arm_rows:
                    continue
                base_r = np.array([float(bool((answer_at(etl_map[r["name"]], etl_budget) or {}).get("right"))) for r in arm_rows])
                arm_r = np.array([float(bool(r["arms"][arm].get("right"))) for r in arm_rows])
                diff, ci, p = boot_diff(arm_r - base_r, seed=31100 + k_idx)
                summary["paired_vs_etl_ref"][sub][arm] = {
                    "n": len(arm_rows), "diff_pts": diff, "ci95": ci, "p": p,
                    "mcnemar_only_arm_only_etl_p": exact_mcnemar(base_r, arm_r),
                }
        if "ast_ranker" in arm_names:
            summary["paired_vs_ast_ranker"][sub] = {}
            for k_idx, arm in enumerate(arm_names):
                if arm == "ast_ranker":
                    continue
                both_rows = [r for r in sub_rows if arm in r.get("arms", {}) and "ast_ranker" in r.get("arms", {})]
                if not both_rows:
                    continue
                ast_r = np.array([float(bool(r["arms"]["ast_ranker"].get("right"))) for r in both_rows])
                arm_r = np.array([float(bool(r["arms"][arm].get("right"))) for r in both_rows])
                diff, ci, p = boot_diff(arm_r - ast_r, seed=31200 + k_idx)
                summary["paired_vs_ast_ranker"][sub][arm] = {
                    "n": len(both_rows), "diff_pts": diff, "ci95": ci, "p": p,
                    "mcnemar_only_arm_only_ast_p": exact_mcnemar(ast_r, arm_r),
                }
    # clicks against their control (--controls), both judged on the rows not asked about
    if any("controls" in r for r in held):
        summary["clicks_vs_same_rows"] = {}
        for k_idx, (arm, key) in enumerate((("active_1c", "same_rows_1c"), ("active_2c", "same_rows_2c"))):
            pairs = []
            for r in held:
                a = r["arms"].get(arm, {})
                click = 0.0 if not a.get("fits") else a.get("right_unqueried")      # no fit: no click, wrong on every row
                c = (r.get("controls") or {}).get(key)
                if c is not None:
                    ctl = c.get("right_unqueried")
                elif r["name"] in etl_map:                             # no click: study 31's registered run, three examples
                    ctl = float(bool((answer_at(etl_map[r["name"]], etl_budget) or {}).get("right")))
                elif "legacy3" in r:                                   # no registered run for this set: the same engine, run here
                    ctl = r["legacy3"].get("right")
                else:
                    ctl = None
                if click is not None and ctl is not None:
                    pairs.append((float(bool(click)), float(bool(ctl))))
            if pairs:
                x, y = np.array([p_[0] for p_ in pairs]), np.array([p_[1] for p_ in pairs])
                diff, ci, p_val = boot_diff(x - y, seed=31300 + k_idx)
                summary["clicks_vs_same_rows"][arm] = {
                    "n": len(pairs), "click_right_pct": round(100.0 * float(x.mean()), 2),
                    "same_rows_right_pct": round(100.0 * float(y.mean()), 2), "diff_pts": diff, "ci95": ci, "p": p_val,
                    "mcnemar_only_click_only_same_rows_p": exact_mcnemar(y, x),
                }
    return summary


def run_validation(args):
    tasks = load_dataset(args.dataset, prose_root=args.prose_root)
    if args.only_heldout:
        tasks = [t for t in tasks if t.get("test_out")]
    if args.limit is not None:
        tasks = tasks[:args.limit]

    llm = _build_llm(args)
    if llm is not None:
        # Fail fast if the requested SLM endpoint is unreachable instead of silently returning None on 327 tasks
        if args.ollama_model:
            chk = check_ollama(args.ollama_host, model=args.ollama_model)
            if not chk["reachable"]:
                raise RuntimeError(f"Ollama server unreachable at {args.ollama_host}: {chk.get('error')}")
            if chk["has_requested_model"] is False:
                raise RuntimeError(f"Ollama model {args.ollama_model!r} not pulled. Installed: {chk['models']}")
        elif args.openai_url:
            chk = check_openai(args.openai_url, api_key=args.api_key)
            if not chk["reachable"]:
                raise RuntimeError(f"OpenAI-compatible SLM server unreachable at {args.openai_url}: {chk.get('error')}")

    out_path = args.out or os.path.join(RES, f"validate_prose31_{args.dataset}.json")
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if args.resume and os.path.exists(out_path):
        state = json.load(open(out_path))
        rows = state.get("rows", [])
    else:
        rows = []
    done = {r["name"] for r in rows}

    etl_ref_path = os.path.join(RES, "study31", "etl_prose.json")
    etl_ref_rows = json.load(open(etl_ref_path))["rows"] if (args.dataset == "prose" and os.path.exists(etl_ref_path)) else None

    for idx, t in enumerate(tasks):
        name = t["name"]
        if name in done:
            continue
        train_in, train_out = t["train_in"], t["train_out"]
        test_in, test_out = t["test_in"], t["test_out"]
        row = {
            "name": name,
            "features": list(t.get("features") or []),
            "train": len(train_out),
            "test": len(test_out),
            "arms": {},
        }
        if (not train_out
                or not all(isinstance(o, str) for o in train_out)
                or not all(isinstance(x, str) for e in train_in + test_in for x in e)):
            row["skipped"] = True
            rows.append(row)
            continue

        ex = list(zip(train_in, train_out))
        t0 = time.perf_counter()
        r_topk = synthesize_strings(
            ex,
            time_limit=None if args.max_exec else args.time_limit,
            max_exec=args.max_exec,
            unlabeled=test_in or None,
            split=True,
            patience=args.patience,
            use_views=True,
            full_column_views=True,
            view_weight=args.view_weight,
            top_k=args.top_k,
            unify=False,
            cons_pen=args.cons_pen,
            piece_pen=args.piece_pen,
        )
        wall_search = round(time.perf_counter() - t0, 4)

        if r_topk is None:
            row["search_cpu"] = args.time_limit
            row["search_wall"] = wall_search
            row["n_fits"] = 0
            row["unique_behaviors"] = 0
            for arm in ("lightest_topk", "oracle_topk", "ast_ranker", "active_1c", "active_2c"):
                row["arms"][arm] = {"fits": False, "right": False if test_out else None, "share": 0.0 if test_out else None}
            if llm is not None:
                for arm in ("slm_mc", "slm_mc_active1c"):
                    row["arms"][arm] = {
                        "fits": False, "right": False if test_out else None, "share": 0.0 if test_out else None,
                        "llm_calls": 0, "llm_sec": 0.0, "abstained": False, "clicks": 0,
                    }
        else:
            fits = r_topk["fits_found"]
            vspecs = r_topk["view_specs"]
            uniq_fits, uniq_outs = SH.deduplicate_fits_by_behavior(fits, train_in, train_out, test_in, view_specs=vspecs)
            row["search_cpu"] = round(float(r_topk["cpu"]), 4)
            row["search_wall"] = wall_search
            row["n_fits"] = len(fits)
            row["unique_behaviors"] = len(uniq_fits)
            row["n_views"] = len(vspecs)

            # Arm 1: lightest fit in top-K pool (Occam tie-break baseline with full-column views)
            lightest = min(fits, key=lambda f: (f["weight"], len(f["text"])))
            light_outs = SH.eval_fit_rows(lightest, test_in, view_specs=vspecs) if test_in else []
            row["arms"]["lightest_topk"] = {"fits": True, "weight": lightest["weight"], **_eval_outputs(light_outs, test_out)}

            # Arm 2: oracle upper bound across top-K pool
            if test_out:
                best_ev = None
                for uo in uniq_outs:
                    ev = _eval_outputs(list(uo), test_out)
                    if best_ev is None or (bool(ev["right"]), ev["share"] or 0.0) > (bool(best_ev["right"]), best_ev["share"] or 0.0):
                        best_ev = ev
                row["arms"]["oracle_topk"] = {"fits": True, **(best_ev or {"right": False, "share": 0.0})}
            else:
                row["arms"]["oracle_topk"] = {"fits": True, "right": None, "share": None}

            # Arm 3: Zero-LLM FlashFill AST + unlabeled token-boundary ranker
            ast_fit, ast_meta = SH.flashfill_rank_fits(fits, train_in, train_out, test_in, view_specs=vspecs)
            ast_outs = SH.eval_fit_rows(ast_fit, test_in, view_specs=vspecs) if test_in else []
            row["arms"]["ast_ranker"] = {
                "fits": True,
                "weight": ast_fit["weight"],
                "top_score": ast_meta["top_score"],
                "score_margin": ast_meta["score_margin"],
                **_eval_outputs(ast_outs, test_out),
            }

            # Arm 4 & 5: 1-click and 2-click minimax version-space active disambiguation
            qfn = _make_query_fn(test_in, test_out) if test_out else None
            for clicks_k, arm_key in ((1, "active_1c"), (2, "active_2c")):
                if test_out:
                    ad_fit, ad_meta = SH.active_disambiguate(
                        fits, train_in, train_out, test_in, qfn, view_specs=vspecs, max_clicks=clicks_k,
                    )
                    ad_outs = SH.eval_fit_rows(ad_fit, test_in, view_specs=vspecs)
                    row["arms"][arm_key] = {
                        "fits": True,
                        "weight": ad_fit["weight"],
                        "clicks": ad_meta["clicks"],
                        "queried_rows": list(ad_meta["queried_rows"]),
                        "remaining_classes": ad_meta["remaining_classes"],
                        "exhausted": ad_meta["exhausted"],
                        **_eval_outputs(ad_outs, test_out, exclude_indices=ad_meta["queried_rows"]),
                    }
                else:
                    row["arms"][arm_key] = {"fits": True, "clicks": 0, "right": None, "share": None}

            # The control a click needs: study 31's engine with the clicked rows as extra examples, judged on the
            # other rows. Where no click was used the control is study 31's registered run (see _summarize).
            if args.controls and test_out:
                row["controls"] = {}
                for clicks_k, arm_key in ((1, "active_1c"), (2, "active_2c")):
                    asked = row["arms"][arm_key].get("queried_rows") or []
                    key = f"same_rows_{clicks_k}c"
                    if not asked:
                        row["controls"][key] = None
                    elif clicks_k == 2 and asked == (row["arms"]["active_1c"].get("queried_rows") or []):
                        row["controls"][key] = row["controls"]["same_rows_1c"]      # the second click was not used
                    else:
                        r_c = B31.legacy(ex + [(test_in[q], test_out[q]) for q in asked],
                                         None if args.max_exec else args.time_limit, args.max_exec)
                        if r_c is None:
                            row["controls"][key] = {"fits": False, **_eval_outputs(None, test_out, exclude_indices=asked)}
                            if len(set(asked)) >= len(test_out):
                                row["controls"][key]["right_unqueried"] = None
                        else:
                            row["controls"][key] = {"fits": True, "cpu": round(float(r_c["cpu"]), 3),
                                                    **_eval_outputs([r_c["run"](x) for x in test_in], test_out, exclude_indices=asked)}

            if args.save_pools:                           # the fits themselves: PROSE-derived text, kept out of the repository
                with open(os.path.join(args.save_pools, name + ".json"), "w") as f:
                    json.dump({"name": name, "view_specs": vspecs, "queried": {k: row["arms"][k].get("queried_rows") for k in ("active_1c", "active_2c")},
                               "fits": [{"tree": ft["tree"], "weight": ft["weight"], "pieces": ft.get("pieces", 0), "text": ft["text"]} for ft in fits]}, f)

            # Arm 6 & 7: Real 3B Q4 SLM via contrastive_mc_select (+ optional escalation to active_1c on abstention)
            if llm is not None:
                slm_fit, slm_meta = SH.contrastive_mc_select(
                    fits, train_in, train_out, test_in, llm,
                    view_specs=vspecs, m=args.m_dist, max_options=args.max_options,
                    margin_threshold=args.margin_threshold, require_logprobs=args.require_logprobs,
                )
                slm_outs = SH.eval_fit_rows(slm_fit, test_in, view_specs=vspecs) if test_in else []
                row["arms"]["slm_mc"] = {
                    "fits": True,
                    "weight": slm_fit["weight"],
                    "llm_calls": slm_meta["llm_calls"],
                    "llm_sec": round(float(slm_meta["llm_sec"]), 4),
                    "margin": slm_meta.get("margin"),
                    "abstained": bool(slm_meta.get("abstained", False)),
                    "reason": slm_meta.get("reason"),
                    **_eval_outputs(slm_outs, test_out),
                }
                if slm_meta.get("abstained") and test_out:
                    esc_fit, esc_meta = SH.active_disambiguate(
                        fits, train_in, train_out, test_in, qfn, view_specs=vspecs, max_clicks=1,
                    )
                    esc_outs = SH.eval_fit_rows(esc_fit, test_in, view_specs=vspecs)
                    row["arms"]["slm_mc_active1c"] = {
                        "fits": True,
                        "weight": esc_fit["weight"],
                        "llm_calls": slm_meta["llm_calls"],
                        "llm_sec": round(float(slm_meta["llm_sec"]), 4),
                        "abstained": True,
                        "clicks": esc_meta["clicks"],
                        **_eval_outputs(esc_outs, test_out, exclude_indices=esc_meta["queried_rows"]),
                    }
                else:
                    row["arms"]["slm_mc_active1c"] = {
                        **row["arms"]["slm_mc"],
                        "clicks": 0,
                    }

        if args.controls and test_out and etl_ref_rows is None and (
                r_topk is None or not all(row["arms"][a].get("queried_rows") for a in ("active_1c", "active_2c"))):
            r_b = B31.legacy(ex, None if args.max_exec else args.time_limit, args.max_exec)   # the control where no click was used
            row["legacy3"] = {"fits": r_b is not None, **_eval_outputs([r_b["run"](x) for x in test_in] if r_b else None, test_out)}
        rows.append(row)
        done.add(name)
        payload = {
            "dataset": args.dataset,
            "config": {
                "top_k": args.top_k,
                "time_limit": args.time_limit,
                "max_exec": args.max_exec,
                "controls": bool(args.controls),
                "patience": args.patience,
                "cons_pen": args.cons_pen,
                "piece_pen": args.piece_pen,
                "view_weight": args.view_weight,
                "llm_backend": llm.name if llm is not None else None,
                "margin_threshold": args.margin_threshold,
                "require_logprobs": args.require_logprobs,
            },
            "summary": _summarize(rows, etl_ref_rows=etl_ref_rows),
            "rows": rows,
        }
        tmp = out_path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(payload, f, indent=1)
        os.replace(tmp, out_path)
        ast_ok = row["arms"].get("ast_ranker", {}).get("right")
        a1_ok = row["arms"].get("active_1c", {}).get("right")
        slm_s = f" slm={row['arms']['slm_mc'].get('right')}" if "slm_mc" in row["arms"] else ""
        print(
            f"[{len(rows):3d}/{len(tasks):3d}] {name:26s} fits={row.get('n_fits', 0):2d} "
            f"beh={row.get('unique_behaviors', 0):2d} ast={ast_ok} active1c={a1_ok}{slm_s} "
            f"({row.get('search_cpu', 0.0):.2f}s)",
            flush=True,
        )

    final_summary = _summarize(rows, etl_ref_rows=etl_ref_rows)
    print("\n=== SUMMARY ===")
    print(json.dumps(final_summary, indent=1))
    print(f"Saved (no PROSE example text or literal programs written): {out_path}")


def main():
    p = argparse.ArgumentParser(description="Study 31 PROSE validation: top_k=8 + ast_ranker + active_1c + real SLM")
    p.add_argument("--check-only", action="store_true", help="Inspect dataset and SLM endpoint availability and exit")
    p.add_argument("--dataset", default="prose", choices=["prose", "dates", "dev", "bustle", "sygus"])
    p.add_argument("--prose-root", default=None, help="Path to microsoft/prose-benchmarks/Transformation.Text")
    p.add_argument("--top-k", type=int, default=8)
    p.add_argument("--time-limit", type=float, default=10.0)
    p.add_argument("--patience", type=int, default=2)
    p.add_argument("--cons-pen", type=int, default=6)
    p.add_argument("--piece-pen", type=int, default=6)
    p.add_argument("--view-weight", type=int, default=2)
    p.add_argument("--m-dist", type=int, default=5)
    p.add_argument("--max-options", type=int, default=6)
    p.add_argument("--margin-threshold", type=float, default=0.7)
    p.add_argument("--require-logprobs", action="store_true")
    p.add_argument("--ollama-host", default="http://127.0.0.1:11434")
    p.add_argument("--ollama-model", default=None, help="e.g. qwen2.5:3b")
    p.add_argument("--openai-url", default=None, help="e.g. http://127.0.0.1:8080/v1 (llama-server / vLLM)")
    p.add_argument("--openai-model", default=None, help="Model name served at --openai-url")
    p.add_argument("--api-key", default=None)
    p.add_argument("--llm-timeout", type=float, default=120.0)
    p.add_argument("--only-heldout", action="store_true", help="Skip tasks without held-out examples (327 on PROSE)")
    p.add_argument("--max-exec", type=int, default=0, help="executed operations a search instead of --time-limit (same result on every machine)")
    p.add_argument("--controls", action="store_true", help="also run the control for clicks: study 31's engine with the clicked rows as extra examples")
    p.add_argument("--save-pools", default=None, help="directory OUTSIDE this repository for the fits of each task (PROSE-derived text)")
    p.add_argument("--limit", type=int, default=None, help="Cap number of tasks (for quick smoke tests)")
    p.add_argument("--resume", action="store_true", help="Resume from existing output JSON")
    p.add_argument("--out", default=None, help="Output JSON path (default: results/validate_prose31_<dataset>.json)")
    args = p.parse_args()

    if args.check_only:
        info = preflight(
            prose_root=args.prose_root,
            ollama_host=args.ollama_host,
            ollama_model=args.ollama_model,
            openai_url=args.openai_url,
            api_key=args.api_key,
        )
        print(json.dumps(info, indent=1))
        sys.exit(0 if info["prose_exists"] else 2)

    if args.save_pools:
        repo = os.path.realpath(os.path.join(HERE, ".."))
        dest = os.path.realpath(args.save_pools)
        if dest == repo or dest.startswith(repo + os.sep):
            p.error("--save-pools must point outside this repository: the fits hold text taken from PROSE examples")
        os.makedirs(dest, exist_ok=True)
        args.save_pools = dest
    run_validation(args)


if __name__ == "__main__":
    main()
