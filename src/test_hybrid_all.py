"""Tests of the parts added by commit 28761d7 and of what was changed after its check (docs/check_28761d7.md).
A test here checks a mechanism. Where a test compares a method with a baseline on data the same module generates,
it shows that the mechanism works on data made for it, not that the method is better.

The list of commit 28761d7:
  1. views.py Study 31 default restoration + nnps/strings.py constants-before-views fix + sx.c top-K
  2. Zero-LLM FlashFill AST ranker, contrastive MC logprob-margin abstention, 1-2 click version-space
     active disambiguation (no peeking), and symmetric Arm C unlabeled rows
  3. Mandatory-Z3 formal verification contract + Ruler-style verified rewrite mining + E-Graph DAG
     saturation + real algebraic/SWAR peephole superoptimization (zero planted bloat)
  4. CMX true read-only mode (mode=0), slow-drift anomaly poisoning resistance, and tree-marginalized
     base-probability residual mixing (`cmx_score_base` + `cmx_next_dist`)
  5. Offline dirty-table pipeline vs strong pandas/regex+TF-IDF baseline with 2-fold customer CMX cross-fitting
  6. BankSim decision-list fixes (recall-oriented positive candidates, directed benign-enrichment ranking,
     wired global exception carving `base_mask=None`)
"""
import os
import tempfile

import numpy as np
import pytest

import banksim
import bench_hybrid31 as B31
import bustle
import cmx
import cmx_cascade as CC
import egraph_superopt as EG
import offline_tabular as OT
import peephole_superopt as PS
import run30
import slm_hybrid as H
import superopt
import sx
import views
import voc_b64 as V
from nnps.strings import synthesize_strings

CAP = 2_000_000          # executed operations a search in these tests: the same pool of fits on every machine


# ------------------------------------------------------------------ 1. views.py, strings.py, run30.py, sx.c
def test_views_default_restores_study31_legacy():
    # Default views(...) MUST have full_column=False to reproduce study 31 identically
    rows = [["04/04/2020"], ["03/05/2020"], ["06/07/2020"], ["25/04/2020"], ["18/11/2020"], ["29/02/2020"]]
    outs = ["April", "May", "July"]
    cols_def, names_def = views.views(rows, 3, outs)
    cols_leg, names_leg = views.views(rows, 3, outs, full_column=False)
    assert cols_def == cols_leg and names_def == names_leg
    us_cols = [c for c, n in zip(cols_def, names_def) if "%m/%d/%Y" in n and ".monthname(" in n]
    assert us_cols and us_cols[0][3] == ""

    cols_fix, names_fix, specs = views.views_with_specs(rows, 3, outs, full_column=True)
    assert any("%d/%m/%Y" in n and ".monthname(" in n for n in names_fix)
    assert not any("%m/%d/%Y" in n for n in names_fix)
    eu_idx = next(i for i, n in enumerate(names_fix) if ".monthname(" in n)
    assert cols_fix[eu_idx][3:] == ["April", "November", "February"]

    ext = views.apply_view_specs([["22/08/2023"]], specs)
    assert ext[0][1 + eu_idx] == "August"
    assert views.views_with_specs([], 0, []) == ([], [], [])
    assert views.views_with_specs([["not-a-date"]], 0, []) == ([], [], [])


def test_views_full_column_dedup_keeps_competing_views():
    rows = [["03/03/2020"], ["05/05/2020"], ["07/07/2020"], ["04/09/2020"], ["08/02/2020"]]
    outs = ["March", "May", "July"]
    _, names_leg = views.views(rows, 3, outs)
    _, names_fix = views.views(rows, 3, outs, full_column=True)
    assert len([n for n in names_leg if ".monthname(" in n]) == 1
    assert len([n for n in names_fix if ".monthname(" in n]) >= 2


def test_synthesize_strings_calls_bustle_constants_before_views(monkeypatch):
    seen_shapes = []
    orig_constants = bustle.constants

    def spy_constants(ins, outs):
        seen_shapes.append([len(r) for r in ins])
        return orig_constants(ins, outs)

    monkeypatch.setattr(bustle, "constants", spy_constants)
    ex = [(["Mar 3, 2014"], "2014-03-03"), (["Dec 25, 2020"], "2020-12-25"), (["Jul 4, 1999"], "1999-07-04")]
    unl = [["Jan 1, 2001"]]
    r = synthesize_strings(ex, time_limit=2.0, unlabeled=unl, split=True, use_views=True, full_column_views=True)
    assert r is not None and r["run"](["Jan 1, 2001"]) == "2001-01-01"
    # bustle.constants MUST have seen only the 1 original input column, NOT the appended view columns!
    assert seen_shapes == [[1, 1, 1]], seen_shapes


def test_run30_show_over_64_cols():
    assert run30.show(("in", 0)) == "in1"
    assert run30.show(("in", 75)) == "in76"
    assert run30.show(("in", 150)) == "in151"


def test_sx_vop_over_128_leaves():
    E = sx.Engine()
    consts = [f"k{i:03d}" for i in range(135)]
    ins = [["alpha"], ["beta"], ["gamma"]]
    outs = ["k132alpha", "k132beta", "k132gamma"]
    r = E.search(ins, outs, consts, time_limit=2.0, maxb=8)
    assert r["found"], r
    tree = run30.lit(r["prog"], consts)
    assert all(run30.ev(tree, x, filt=False) == y for x, y in zip(ins, outs))
    assert "k132" in run30.show(tree)


def test_sx_leaf_overwrite_preserves_lightest_first():
    E = sx.Engine()
    ins = [["a", "a"], ["b", "b"], ["c", "c"]]
    unl = [["good", "bad"]]
    outs = ["a", "b", "c"]
    E.set_leaf_weights([1, 2])
    try:
        r = E.search(ins, outs, [], time_limit=1.0, maxb=8, unlabeled=unl)
        assert r["found"] and r["prog"] == ("in", 0), r
    finally:
        E.set_leaf_weights(None)
        E.lib.sx_set_unlabeled(0, 0, 0)


