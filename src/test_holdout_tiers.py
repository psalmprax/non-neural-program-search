"""Phase 1 software for the standing adversarial holdout (src/holdout_tiers.py, docs/umsd_holdout_tiers_v1.md).

Tests that need the C levels skip unless src/adversary_gen/advgen is built (`make -C src/adversary_gen`)."""
import copy
import json
import os
import random

import pytest

import holdout_tiers as H
from vendor.experiment_ledger import HoldoutContaminationError

HERE = os.path.dirname(os.path.abspath(__file__))
H1 = json.load(open(os.path.join(HERE, "fixtures", "umsd_holdout_h1_calibration_v1.json")))
FIXTURE = json.load(open(H.REGRESSION_FIXTURE))["candidates"][0]
SQ = H.conjecture_of(FIXTURE, "CONJ-SQUARES-COMMUTE")
MUL = H.Signature((("mul", 2),))
ADVGEN = os.environ.get("ADVGEN", H.DEFAULT_ADVGEN)
needs_advgen = pytest.mark.skipif(not os.path.exists(ADVGEN) and os.environ.get("HOLDOUT_REQUIRE_ADVGEN") != "1",
                                  reason="src/adversary_gen/advgen is not built")


def var(x):
    return {"variable": x}


def mul(a, b):
    return {"apply": {"symbol": "mul", "arguments": [a, b]}}


def forall(vs, body):
    return {"forall": {"variables": vs, "body": body}}


def eq(a, b):
    return {"equals": [a, b]}


def candidate(axioms, consequence, symbols=None):
    c = copy.deepcopy(FIXTURE)
    c["candidate_id"] = "TEST-" + str(abs(hash(json.dumps([axioms, consequence], sort_keys=True))) % 10 ** 8)
    c["axioms"] = [{"id": aid, "kind": "axiom", "label": aid, "formula": f} for aid, f in axioms]
    c["predicted_consequences"][0] = dict(c["predicted_consequences"][0], id="CONJ", statement=consequence)
    if symbols is not None:
        c["signature"]["symbols"] = symbols
    return c


ASSOC = forall(["x", "y", "z"], eq(mul(mul(var("x"), var("y")), var("z")), mul(var("x"), mul(var("y"), var("z")))))
COMM = forall(["x", "y"], eq(mul(var("x"), var("y")), mul(var("y"), var("x"))))


def members():
    return [(MUL, {"mul": tuple(m["structure"]["mul"])}, m["n"]) for m in H1["members"]]


def relabel(s, n, rng):
    perm = list(range(n))
    rng.shuffle(perm)
    inv = [0] * n
    for i, p in enumerate(perm):
        inv[p] = i
    return {"mul": tuple(perm[s["mul"][inv[a] * n + inv[b]]] for a in range(n) for b in range(n))}


# ---------------------------------------------------------------------------------------------- the interface
def test_problem_text_follows_the_interface():
    assert H.problem_text(SQ) == (
        "symbol mul 2\n"
        "axiom AX-ASSOC (forall (x y z) (= (mul (mul x y) z) (mul x (mul y z))))\n"
        "consequence CONJ-SQUARES-COMMUTE (forall (x y) (= (mul (mul x x) (mul y y)) (mul (mul y y) (mul x x))))\n")


def test_evaluator_on_the_calibration_set():
    for sig, s, n in members():
        assert H.holds(H.parse_formula(ASSOC), s, n)                      # every H1 member is associative
    assert H.is_countermodel(SQ, {"mul": (0, 0, 1, 1)}, 2)
    assert H.falsifying_assignment(SQ, {"mul": (0, 0, 1, 1)}, 2) == {"x": 0, "y": 1}
    assert not H.is_countermodel(SQ, {"mul": (0, 1, 1, 0)}, 2)             # the group of order 2 is not one


# ------------------------------------------------------------------------------- canonical form and fingerprints
def test_algebra_digests_are_invariant_under_relabelling_and_reproduce_the_fixture():
    rng = random.Random(7)
    for (sig, s, n), m in zip(members(), H1["members"]):
        assert H.algebra_digest(sig, s, n) == m["digest"]
        for _ in range(5):
            assert H.algebra_digest(sig, relabel(s, n, rng), n) == m["digest"]
    z2, z3 = {"mul": (0, 1, 1, 0)}, {"mul": (0, 1, 2, 1, 2, 0, 2, 0, 1)}
    assert len({H.algebra_digest(MUL, z2, 2), H.algebra_digest(MUL, z3, 3)} | {m["digest"] for m in H1["members"]}) \
        == len(H1["members"]) + 2


def test_holdout_fingerprint_ignores_order_names_and_carrier_labels():
    rng = random.Random(11)
    ms = members()
    shuffled = [(sig, relabel(s, n, rng), n) for sig, s, n in reversed(ms)]
    assert H.holdout_fingerprint(ms) == H.holdout_fingerprint(shuffled) == tuple(H1["fingerprint"])
    assert H.multiset_contains(H.holdout_fingerprint(ms), H.holdout_fingerprint(ms[:3]))
    assert not H.multiset_contains(H.holdout_fingerprint(ms[:3]), H.holdout_fingerprint(ms))
    assert not H.multiset_contains(H.holdout_fingerprint(ms[:2]), H.holdout_fingerprint(ms[:1] * 2))


