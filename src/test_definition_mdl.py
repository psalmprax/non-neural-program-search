"""Phase 2 software: definition discovery by compression (src/definition_mdl.py, src/definition_transfer.py) and the
Lean definition path (src/umsd/lean_import.py), on the development corpus written for these tests."""
import json
import os

import pytest

import definition_mdl as D
import definition_transfer as T
from holdout_tiers import parse_formula
from umsd.lean_import import LeanImportError, render_definitions_module

HERE = os.path.dirname(os.path.abspath(__file__))
DOC = json.load(open(os.path.join(HERE, "fixtures", "umsd_definition_dev_corpus_v0.json")))
C = {k: [parse_formula(f) for f in v] for k, v in DOC["corpora"].items()}
AXIOMS = [parse_formula(f) for f in DOC["axioms"]]
H = lambda k: ("hole", k)
M = lambda a, b: ("app", "mul", (a, b))
SANDWICH = M(H(0), M(H(1), H(0)))
FRONT = M(M(H(0), H(1)), H(0))


def test_cost_models_on_one_statement():
    f = C["source"][0]                    # forall x y. x*(y*x) = (x*y)*x
    assert D.formula_cost(f, D.MODEL_A) == 4 + 1 + (4 + 1 + 4 + 1 + 1) * 2
    assert D.formula_cost(f, D.MODEL_B) == 1 + 1 + (1 + 1 + 1 + 1 + 1) * 2
    assert D.formula_depth(f) == 2


def test_anti_unification_keeps_common_structure_and_turns_variables_into_holes():
    x, y, z = ("var", "x"), ("var", "y"), ("var", "z")
    assert D.normalize(D.lgg(M(x, M(y, x)), M(z, M(x, z)))) == SANDWICH
    assert D.normalize(D.lgg(M(x, x), M(y, z))) == M(H(0), H(1))
    assert D.match(SANDWICH, M(M(x, y), M(z, M(x, y)))) == {0: M(x, y), 1: z}


def test_gates_admit_the_repeated_shapes_and_refuse_renamings():
    by_body = {c.body: D.gates(c, "d", C["source"], D.MODEL_A) for c in D.generate(C["source"])}
    assert by_body[SANDWICH]["status"] == by_body[FRONT]["status"] == "PROVISIONAL"
    assert by_body[M(H(0), H(1))]["status"] == "G4"          # a bare renaming of mul lowers no depth
    for r in by_body.values():
        if r["status"] == "PROVISIONAL":
            assert r["delta_dl"] <= -max(4, 0.15 * r["definition_cost"])
            assert r["median_depth_after"] < r["median_depth_before"]


def test_a_cycle_respects_the_caps_and_both_cost_models_agree():
    a = D.run_cycle(C["source"], [], D.MODEL_A, 1)
    b = D.run_cycle(C["source"], [], D.MODEL_B, 1)
    assert len(a["admitted"]) <= D.MAX_NEW_PER_CYCLE and {d.body for d in a["live"]} == {SANDWICH, FRONT}
    assert a["mean_cost_after"] < a["mean_cost_before"]
    assert all(d.balance > 0 and d.ledger for d in a["live"])
    assert D.audit_overlap(a["live"], b["live"]) == {"jaccard": 1.0, "suspect": False}


def test_retirement_of_unused_and_of_costly_definitions_leaves_the_callers_copies_alone():
    stale = D.Definition("D0_9", M(M(M(H(0), H(0)), H(0)), H(0)), "test")     # occurs nowhere in the corpus
    costly = D.Definition("D0_8", M(H(0), H(1)), "test", [3])                  # a renaming of mul: costs more
    out = D.run_cycle(C["source"], [stale, costly], D.MODEL_A, 2)
    assert {d.name for d in out["retired"]} >= {"D0_9", "D0_8"} and not {"D0_9", "D0_8"} & {d.name for d in out["live"]}
    assert stale.status == "PROVISIONAL" and stale.ledger == [] and costly.ledger == [3]
    first = D.run_cycle(C["source"], [], D.MODEL_A, 1)["live"]
    before = [list(d.ledger) for d in first]
    first_b = D.run_cycle(C["source"], [], D.MODEL_B, 1)["live"]
    audited = D.audited_cycle(C["source"], first, 2, D.finite_models([("mul", 2)], AXIOMS, 2), live_b=first_b)
    own = D.run_cycle(C["source"], first_b, D.MODEL_B, 2)["live"]
    assert {d.body: d.ledger for d in audited["live_b"]} == {d.body: d.ledger for d in own}
    with pytest.raises(ValueError):
        D.audited_cycle(C["source"], first, 2, [])
    with pytest.raises(ValueError):
        D.run_cycle(C["source"], first, D.MODEL_A, 1)            # the cycle number is taken
    assert [d.ledger for d in first] == before and not audited["audit"]["suspect"]
    assert audited["possibly_equivalent"] and audited["model_sha256"] == D.cost_model_hash(D.MODEL_A)
    assert audited["uses"][0] and all(len(d.ledger) == 2 for d in audited["live"])