def test_sx_select_unlabeled_preserves_rare_shape_beyond_32():
    unl = [[f"01/02/202{i % 10}"] for i in range(50)] + [["25-Dec-2024"]]
    picked = sx.Engine.select_unlabeled(unl, 10)
    assert len(picked) == 10
    assert ["25-Dec-2024"] in picked


def test_sx_topk_distinct_behaviors_recovers_generalizing_program():
    ex = [(["Ann Smith"], "Ann"), (["Bob Lee"], "Bob"), (["Tim Wu"], "Tim")]
    unl = [["Christopher Diaz"], ["Al Patel"], ["Elizabeth Brown"]]
    r = synthesize_strings(ex, time_limit=None, max_exec=CAP, unlabeled=unl, split=True, patience=2, top_k=8, unify=False)
    assert r is not None and len(r["fits_found"]) >= 2
    all_outs = [H.eval_fit_rows(f, unl, view_specs=r["view_specs"]) for f in r["fits_found"]]
    assert ["Christopher", "Al", "Elizabeth"] in all_outs


def test_execution_cap_gives_the_same_pool_every_time():
    ex = [(["Ann Smith"], "Ann"), (["Bob Lee"], "Bob"), (["Tim Wu"], "Tim")]
    unl = [["Christopher Diaz"], ["Al Patel"], ["Elizabeth Brown"]]
    kw = dict(time_limit=None, max_exec=40_000, unlabeled=unl, split=True, patience=2, top_k=8, unify=False)
    a, b = synthesize_strings(ex, **kw), synthesize_strings(ex, **kw)
    assert a["exec"] == b["exec"] <= 40_000
    assert [(f["text"], f["weight"]) for f in a["fits_found"]] == [(f["text"], f["weight"]) for f in b["fits_found"]]
    with pytest.raises(ValueError):
        synthesize_strings(ex, time_limit=None)                 # neither a time limit nor a cap


def test_default_order_is_lightest_and_the_ranker_is_opt_in():
    tr_in, tr_out = [["Ann Smith"], ["Bob Lee"], ["Tim Wu"]], ["Ann", "Bob", "Tim"]
    unl = [["Christopher Diaz"], ["Al Patel"], ["Elizabeth Brown"]]
    r = synthesize_strings(list(zip(tr_in, tr_out)), time_limit=None, max_exec=CAP, unlabeled=unl, split=True, patience=2, top_k=8, unify=False)
    fits = r["fits_found"]
    light, _ = H.choose_fit(fits, tr_in, tr_out, unl)
    assert light["weight"] == min(f["weight"] for f in fits)
    first, _ = H.deduplicate_fits_by_behavior(fits, tr_in, tr_out, unl)
    assert first[0]["text"] == light["text"] and [f["weight"] for f in first] == sorted(f["weight"] for f in first)
    ast_fit, meta = H.choose_fit(fits, tr_in, tr_out, unl, order="ast")
    assert "top_score" in meta and H.eval_fit_rows(ast_fit, unl) == ["Christopher", "Al", "Elizabeth"]
    _, m = H.synthesize_topk(tr_in, tr_out, unl, time_limit=None, max_exec=CAP, top_k=8, use_views=False)
    assert m["order"] == "lightest"
    _, m = H.synthesize_with_ast_ranker(tr_in, tr_out, unl, time_limit=None, max_exec=CAP, top_k=8, use_views=False)
    assert m["order"] == "ast"
    with pytest.raises(ValueError):
        H.deduplicate_fits_by_behavior(fits, tr_in, tr_out, unl, order="best")


def test_find_bonus_is_for_a_separator_found_in_an_input():
    sep = (2, [("lit", " "), ("in", 0)])                                                    # Find(' ', in1)
    sep_from = (3, [("lit", "-"), ("in", 0), ("lit", 3)])                                   # Find('-', in1, 3)
    built = (2, [(4, [("lit", "er"), ("lit", 1)]), (1, [(4, [("in", 0), ("lit", 2)]), ("lit", "er")])])
    assert H._has_find_index(sep) and H._has_find_index(sep_from) and H._has_find_index((7, [sep, ("lit", 1)]))
    assert not H._has_find_index(built)                  # Find(Left('er', 1), Concatenate(Left(in1, 2), 'er')): no bonus


# ---------------------------------------------- 2. FlashFill AST Ranker, Contrastive MC, Active Disambig, Arm C
def test_no_peeking_noisy_oracle_removed():
    assert not hasattr(H, "NoisyOracleSLM")


def test_flashfill_ast_ranker_zero_llm_identifiable_tasks():
    # the opt-in ranker (order="ast") on the kind of task it was written for; execution caps, so the pool of fits
    # is the same on every machine
    kw = dict(time_limit=None, max_exec=CAP, top_k=8, use_views=False)
    # Case 1: Uniform 3-char first names on train -> AST + boundary ranker picks Find(' ')-anchored fit with 0 LLM!
    tr_in = [["Ann Smith"], ["Bob Lee"], ["Tim Wu"]]
    tr_out = ["Ann", "Bob", "Tim"]
    unl = [["Christopher Diaz"], ["Al Patel"], ["Elizabeth Brown"], ["Victoria Kim"]]
    r, meta = H.synthesize_with_ast_ranker(tr_in, tr_out, unl, **kw)
    assert r is not None and meta["unique_behaviors"] >= 2
    assert [r["run"](x) for x in unl] == ["Christopher", "Al", "Elizabeth", "Victoria"], r["text"]

    # Case 2: Uniform 3-char code prefix before '-'
    tr_in2 = [["ABC-101"], ["DEF-202"], ["GHI-303"]]
    tr_out2 = ["ABC", "DEF", "GHI"]
    unl2 = [["XY-9999"], ["ABCDEF-12"], ["PQRS-555"]]
    r2, _ = H.synthesize_with_ast_ranker(tr_in2, tr_out2, unl2, **kw)
    assert r2 is not None
    assert [r2["run"](x) for x in unl2] == ["XY", "ABCDEF", "PQRS"], r2["text"]

    # Case 3: Genuine fixed 3-char prefix (training outputs themselves are mid-word cuts -> must NOT break Left(in1, 3)!)
    tr_in3 = [["Christopher"], ["Elizabeth"], ["Alexander"]]
    tr_out3 = ["Chr", "Eli", "Ale"]
    unl3 = [["Victoria"], ["Benjamin"]]
    # commit 28761d7 failed this with a larger pool (from 2 s of search on a fast machine): a program of weight 11
    # with a Find in it beat Left(in1, 3). Checked at a small pool and at one larger than the one that failed.
    for cap in (1_000_000, 12_000_000):
        r3, _ = H.synthesize_with_ast_ranker(tr_in3, tr_out3, unl3, **{**kw, "max_exec": cap})
        assert r3 is not None
        assert [r3["run"](x) for x in unl3] == ["Vic", "Ben"], (cap, r3["text"])

    # Case 4: Constant-offset AST disguises (Len('Ann '), Add(2, 3)) MUST be penalized; Replace(..., Find, 99, '') rewarded!
    mid_const_len = (6, [("in", 0), (5, [("lit", "Ann ")]), ("lit", 99)])
    mid_const_add = (6, [("in", 0), (0, [("lit", 2), ("lit", 3)]), ("lit", 99)])
    rep_dyn_99 = (8, [("in", 0), (2, [("lit", " "), ("in", 0)]), ("lit", 99), ("lit", "")])
    s_len, _ = H._ast_structural_score(mid_const_len)
    s_add, _ = H._ast_structural_score(mid_const_add)
    s_rep, _ = H._ast_structural_score(rep_dyn_99)
    assert s_len < 0.0 and s_add < 0.0 and s_rep > 0.0, (s_len, s_add, s_rep)