# ------------------------------------------------------------------------------------------------ the ledger
def test_h2_holdout_is_used_once_and_recognized_as_a_subset_superset_or_relabelled_copy(tmp_path):
    ledger = H.AlgebraHoldoutLedger(str(tmp_path / "h2.jsonl"))
    ms = members()
    ledger.use("proposer-v1", ms[:4])
    ledger.use("proposer-v1", ms[:4])                                   # the same version may look again
    rng = random.Random(3)
    for other in (ms[:3], ms, [(sig, relabel(s, n, rng), n) for sig, s, n in ms[:4]]):
        with pytest.raises(HoldoutContaminationError):
            ledger.use("proposer-v2", other)
    ledger.use("proposer-v2", ms[4:])                                   # disjoint: a fresh holdout
    reopened = H.AlgebraHoldoutLedger(str(tmp_path / "h2.jsonl"))
    with pytest.raises(HoldoutContaminationError):
        reopened.use("proposer-v3", ms[:2])


# ------------------------------------------------------------------------------------------------------ L2
def test_l2_finds_a_size_4_countermodel_and_proves_nothing_for_a_theorem():
    res = H.level_l2(SQ)
    assert res["verdict"] == "WITNESS" and res["n"] == 4 and res["consumed"]["calls"] <= 20
    assert H.is_countermodel(SQ, {k: tuple(v) for k, v in res["structure"].items()}, 4)
    theorem = H.conjecture_of(candidate([("AX-ASSOC", ASSOC)], ASSOC), "CONJ")
    out = H.level_l2(theorem)
    assert out["verdict"] == "BUDGET_SPENT" and out["solver_unsat_at_size"] == 4


def test_l2_refuses_a_grounding_beyond_its_cap():
    big = forall([f"v{i}" for i in range(9)], eq(var("v0"), var("v0")))
    out = H.level_l2(H.conjecture_of(candidate([("AX-BIG", big)], COMM), "CONJ"))
    assert out["verdict"] == "UNAVAILABLE"


# ---------------------------------------------------------------------------------- scoring and regression
def test_scoring_weights_and_the_keep_floor():
    ds = [{"admitted": True, "true": True}] * 5 + [{"admitted": True, "true": False}] + [{"admitted": False,
                                                                                          "true": False}] * 3
    s = H.score(ds, min_keep=4)
    assert (s["score"], s["false_admitted"], s["true_kept"], s["meets_min_keep"]) == (-14, 1, 5, True)
    assert not H.score([{"admitted": False, "true": True}], min_keep=1)["meets_min_keep"]   # silence cannot win
    prev = H.score([{"admitted": True, "true": True}] * 2, min_keep=1)
    assert H.accept_version(H.score([{"admitted": True, "true": True}] * 3, 1), prev, [])
    assert not H.accept_version(H.score([{"admitted": True, "true": True}] * 3, 1), prev, ["CONJ-SQUARES-COMMUTE"])


def test_the_squares_commute_identity_fails_permanently_however_it_is_written():
    st = FIXTURE["predicted_consequences"][0]["statement"]
    renamed = json.loads(json.dumps(st).replace('"mul"', '"op"').replace('"x"', '"p"').replace('"y"', '"q"'))
    swapped = copy.deepcopy(st)
    swapped["forall"]["body"]["equals"].reverse()
    for f in (st, renamed, swapped):
        assert H.regression_failures([f]) == ["CONJ-SQUARES-COMMUTE"]
    assert H.regression_failures([ASSOC, COMM]) == []


def test_a_witness_goes_through_the_lean_countermodel_certificate_path(tmp_path):
    witness = {"n": 2, "structure": {"mul": [0, 0, 1, 1]}}
    text = H.certificate(FIXTURE, "CONJ-SQUARES-COMMUTE", witness, str(tmp_path / "Check.lean"),
                         candidate_module="UmsdLean.GeneratedPosthocSquareCandidate")
    assert "sorry" not in text and "Fin 2" in text and (tmp_path / "Check.lean").exists()


# ------------------------------------------------------------------------------------------ the C levels
@needs_advgen
def test_l1_refutes_squares_commute_at_size_2():
    res = H.level_l1(SQ, ADVGEN)
    assert res["verdict"] == "WITNESS" and res["n"] == 2 and H.is_countermodel(SQ, {"mul": tuple(res["structure"]["mul"])}, 2)


@needs_advgen
def test_l1_states_its_reach_for_groups():
    syms = [{"id": "mul", "kind": "function", "input_sorts": ["Carrier", "Carrier"], "output_sort": "Carrier"},
            {"id": "inv", "kind": "function", "input_sorts": ["Carrier"], "output_sort": "Carrier"},
            {"id": "e", "kind": "constant", "input_sorts": [], "output_sort": "Carrier"}]
    ident = forall(["x"], eq(mul({"constant": "e"}, var("x")), var("x")))
    inverse = forall(["x"], eq(mul({"apply": {"symbol": "inv", "arguments": [var("x")]}}, var("x")), {"constant": "e"}))
    conj = H.conjecture_of(candidate([("A", ASSOC), ("I", ident), ("V", inverse)], COMM, syms), "CONJ")
    res = H.level_l1(conj, ADVGEN)
    assert res["verdict"] == "EXHAUSTED" and res["n"] == 2 and res["stopped_before"] == 3


@needs_advgen
def test_search_and_load_bearing_antecedents():
    budgets = dict(H.BUDGETS, L3_restarts=40, L3_steps=200, L2_calls=2)
    conj = H.conjecture_of(candidate([("AX-ASSOC", ASSOC), ("AX-COMM", COMM)],
                                     FIXTURE["predicted_consequences"][0]["statement"]), "CONJ")
    res = H.search(conj, 990_001, ADVGEN, budgets)
    assert not res["refuted"] and [lv["level"] for lv in res["levels"]] == ["L1", "L2", "L3"]
    lb = {x["dropped"]: x["load_bearing"] for x in H.load_bearing(conj, 990_001, ADVGEN, budgets)}
    assert lb == {"AX-ASSOC": False, "AX-COMM": "candidate"}            # commutativity alone implies it