def test_each_gate_can_refuse():
    v = lambda *n: [("var", x) for x in n]
    x, y, z, w = v("x", "y", "z", "w")
    st = lambda l, r: ("forall", ("x", "y", "z", "w"), ("eq", l, r))
    run = lambda body, corpus: D.gates(D.refit(D.Candidate(body), corpus), "d", corpus, D.MODEL_A)["status"]
    wide = M(M(H(0), H(1)), M(H(2), H(3)))
    corpus = [st(M(M(x, y), M(z, w)), x), st(M(M(x, x), M(z, w)), y), st(M(M(x, y), M(y, w)), z)]
    assert run(wide, corpus) == "G1"
    same = [st(M(x, M(y, x)), a) for a in (x, y, M(x, y))]
    assert run(SANDWICH, same) == "G2"                          # three uses of one instantiation
    renamed = same[:2] + [("forall", ("p", "q"), ("eq", M(v("p")[0], M(v("q")[0], v("p")[0])), v("p")[0]))]
    assert run(SANDWICH, renamed) == "G2"                       # a change of variable names is no new instantiation
    two = [st(M(x, M(y, x)), x), st(M(M(x, y), M(z, M(x, y))), x)]
    copies = two + [("forall", ("a", "b"), ("eq", M(v("a")[0], M(v("b")[0], v("a")[0])), v("a")[0]))]
    assert run(SANDWICH, copies) == "G3"                        # one of the three is a renamed copy
    assert run(M(H(0), H(1)), C["source"]) == "G4"
    assert run(M(H(0), M(H(1), H(2))), C["source"]) == "G6"


def test_the_caps_hold_and_admission_follows_the_corpus_as_it_changes(monkeypatch):
    assert (D.MAX_LIVE, D.MAX_NEW_PER_CYCLE) == (40, 5)
    out = D.run_cycle(C["source"], [], D.MODEL_A, 1)
    assert len(out["admitted"]) == 2 and all(d.ledger[-1] <= -4 for d in out["live"])
    assert [D.expand(f, {d.name: d.body for d in out["live"]}) for f in out["corpus"]] == C["source"]
    monkeypatch.setattr(D, "MAX_NEW_PER_CYCLE", 1)
    one = D.run_cycle(C["source"], [], D.MODEL_A, 1)
    assert [d.ledger for d in one["live"]] == [[-15]]                    # the largest saving first
    monkeypatch.setattr(D, "MAX_NEW_PER_CYCLE", 5)
    monkeypatch.setattr(D, "MAX_LIVE", 1)
    assert len(D.run_cycle(C["source"], [], D.MODEL_A, 1)["live"]) == 1


def test_expansion_restores_the_arguments_in_order():
    a, b = M(("var", "x"), ("var", "y")), ("var", "z")
    body = M(M(H(0), H(1)), H(1))
    f = ("forall", ("x", "y", "z"), ("eq", M(M(a, b), b), b))
    g = D.rewrite(f, "d", body)
    assert g[2][1] == ("def", "d", (a, b)) and D.expand(g, {"d": body}) == f
    with pytest.raises(ValueError):
        D.Definition("d", M(H(1), H(0)), "test")