def test_contrastive_mc_logprob_margin_and_abstention():
    # Logprob aggregation across whitespace/case variants
    agg, top_lab, margin = H.extract_option_logprobs(
        [{"token": " A", "logprob": -0.2}, {"token": "a", "logprob": -3.0}, {"token": " B", "logprob": -2.5}],
        ["A", "B"],
    )
    assert top_lab == "A" and margin > 2.0 and "A" in agg and "B" in agg

    # OpenAI / Ollama logprob parsing skips leading whitespace/punctuation token to find option logprobs
    def _fake_oa(_p):
        return {
            "choices": [{
                "message": {"content": "\nB"},
                "logprobs": {"content": [
                    {"token": "\n", "top_logprobs": [{"token": "\n", "logprob": -0.01}]},
                    {"token": "B", "top_logprobs": [{"token": "B", "logprob": -0.1}, {"token": "A", "logprob": -2.4}]},
                ]},
            }]
        }

    oa = H.OpenAICompatBackend(model="test")
    oa._post = _fake_oa
    res_oa = oa.choose_option_logprobs("prompt", ["A", "B"])
    assert res_oa["choice"] == "B" and res_oa["margin"] > 2.0

    def _fake_ol(_p):
        return {
            "message": {"content": " A"},
            "logprobs": [
                {"token": " ", "top_logprobs": [{"token": " ", "logprob": -0.05}]},
                {"token": "A", "top_logprobs": [{"token": "A", "logprob": -0.15}, {"token": "B", "logprob": -2.0}]},
            ],
        }

    ol = H.OllamaBackend(model="test")
    ol._post = _fake_ol
    res_ol = ol.choose_option_logprobs("prompt", ["A", "B"])
    assert res_ol["choice"] == "A" and res_ol["margin"] > 1.5

    # Synthetic stub testing protocol mechanics (high-margin accept vs low-margin abstention -> fallback/active)
    class StubMCBackend(H.SLMBackend):
        def __init__(self, choice, margin):
            self.choice = choice
            self.margin = margin
            self.prompts = []

        def choose_option_logprobs(self, prompt, labels):
            self.prompts.append((prompt, labels))
            return {"choice": self.choice, "logprobs": {}, "margin": self.margin, "raw": self.choice, "sec": 0.0}

    tr_in = [["03/03/2020"], ["05/05/2020"], ["07/07/2020"]]
    tr_out = ["March", "May", "July"]
    unl = [["04/09/2020"], ["08/02/2020"], ["01/11/2020"]]
    r = synthesize_strings(list(zip(tr_in, tr_out)), time_limit=None, max_exec=CAP, unlabeled=unl, split=True, patience=2,
                           use_views=True, full_column_views=True, top_k=8, unify=False)
    assert r is not None
    uniq_fits, _ = H.deduplicate_fits_by_behavior(r["fits_found"], tr_in, tr_out, unl, view_specs=r["view_specs"])
    assert len(uniq_fits) >= 2

    # High margin -> accepts choice 'B'
    llm_hi = StubMCBackend("B", margin=2.1)
    ch_hi, m_hi = H.contrastive_mc_select(r["fits_found"], tr_in, tr_out, unl, llm_hi, view_specs=r["view_specs"], margin_threshold=0.7)
    assert not m_hi["abstained"] and m_hi["choice"] == "B" and ch_hi["text"] == uniq_fits[1]["text"]
    assert "Candidate programs" in llm_hi.prompts[0][0] and "04/09/2020" in llm_hi.prompts[0][0]

    # Low margin -> abstains and falls back to the first fit in the default order, the lightest (uniq_fits[0])
    llm_lo = StubMCBackend("B", margin=0.25)
    ch_lo, m_lo = H.contrastive_mc_select(r["fits_found"], tr_in, tr_out, unl, llm_lo, view_specs=r["view_specs"], margin_threshold=0.7)
    assert m_lo["abstained"] and m_lo["reason"] == "low_logprob_margin" and ch_lo["text"] == uniq_fits[0]["text"]


