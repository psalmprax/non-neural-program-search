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


def test_retirement_of_an_unused_definition():
    stale = D.Definition("D0_9", M(M(M(H(0), H(0)), H(0)), H(0)), "test")     # occurs nowhere in the corpus
    out = D.run_cycle(C["source"], [stale], D.MODEL_A, 2)
    assert stale.status == "RETIRED" and stale not in out["live"]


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


def test_the_kill_criterion():
    assert D.kill([0.1, 0.15, 0.19]) and not D.kill([0.1, 0.3, 0.1]) and not D.kill([0.0, 0.0])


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