def test_transfer_admits_what_generalizes_and_records_what_does_not(tmp_path):
    cyc = D.run_cycle(C["source"], [], D.MODEL_A, 1)
    ledger = T.StrategyLedger(str(tmp_path / "transfer.jsonl"))
    res = T.apply_transfer(cyc["live"], C["source"], [C["target_1"], C["target_2"]], D.MODEL_A, ledger, 1)
    status = {d.body: d.status for d in cyc["live"]}
    assert status[SANDWICH] == "ADMITTED"
    assert status[FRONT] == "RETIRED"                          # the targets do not use (x*y)*x
    assert ledger.failures_by_strategy() == {"anti-unification of subterm pairs": 1}
    assert res["rate"] == 0.5 and not res["kill"]
    with pytest.raises(T.TransferError):
        T.transfer(cyc["live"][0], C["source"], [C["source"][:2], C["target_2"]], D.MODEL_A)


def test_a_retired_definition_is_removed_from_the_statements_and_not_proposed_again(tmp_path):
    cyc = D.run_cycle(C["source"], [], D.MODEL_A, 1)
    ledger = T.StrategyLedger(str(tmp_path / "transfer.jsonl"))
    T.apply_transfer(cyc["live"], C["source"], [C["target_1"], C["target_2"]], D.MODEL_A, ledger, 1)
    assert ledger.rejected() == {FRONT}
    drop = {d.name for d in cyc["live"] if d.status == "RETIRED"}
    corpus = D.without(cyc["corpus"], cyc["live"], drop)
    kept = [d for d in cyc["live"] if d.name not in drop]
    assert all(set(D.used_definitions(f)) <= {d.name for d in kept} for f in corpus)
    nxt = D.run_cycle(corpus, kept, D.MODEL_A, 2, rejected=ledger.rejected())
    assert FRONT not in {d.body for d in nxt["live"]} and SANDWICH in {d.body for d in nxt["live"]}


def test_disjointness_sees_through_definitions_and_side_order():
    cyc = D.run_cycle(C["source"], [], D.MODEL_A, 1)
    d = next(x for x in cyc["live"] if x.body == SANDWICH)
    defs = {x.name: x.body for x in cyc["live"]}
    with pytest.raises(T.TransferError):
        T.transfer(d, cyc["corpus"], [C["source"][1:], C["target_2"]], D.MODEL_A, defs)
    flipped = [("forall", f[1], ("eq", f[2][2], f[2][1])) for f in C["source"]]
    with pytest.raises(T.TransferError):
        T.transfer(d, C["source"], [flipped, C["target_2"]], D.MODEL_A)


def test_statement_keys_ignore_what_does_not_change_a_statement():
    x, y = ("var", "x"), ("var", "y")
    f = ("forall", ("x", "y"), ("eq", M(x, y), x))
    for g in (("forall", ("y", "x"), f[2]), ("forall", ("x",), ("forall", ("y",), f[2])), ("forall", ("x", "y", "z"), f[2]),
              ("forall", ("y", "x"), ("eq", y, M(y, x)))):
        assert D.statement_key(g) == D.statement_key(f)
    assert D.statement_key(("forall", ("x", "y"), ("eq", M(x, y), y))) != D.statement_key(f)
    assert D.statement_key(("exists", ("x", "y"), f[2])) != D.statement_key(f)
    p, q = ("eq", M(x, x), x), ("eq", M(x, M(x, x)), x)
    q_y = ("eq", M(y, M(y, y)), y)
    side = lambda a, va, b, vb: ("and", (("forall", va, a), ("forall", vb, b)))
    assert D.alpha_key(side(p, ("x",), q, ("x",))) == D.alpha_key(side(p, ("x",), q_y, ("y",))) == \
        D.alpha_key(side(p, ("x", "y"), q_y, ("y",)))
    e = lambda a, b: ("forall", ("x",), ("exists", ("y",), ("eq", M(a, b), a)))
    assert D.alpha_key(e(x, y)) != D.alpha_key(e(y, x))


def test_transfer_needs_both_corpora():
    d = D.Definition("d", SANDWICH, "test")
    x, y = ("var", "x"), ("var", "y")
    barren = [("forall", ("x", "y"), ("eq", M(x, y), M(y, x)))]
    for targets in ([C["target_1"], barren], [barren, C["target_1"]]):
        assert not T.transfer(d, C["source"], targets, D.MODEL_A)["transferred"]