def test_active_disambiguate_resolves_ambiguous_dates_in_1_click():
    # Genuinely ambiguous US vs EU date task: ALL dates have day <= 12, train has day == month
    tr_in = [["03/03/2020"], ["05/05/2020"], ["07/07/2020"]]
    tr_out = ["March", "May", "July"]
    te_in = [["04/09/2020"], ["08/02/2020"], ["01/11/2020"], ["10/06/2021"], ["12/01/2022"]]
    te_out_eu = ["September", "February", "November", "June", "January"]
    r = synthesize_strings(list(zip(tr_in, tr_out)), time_limit=None, max_exec=CAP, unlabeled=te_in, split=True, patience=2,
                           use_views=True, full_column_views=True, top_k=8, unify=False)
    assert r is not None
    oracle_map = {tuple(x): y for x, y in zip(te_in, te_out_eu)}
    queries_seen = []

    def user_click(row, opts):
        queries_seen.append((row, opts))
        return oracle_map[tuple(row)]

    chosen, meta = H.active_disambiguate(r["fits_found"], tr_in, tr_out, te_in, user_click, view_specs=r["view_specs"], max_clicks=2)
    assert meta["clicks"] == 1 and len(queries_seen) == 1
    assert meta["remaining_classes"] == 1
    # Evaluate strictly on UNQUERIED held-out rows!
    unq_right, _ = B31._eval_unqueried(chosen, te_in, te_out_eu, r["view_specs"], meta["queried_rows"])
    assert unq_right


def test_model_code_filter_refuses_known_escapes():
    # found by the check of commit 28761d7: this passed the old filter and reached os inside the old runner
    assert not H._is_safe_python("import calendar\ndef transform(row):\n    return calendar.sys.modules['os'].getcwd()")
    assert not H._is_safe_python("from calendar import sys\ndef transform(row):\n    return str(sys)")
    assert not H._is_safe_python("import re as r\ndef transform(row):\n    return str(r.enum)")
    # a generator's frame leads to the caller's globals without one double underscore
    walk = ("def transform(row):\n    def g():\n        yield go.gi_frame.f_back.f_back.f_globals\n    go = g()\n"
            "    for glb in go:\n        break\n    os = glb['sys'].modules['os']\n    %s\n    return 'x'")
    assert not H._is_safe_python(walk % "os.getcwd()")
    assert not H._is_safe_python("def transform(row):\n    return '{0.__class__}'.format(row)")
    assert not H._is_safe_python("class A:\n    pass\ndef transform(row):\n    return 'a'")
    assert not H._is_safe_python("def transform(row):\n    return str(type(row))")
    assert not H._is_safe_python("import os\ndef transform(row): return str(os.listdir('.'))")
    assert not H._is_safe_python("def transform(row): return open('/etc/passwd').read()")
    assert not H._is_safe_python("def transform(row): return ().__class__.__base__")
    ok = ("import re, datetime\nfrom datetime import timedelta\ndef transform(row):\n"
          "    d = datetime.datetime.strptime(row[0], '%d/%m/%Y') + timedelta(days=1)\n"
          "    return re.sub(r'\\s+', ' ', d.strftime('%Y-%m-%d ')).strip().upper()")
    assert H._is_safe_python(ok)
    assert H.eval_python_restricted(ok, [["04/04/2020"]], ["2020-04-05"], [["31/12/2024"]]) == (True, ["2025-01-01"])
    # behind the filter: the modules handed to the code hold the listed names only
    leak = "import calendar\ndef transform(row):\n    return 'x' if calendar.sys.modules['os'].getcwd() else 'n'"
    assert H.eval_python_restricted(leak, [["a"]], ["x"], [["b"]], _skip_filter=True) == (False, None)
    # and the limits of the operating system hold even for code that walks frames to os: no file, no socket.
    # The walk imports os through the runner's own builtins. (Taking it from sys.modules works on Python 3.13
    # only: started with -I -S, Python 3.12 has not imported os. CI runs 3.12 and caught that on 7 December.)
    walk_os = walk.replace("os = glb['sys'].modules['os']", "os = glb['__builtins__'].__import__('os')")
    assert walk_os != walk and not H._is_safe_python(walk_os % "os.getcwd()")
    assert H.eval_python_restricted(walk_os % "os.getcwd()", [["a"]], ["x"], [["b"]], _skip_filter=True)[0]    # not a boundary
    assert not H.eval_python_restricted(walk_os % "os.close(os.open('/etc/hostname', 0))", [["a"]], ["x"], [["b"]], _skip_filter=True)[0]
    assert not H.eval_python_restricted(walk_os % "glb['__builtins__'].__import__('socket').socket()", [["a"]], ["x"], [["b"]], _skip_filter=True)[0]


def test_api_keys_go_only_to_their_own_hosts(monkeypatch):
    monkeypatch.setenv("HF_TOKEN", "hf_test")
    monkeypatch.setenv("OPENAI_API_KEY", "sk_test")
    key = lambda url: H.OpenAICompatBackend("m", base_url=url).api_key
    assert key("http://127.0.0.1:8080/v1") == "local"
    assert key("https://example.com/v1") == "local"
    assert key("https://evilhuggingface.co/v1") == "local"
    assert key("http://router.huggingface.co/v1") == "local"                 # not over plain http
    assert key("https://router.huggingface.co/v1") == "hf_test"
    assert key("https://api.openai.com/v1") == "sk_test"
    assert H.OpenAICompatBackend("m", base_url="https://example.com/v1", api_key="given").api_key == "given"


def test_arm_c_receives_unlabeled_symmetrically_and_runner_rejects_unlabeled_crash():

    seen_unlabeled = []

    class RecordingBackend(H.SLMBackend):
        def complete(self, prompt, max_tokens=256, temperature=0.0):
            seen_unlabeled.append(prompt)
            # First candidate uses US %m/%d/%Y (fits train 04/04, crashes on unlabeled 25/04 -> MUST be rejected!)
            # Second candidate uses EU %d/%m/%Y (succeeds on both!)
            if len(seen_unlabeled) == 1:
                return "```python\nimport datetime\ndef transform(row):\n    return datetime.datetime.strptime(row[0], '%m/%d/%Y').strftime('%Y-%m-%d')\n```"
            return "```python\nimport datetime\ndef transform(row):\n    return datetime.datetime.strptime(row[0], '%d/%m/%Y').strftime('%Y-%m-%d')\n```"

    tr_in, tr_out = [["04/04/2020"]], ["2020-04-04"]
    te_in = [["25/04/2020"], ["01/12/2024"]]
    # code written by a model is not run unless it is asked for
    outs0, meta0 = H.arm_python_passk(tr_in, tr_out, te_in, RecordingBackend(), k=2)
    assert outs0 is None and meta0["skipped"] and not seen_unlabeled
    outs, meta = H.arm_python_passk(tr_in, tr_out, te_in, RecordingBackend(), k=2, allow_model_code=True)
    assert meta["fits"] and meta["attempt"] == 2
    assert outs == ["2020-04-25", "2024-12-01"]
    # Verify unlabeled row "25/04/2020" was passed symmetrically in the Python prompt!
    assert "25/04/2020" in seen_unlabeled[0]


def test_bench_hybrid31_splits_separated():
    ident = B31.make_identifiable_tasks(seed=31, n_test=10)
    ambig = B31.make_ambiguous_tasks(seed=31, n_test=10)
    assert all(t["split"] == "identifiable" for t in ident)
    assert all(t["split"] == "ambiguous" for t in ambig)
    assert not ({t["category"] for t in ident} & {t["category"] for t in ambig})
    # Every Multicolumn_Split task has 3 distinct train cities; every NumericRange_Identifiable has an offset >= 25
    for t in ident:
        if t["category"] == "Multicolumn_Split":
            assert len({r[1] for r in t["train_in"]}) == 3, t["name"]
        if t["category"] == "NumericRange_Identifiable":
            assert any((float(r[0]) % 50) >= 25 for r in t["train_in"]), t["name"]
    # _eval_unqueried excludes duplicate test rows sharing the exact input of a queried row
    fake_fit = {"tree": ("in", 0)}
    ok_dup, _ = B31._eval_unqueried(fake_fit, [["a"], ["a"], ["b"]], ["WRONG", "WRONG", "b"], None, [0])
    assert ok_dup is True


def test_bench_hybrid31_click_arms_come_with_their_controls():
    # a click is an extra labelled example: every click arm has the old engine with the same rows beside it
    tasks = [t for t in B31.make_ambiguous_tasks(seed=31, n_test=8) if t["category"] == "DateTime_Ambiguous"][:2]
    rows = B31.run_benchmark(tasks, max_exec=400_000)
    again = B31.run_benchmark(tasks, max_exec=400_000)
    drop = lambda rs: [{k: v for k, v in r.items() if k != "cpu"} for r in rs]
    assert drop(rows) == drop(again)                                           # an execution cap: the same rows twice
    for r in rows:
        assert all(k in r for k in B31.ARMS)
        for k in (1, 2):
            if r[f"active_{k}c_clicks"] == 0:
                assert r[f"ctl_same_{k}c_right"] == r["leg_right"]
    s = B31.summarize(rows)
    assert {"click 1 - same rows", "click 2 - same rows", "ranker - lightest of k"} <= set(s["paired"])
    assert B31.mcnemar([1, 1, 0, 0], [1, 0, 1, 1]) == (1, 2, 1.0)


# ----------------------------- 3. Mandatory-Z3, Ruler Rewrite Mining, E-Graph DAG Saturation, Real Algebraic Superopt
def test_mandatory_z3_contract_never_mislabeled():
    if not EG.has_z3():
        with pytest.raises(EG.Z3RequiredError):
            EG.verify_equiv(PS.real_abs_signed(), PS.real_abs_signed(), nin=1, require_z3=True)
        with pytest.raises(EG.Z3RequiredError):
            PS.PeepholeSuperopt().optimize(PS.real_abs_signed(), nin=1, require_z3=True)
        with pytest.raises(EG.Z3RequiredError):
            EG.mine_rewrite_rules(["ADD", "SUB", "AND", "OR"], max_size=2, require_z3=True)
        # Explicit opt-out require_z3=False MUST tag proved=False and method="unverified_sampled"
        vr = EG.verify_equiv(PS.real_abs_signed(), PS.real_abs_signed(), nin=1, require_z3=False)
        assert vr["equiv"] and (not vr["proved"]) and vr["method"] == "unverified_sampled"


def test_ruler_mining_and_egraph_dag_saturation_formally_proved():
    rules = EG.mine_rewrite_rules(["NOT", "AND", "OR", "XOR", "ANDN"], max_size=3, require_z3=True, seed=0)
    assert len(rules) >= 10
    assert all(r["proved"] for r in rules)
    # Must discover genuine algebraic identities like AND(?a, NOT(?b)) -> ANDN(?a, ?b)
    rule_texts = [r["text"] for r in rules]
    assert any("ANDN(" in t for t in rule_texts), rule_texts

    # Real 10-line De Morgan + disjunctive-XOR circuit -> 1 line XOR(x0, x1), formally proved!
    r1 = EG.egraph_optimize(PS.real_nand_xor_circuit(), nin=2, rules=rules, require_z3=True)
    assert r1["proved"] and r1["orig_lines"] == 10 and r1["opt_lines"] == 1, r1
    for x, y in ((0, 0), (0, -1), (-1, 0), (-1, -1), (0x123456789ABCDEF0, 0x0F0F0F0F0F0F0F0F)):
        assert superopt.run_prog(r1["program"], (V.s64(x), V.s64(y))) == V.s64(x ^ y)

    # Real 7-line 3-input De Morgan mux -> 3 lines, formally proved!
    r2 = EG.egraph_optimize(PS.real_bitwise_mux_3in(), nin=3, rules=rules, require_z3=True)
    assert r2["proved"] and r2["orig_lines"] == 7 and r2["opt_lines"] <= 3, r2

    # Real 10-line shared-DAG 3-input bitwise kernel -> shrinks cleanly, formally proved!
    r3 = EG.egraph_optimize(PS.real_shared_dag_bitwise(), nin=3, rules=rules, require_z3=True)
    assert r3["proved"] and r3["opt_lines"] < r3["orig_lines"] and r3["opt_lines"] <= 4, r3

    # Explicit DAG-sharing test: m = SAR63(x); (x ^ m) - m uses m TWICE -> DAG extractor emits 3 ops (NOT 4!)
    eg = EG.EGraph()
    x0 = eg.add(("x0", ()))
    m = eg.add(("SAR63", (x0,)))
    xm = eg.add(("XOR", (x0, m)))
    root = eg.add(("SUB", (xm, m)))
    prog, out_v = eg.extract_dag(root, nin=1)
    assert out_v is None and len(prog) == 3, prog
    for x in (0, 1, -1, -42, 123456, -(1 << 62)):
        assert superopt.run_prog(prog, (x,)) == V.s64(abs(x))