def test_a_repeated_target_statement_counts_once_and_a_new_ledger_is_empty(tmp_path):
    d = D.Definition("d", SANDWICH, "test")
    x, y = ("var", "x"), ("var", "y")
    one = ("forall", ("x", "y"), ("eq", M(x, M(y, x)), y))
    renamed = ("forall", ("y", "x"), ("eq", M(y, M(x, y)), x))
    a = T.transfer(d, C["source"], [[one] * 4 + [renamed] * 4, C["target_2"]], D.MODEL_A)
    assert a["targets"][0]["delta_dl"] > 0 and not a["transferred"]
    ledger = T.StrategyLedger(str(tmp_path / "none.jsonl"))
    assert ledger.rejected() == set() and ledger.rates() == [] and not ledger.failures_by_strategy()


def test_the_two_target_corpora_must_differ_from_each_other():
    with pytest.raises(T.TransferError):
        T.check_disjoint(C["source"], [C["target_1"], C["target_1"][:1] + C["target_2"]])


def test_the_audit_threshold():
    ds = [D.Definition(f"d{i}", b, "t") for i, b in enumerate([SANDWICH, FRONT, M(H(0), H(0))])]
    assert D.audit_overlap(ds[:1], ds[:2])["suspect"] and not D.audit_overlap(ds[:2], ds)["suspect"]


def test_the_consequence_count_catches_a_rewrite_that_changes_meaning(monkeypatch):
    models = D.finite_models([("mul", 2)], AXIOMS, 2)
    true = [parse_formula(f) for f in DOC["axioms"]] * 1
    x, y = ("var", "x"), ("var", "y")
    true.append(("forall", ("x", "y"), ("eq", M(x, M(y, x)), M(M(x, y), x))))
    assert D.accept_cycle(true, {}, {"d": SANDWICH}, models, D.MODEL_A)["accepted"]
    real = D.rewrite
    monkeypatch.setattr(D, "rewrite", lambda f, n, b, o=None: _swap(real(f, n, b, o)))
    assert not D.accept_cycle(true, {}, {"d": SANDWICH}, models, D.MODEL_A)["accepted"]
    with pytest.raises(ValueError):
        D.accept_cycle(true, {}, {"d": SANDWICH}, [], D.MODEL_A)
    with pytest.raises(ValueError):
        D.finite_models([("f", 2), ("g", 2)], [], 3)


def _swap(f):
    if f[0] != "eq":                                            # rewrite calls itself: swap once, at the equation
        return f
    t = lambda x: ("def", x[1], x[2][::-1]) if x[0] == "def" else x
    return ("eq", t(f[1]), t(f[2]))


def test_the_kill_criterion():
    assert not D.kill([0.1, 0.2, 0.1]) and D.kill([0.1, 0.15, 0.19]) and not D.kill([0.1, 0.3, 0.1]) and not D.kill([0.0, 0.0])


def test_finite_models_redundancy_flags_and_cycle_acceptance():
    models = D.finite_models([("mul", 2)], AXIOMS, 2)
    assert sum(1 for n, _ in models if n == 2) == 8                # the labelled semigroups of order 2
    assert D.possibly_equivalent(M(H(0), M(H(1), H(0))), M(M(H(0), H(1)), H(0)), models)   # equal by associativity
    assert not D.possibly_equivalent(SANDWICH, M(H(1), M(H(0), H(1))), models)
    acc = D.accept_cycle(C["heldout"], {}, {"D1_4": SANDWICH}, models, D.MODEL_A)
    assert acc["accepted"] and acc["consequences_after"] == acc["consequences_before"]


def test_the_lean_definition_path_emits_defs_with_rfl_and_an_audit_line_for_each():
    cand = json.load(open(os.path.join(HERE, "fixtures", "umsd_gen_posthoc_square_commutation_v1.json")))["candidates"][0]
    body = {"apply": {"symbol": "mul", "arguments": [{"variable": "x1"}, {"apply": {"symbol": "mul", "arguments": [
        {"variable": "x2"}, {"variable": "x1"}]}}]}}
    module, audit = render_definitions_module(cand, [{"id": "D1_4", "parameters": ["x1", "x2"], "body": body}],
                                              "UmsdLean.A", "UmsdLean.B", "0" * 64)
    assert "def def_D1_4_" in module and ":= rfl" not in module and "\n  rfl\n" in module
    assert "axiom" not in module.replace("no axiom is declared", "")
    assert audit.count("#print axioms") == 2 and audit.startswith("import UmsdLean.B")
    with pytest.raises(LeanImportError):
        render_definitions_module(cand, [{"id": "D", "parameters": [], "body": body}], "UmsdLean.A", "UmsdLean.B",
                                  "0" * 64)