def test_peephole_real_algebraic_kernels():
    opt = PS.PeepholeSuperopt(partner=True)
    req_z3 = EG.has_z3()

    # H2 popcount: textbook 14-line SWAR -> 12 lines (Stage 1 + prefix-invariant Stage 3)
    r_h2 = opt.optimize(PS.naive_h2_popcount(), nin=1, max_win=5, time_per_window=0.6, max_passes=4, seed=0, require_z3=req_z3)
    assert r_h2["orig_lines"] == 14 and r_h2["opt_lines"] == 12 and r_h2["proved"] == req_z3, r_h2
    for x in (0, 1, -1, 0x5555555555555555, V.s64(0xFFFFFFFFFFFFFFFF), 0x0102030405060708):
        assert superopt.run_prog(r_h2["program"], (x,)) == bin(V.u(x)).count("1")

    # A1 unsigned average: 7 lines -> 4 lines (carry-save identity)
    r_avg = opt.optimize(PS.real_avg_unsigned(), nin=2, max_win=7, time_per_window=0.8, max_passes=4, seed=0, require_z3=req_z3)
    assert r_avg["orig_lines"] == 7 and r_avg["opt_lines"] <= 4, r_avg
    for x, y in ((0, 0), (-1, -1), (1, 3), (V.s64(0xFFFFFFFFFFFFFFFE), V.s64(0xFFFFFFFFFFFFFFFF))):
        assert superopt.run_prog(r_avg["program"], (x, y)) == V.s64((V.u(x) + V.u(y)) >> 1)

    # A2 branchless signed abs: 5 lines -> 3 lines
    r_abs = opt.optimize(PS.real_abs_signed(), nin=1, max_win=5, time_per_window=0.6, max_passes=4, seed=0, require_z3=req_z3)
    assert r_abs["orig_lines"] == 5 and r_abs["opt_lines"] == 3, r_abs
    for x in (0, 1, -1, -9999999999, (1 << 62)):
        assert superopt.run_prog(r_abs["program"], (x,)) == V.s64(abs(x))

    # A3 bitwise half-adder sum: 6 lines -> 1 line ADD(x0, x1)
    r_add = opt.optimize(PS.real_half_adder_sum(), nin=2, max_win=6, time_per_window=0.6, max_passes=4, seed=0, require_z3=req_z3)
    assert r_add["orig_lines"] == 6 and r_add["opt_lines"] == 1, r_add
    for x, y in ((0, 0), (-1, 1), (123456789, -987654321), ((1 << 63) - 1, 1)):
        assert superopt.run_prog(r_add["program"], (x, y)) == V.s64(x + y)


def test_verified_algebraic_data_factory():
    fd, path = tempfile.mkstemp(suffix=".jsonl")
    os.close(fd)
    try:
        res = PS.generate_verified_pairs(n_pairs=6, out_jsonl=path, seed=3, require_z3=True)
        assert res["pairs_generated"] == 6 and res["all_pairs_proved"] and res["mean_lines_saved"] >= 2.0, res
        with open(path) as f:
            lines = [ln for ln in f if ln.strip()]
        assert len(lines) == 6
    finally:
        if os.path.exists(path):
            os.remove(path)


# ------------------------------------ 4. CMX Read-Only Mode, Poisoning Resistance, Tree-Marginalized Residual Mixing
def test_cmx_load_sets_nbits():
    m = cmx.CMX(nbits=6, hbits=12, lbits=6)
    m2 = cmx.CMX.from_bytes(m.to_bytes())
    assert m2.nbits == 6
    fd, path = tempfile.mkstemp(suffix=".cmx")
    os.close(fd)
    try:
        m.save(path)
        m3 = cmx.CMX.load(path)
        assert m3.nbits == 6
    finally:
        os.remove(path)
    with pytest.raises(ValueError):
        cmx.CMX.load(path + ".does_not_exist")
    # Out-of-range symbol MUST fail cleanly without mutating model or entity
    e0 = m.entity()
    fp0 = m.fingerprint()
    with pytest.raises(ValueError):
        m.score(e0, [1, 2, 999], mode=7)
    assert m.fingerprint() == fp0


def test_cmx_true_readonly_mode0_and_history_only_mode8():
    m = cmx.CMX(nbits=6, hbits=12, lbits=6)
    e0 = m.entity()
    _, e1 = m.score(e0, [3, 7, 3, 7, 3, 7, 3, 7], mode=7)
    fp0 = m.fingerprint()

    # mode=0 MUST mutate neither shared model nor entity bytes!
    c1, e_ro1 = m.score_q16(e1, [42, 42, 42, 42], mode=0)
    c2, e_ro2 = m.score_q16(e1, [42, 42, 42, 42], mode=0)
    assert m.fingerprint() == fp0
    assert e_ro1 == e1 and e_ro2 == e1
    assert np.array_equal(c1, c2)
    # Since mode=0 does not advance history or tables, all 4 identical symbols get identical costs
    assert len(set(c1.tolist())) == 1

    # mode=8 advances history/n without mutating shared model or e->loc counters
    _, e_h = m.score_q16(e1, [42], mode=8)
    assert m.fingerprint() == fp0
    assert e_h[:20] != e1[:20]      # n and hist header updated
    assert e_h[20:] == e1[20:]      # entity local counters e->loc untouched!


def test_cmx_next_dist_conservation_and_tree_marginalized_base_identity():
    m = cmx.CMX(nbits=6, hbits=12, lbits=6)
    V_sz = 1 << 6
    e0 = m.entity()
    fp0 = m.fingerprint()
    rng = np.random.default_rng(123)
    logits = rng.normal(0.0, 2.0, size=V_sz)
    p_base = np.exp(logits - logits.max())
    p_base /= p_base.sum()

    dist = m.next_dist(e0, aux=0, base_p=p_base)
    assert m.fingerprint() == fp0
    assert dist.shape == (V_sz,)
    assert abs(float(dist.sum()) - 1.0) < 1e-12
    assert np.all(dist >= 0.0)
    # Cold-start residual mixing with w_base = 1.0 must recover P_base closely!
    assert float(np.max(np.abs(dist - p_base))) < 0.015
    kl = float(np.sum(p_base * np.log2(np.clip(p_base, 1e-12, 1.0) / np.clip(dist, 1e-12, 1.0))))
    assert kl < 0.01, kl

    # Verify -log2(dist[s]) agrees with read-only score(mode=0, base_p=p_base) across all V symbols
    for sym in (0, 1, 17, 31, 32, 63):
        bits, e_after = m.score(e0, [sym], aux=[0], mode=0, base_p=p_base)
        assert e_after == e0
        assert abs(float(bits[0]) - (-np.log2(dist[sym]))) < 0.015


def test_cmx_slow_drift_poisoning_resistance():
    res = CC.benchmark_poisoning_resistance(n_entities=12, train_len=180, burst_len=25, tail_normal=30, seed=11)
    ug = res["ungated_mode4"]
    gt = res["gated_readonly"]
    # Ungated mode=4 MUST get poisoned (surprise collapses & late attack recall drops sharply)
    assert ug["mean_last_attack_bits"] < ug["mean_first_attack_bits"] - 2.0, ug
    assert ug["attack_recall_late_5_to_25"] < 0.5, ug
    # Gated read-only scoring MUST resist poisoning completely!
    assert gt["attack_recall_all"] >= 0.98 and gt["attack_recall_late_5_to_25"] >= 0.98, gt
    assert gt["mean_last_attack_bits"] >= gt["mean_first_attack_bits"] - 0.1, gt
    assert gt["entity_state_unpoisoned_on_attack"] is True


def test_cmx_residual_base_mixing_beats_standalone_on_drift():
    res = CC.benchmark_residual_base_mixing(nbits=6, seed=17)
    dr = res["drift_entities"]
    co = res["cold_start_entities"]
    # Residual CMX must beat BOTH standalone trained base model AND standalone CMX on drift & cold-start streams!
    assert dr["residual_cmx_bits"] < dr["standalone_base_bits"] - 0.15, dr
    assert dr["residual_cmx_bits"] < dr["standalone_cmx_bits"] - 0.15, dr
    assert co["residual_cmx_bits"] < co["standalone_base_bits"] - 0.10, co
    assert co["residual_cmx_bits"] < co["standalone_cmx_bits"] - 0.15, co
    # On cold-start step 0, residual CMX inherits P_base immediately (far better than blind CMX!)
    assert co["step0_residual_bits"] < co["step0_cmx_bits"] - 0.5, co


def test_cmx_semantic_aux_56bit_and_cascade():
    v = CC.pack_aux_56((1 << 60) - 1, bucket_id=0xFFFF)
    assert 0 <= v <= CC.AUX_MASK_56
    train_s, test_s, _ = CC.make_synthetic_log_streams(n_entities=20, train_len=120, test_len=120, anomaly_rate=0.004, seed=1)
    cas_no = CC.StreamingAnomalyCascade(nbits=8, hbits=13, lbits=6, alert_frac=0.01)
    cas_no.fit(train_s, use_aux=False)
    r_no = cas_no.score_and_triage(test_s, use_aux=False, gate_updates=True)

    cas_yes = CC.StreamingAnomalyCascade(nbits=8, hbits=13, lbits=6, alert_frac=0.01)
    cas_yes.fit(train_s, use_aux=True)
    r_yes = cas_yes.score_and_triage(test_s, use_aux=True, gate_updates=True)

    assert r_yes["mean_bits"] < r_no["mean_bits"]
    assert r_yes["compute_reduction_x"] >= 50.0
    assert r_yes["aux_cache_hit_rate"] > 0.5


# -------------------------------------------- 5. Offline Tabular: Strong Baseline + 2-Fold CMX Cross-Fitting
def test_offline_tabular_crossfit_zero_insample_leakage():
    rows = OT.make_dirty_enterprise_table(n_customers=20, rows_per_cust=15, seed=3)
    periods = np.array([r["period"] for r in rows])
    toks = np.arange(len(rows), dtype=np.int32) % 24
    _, fm1 = OT.crossfit_cmx_surprise(rows, toks, periods, nbits=6, hbits=12, lbits=5)

    # Perturb ONLY fold-0 customers' period-0 tokens: fold-0's eval shared model (trained on fold-1) MUST be untouched!
    toks2 = toks.copy()
    for i, r in enumerate(rows):
        if r["customer"] % 2 == 0 and periods[i] == 0:
            toks2[i] = (toks2[i] + 7) % 24
    _, fm2 = OT.crossfit_cmx_surprise(rows, toks2, periods, nbits=6, hbits=12, lbits=5)
    assert fm1[0].model.fingerprint() == fm2[0].model.fingerprint()
    assert fm1[1].model.fingerprint() != fm2[1].model.fingerprint()


def test_offline_tabular_extractors_are_right_and_every_baseline_is_reported():
    import re
    rows = OT.make_dirty_enterprise_table(n_customers=30, rows_per_cust=12, seed=5)
    ext = OT.synthesize_column_extractors(rows)
    # what sx.c adds here: extractors from three examples a column that are right on every row
    for r in rows:
        assert ext["memo"]["run"]([r["raw_memo"]]) == re.match(r"POS:([A-Z]+)-", r["raw_memo"]).group(1)
        assert float(ext["amt"]["run"]([r["raw_amt"]])) == float(re.sub(r"[^0-9.]", "", r["raw_amt"]))
        assert int(ext["day"]["run"]([r["raw_date"]])) == int(r["raw_date"][:2])
    # the history features use earlier rows only: a customer's first payment has none
    hist = OT.customer_history_features(rows)
    first = [i for i, r in enumerate(rows) if r["step"] == 0]
    assert hist.shape == (len(rows), 3) and (hist[first, 0] == 0).all() and (hist[first, 2] == 1).all()
    res = OT.benchmark_offline_tabular()
    assert res["runtime_llm_ms_per_row"] == 0.0
    # the label of the generated table depends on the customer's history: a baseline without it is not the one to beat
    assert res["std_plus_customer_history_lightgbm"]["test_ap"] > res["std_pandas_regex_tfidf_lightgbm"]["test_ap"] + 0.05, res
    assert {"delta_ap_vs_std_plus_history", "delta_ap_vs_std_regex_tfidf"} <= set(res)


# ------------------------------------------------------------------ 6. BankSim Decision-List Fixes
def test_mutual_info_empty_safe():
    P = np.zeros((4, 0), dtype=bool)
    y = np.zeros(0, dtype=bool)
    mi = banksim.mutual_info(P, y)
    assert mi.shape == (4,) and np.all(mi == 0.0)


def test_decision_list_recall_oriented_high_prevalence_exception():
    # Benign exception `c` has 88% prevalence so raw `(a & b)` has low F1 (~0.21), whereas narrow distractor
    # `(a & b & d)` has higher pre-exception F1 (~0.30). Only recall-oriented positive candidates recover `(a & b) & ~c`!
    rng = np.random.default_rng(7)
    n = 6000
    a = rng.random(n) < 0.40
    b = rng.random(n) < 0.45
    c = rng.random(n) < 0.88
    y = (a & b) & (~c)
    # Narrow high-precision distractor covering 35% of y with almost zero FPs
    d = (y & (rng.random(n) < 0.35)) | ((~y) & (rng.random(n) < 0.002))
    P = np.array([a, b, c, d], dtype=bool)
    names = ["amount >= 200", "category = travel", "trusted repeat customer", "narrow_signal"]

    pos_rules, _ = banksim.learn_rules(P, y, max_rules=3, budget=800)
    pos_pred = banksim.apply_rules(P, pos_rules)
    pos_f1 = banksim.f1(int((pos_pred & y).sum()), int((pos_pred & ~y).sum()), int((~pos_pred & y).sum()))

    dl_rules, _ = banksim.learn_decision_list(P, y, max_rules=3, budget=1200)
    dl_pred = banksim.apply_decision_list(P, dl_rules)
    dl_f1 = banksim.f1(int((dl_pred & y).sum()), int((dl_pred & ~y).sum()), int((~dl_pred & y).sum()))

    rendered = banksim.format_decision_list(dl_rules, names)
    assert dl_f1 > 0.99 and dl_f1 > pos_f1 + 0.30, (pos_f1, dl_f1, rendered)
    assert any("AND NOT (" in line for line in rendered), rendered


def test_decision_list_directed_benign_enrichment_beats_fraud_distractors():
    # 55 strong fraud-enriched distractors (> beam_keep=40) that are 100% fraud-pure inside (a & b) (30% recall)
    # and noisy outside (a & b), so they have huge symmetric MI with ~y inside eff=(a & b) (crowding out `c` under
    # symmetric mutual_info) without being able to form a high-F1 positive-only rule. Directed benign_enrichment
    # ranks all 55 negative and true benign exception `c` #1!
    rng = np.random.default_rng(19)
    n = 5000
    a = rng.random(n) < 0.35
    b = rng.random(n) < 0.45
    c = rng.random(n) < 0.65
    y = (a & b) & (~c)
    fraud_distractors = [
        (y & (rng.random(n) < 0.30)) | ((~(a & b)) & (rng.random(n) < 0.40))
        for _ in range(55)
    ]
    P = np.array([a, b, c] + fraud_distractors, dtype=bool)
    names = ["a", "b", "benign_exc"] + [f"fraud_dist_{i}" for i in range(55)]

    eff = a & b
    be = banksim.benign_enrichment(P, y, eff)
    assert be[2] > 0.05                    # true benign exception `c` strongly positive
    assert np.all(be[3:] <= 0.0)           # all 55 fraud distractors strictly <= 0!
    assert int(np.argmax(be)) == 2         # `c` ranked #1!

    dl_rules, _ = banksim.learn_decision_list(P, y, max_rules=2, budget=1500)
    dl_pred = banksim.apply_decision_list(P, dl_rules)
    dl_f1 = banksim.f1(int((dl_pred & y).sum()), int((dl_pred & ~y).sum()), int((~dl_pred & y).sum()))
    rendered = banksim.format_decision_list(dl_rules, names)
    assert dl_f1 > 0.99, (dl_f1, rendered)
    assert any("AND NOT (" in line for line in rendered), rendered


def test_decision_list_global_exception_carving():
    rng = np.random.default_rng(23)
    n = 4000
    a = rng.random(n) < 0.20
    b = rng.random(n) < 0.20
    c = rng.random(n) < 0.60
    y = (a | b) & (~c)
    P = np.array([a, b, c], dtype=bool)

    # Directly verify _carve_global_exceptions (base_mask=None) carves `c` across BOTH rules and preserves apply_decision_list!
    rules = [((0,), []), ((1,), [])]
    pred0 = banksim.apply_decision_list(P, rules)
    tp0 = int((pred0 & y).sum())
    f1_0 = banksim.f1(tp0, int(pred0.sum()) - tp0, int(y.sum()) - tp0)
    pred1, f1_1, _ = banksim._carve_global_exceptions(P, y, pred0, rules, f1_0, budget=400, exc_max_len=2)
    assert f1_1 > 0.99 and f1_1 > f1_0 + 0.30
    assert np.array_equal(banksim.apply_decision_list(P, rules), pred1)
    assert all((2,) in excs for _, excs in rules)

    # End-to-end learn_decision_list also recovers F1 > 0.99 on (a | b) & ~c
    dl_rules, _ = banksim.learn_decision_list(P, y, max_rules=3, budget=1000)
    dl_pred = banksim.apply_decision_list(P, dl_rules)
    dl_f1 = banksim.f1(int((dl_pred & y).sum()), int((dl_pred & ~y).sum()), int((~dl_pred & y).sum()))
    assert dl_f1 > 0.99, dl_f1
