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
Z = lambda n: (MUL, {"mul": tuple((a + b) % n for a in range(n) for b in range(n))}, n)
SUB = lambda n: (MUL, {"mul": tuple((a - b) % n for a in range(n) for b in range(n))}, n)
FRESH = [Z(2), Z(3), Z(5), SUB(3), SUB(4)]


def test_an_algebra_is_used_once_by_anyone_and_in_any_disguise(tmp_path):
    path = str(tmp_path / "h2.jsonl")
    ledger, early = H.AlgebraHoldoutLedger(path), H.AlgebraHoldoutLedger(path)
    early.used()                                                        # a handle opened before the first use
    ledger.use("v1", FRESH[:4])
    rng = random.Random(3)
    flipped = lambda order: H.Signature(tuple((x, {"mul": 2, "e": 0}[x]) for x in order))
    pointed = {"mul": Z(4)[1]["mul"], "e": (0,)}
    refused = {
        "same set, same version": ("v1", FRESH[:4]), "same set": ("v2", FRESH[:4]), "subset": ("v2", FRESH[:2]),
        "subset, same version": ("v1", FRESH[:2]), "superset": ("v2", FRESH), "one shared member": ("v2", [FRESH[0], FRESH[4]]),
        "relabelled": ("v2", [(sig, relabel(s, n, rng), n) for sig, s, n in FRESH[:4]]),
        "a constant added": ("v2", [(flipped(["mul", "e"]), dict(Z(3)[1], e=(0,)), 3)])}
    for name, (version, ms) in refused.items():
        for handle in (ledger, early, H.AlgebraHoldoutLedger(path)):
            with pytest.raises(HoldoutContaminationError):
                handle.use(version, ms)
                pytest.fail(name)
    ledger.use("v2", [FRESH[4]])                                        # disjoint: fresh
    other = str(tmp_path / "order.jsonl")
    H.AlgebraHoldoutLedger(other).use("v1", [(flipped(["mul", "e"]), pointed, 4)])
    for ms in ([(flipped(["e", "mul"]), pointed, 4)], [Z(4)]):          # symbol order changed; the constant removed
        with pytest.raises(HoldoutContaminationError):
            H.AlgebraHoldoutLedger(other).use("v2", ms)


def test_the_ledger_refuses_empty_repeated_and_calibration_holdouts_and_records_the_outcome(tmp_path):
    ledger = H.AlgebraHoldoutLedger(str(tmp_path / "h2.jsonl"))
    point = lambda m: (H.Signature((("mul", 2), ("e", 0))), dict(m[1], e=(0,)), m[2])
    for bad in ([], [Z(2), Z(2)], [Z(3), point(Z(3))], members()[:1], [point(members()[0])]):
        with pytest.raises(H.HoldoutError):
            ledger.use("v1", bad)
    ledger.use("v1", [Z(3)])
    ledger.close("v1", passed=False, reason="score did not improve")
    assert len(ledger._open().get_burned_holdouts()) == 1
    with pytest.raises(H.HoldoutError):
        ledger.close("v1", passed=True)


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
T = {"admitted": True, "true": True, "basis": "decision_procedure"}
F = {"admitted": True, "true": False, "basis": "certified_witness"}


def test_scoring_weights_the_keep_floor_and_the_basis_of_a_truth_value():
    s = H.score([T] * 5 + [F] + [dict(F, admitted=False)] * 3, min_keep=4)
    assert (s["score"], s["false_admitted"], s["true_kept"], s["meets_min_keep"]) == (-14, 1, 5, True)
    assert not H.score([dict(T, admitted=False)], min_keep=1)["meets_min_keep"]            # silence cannot win
    unknown = H.score([{"admitted": True, "true": None}] * 50 + [T], min_keep=1)
    assert unknown["unknown_admitted"] == 50 and unknown["score"] == 1
    for bad in ({"admitted": "no", "true": None}, dict(T, true=1), {"admitted": True, "true": False}, dict(F, basis="uncertified"), dict(T, basis="certified_witness")):
        with pytest.raises(H.HoldoutError):
            H.score([bad], 0)
    prev = H.score([T] * 2, min_keep=1)
    assert H.accept_version(H.score([T] * 3, 1), prev, [])
    assert not H.accept_version(H.score([T] * 3, 1), prev, ["CONJ-SQUARES-COMMUTE"])
    assert not H.accept_version(H.score([T] * 2, 1), prev, [])                              # equal is not better
    assert not H.accept_version(H.score([T] * 3, 4), prev, [])                              # below the floor


def test_only_a_certified_witness_makes_a_conjecture_false():
    witness = {"n": 2, "structure": {"mul": [0, 0, 1, 1]}, "certified": False}
    assert H.refutation({"refuted": True, "witness": witness})["true"] is None
    assert H.refutation({"refuted": True, "witness": dict(witness, certified=True)}) == \
        {"true": False, "basis": "certified_witness"}
    assert H.certify(FIXTURE, "CONJ-SQUARES-COMMUTE", witness, lean="")["certified"] is False or H.shutil.which("lean")


def test_the_squares_commute_identity_fails_permanently_however_it_is_written():
    st = FIXTURE["predicted_consequences"][0]["statement"]
    renamed = json.loads(json.dumps(st).replace('"mul"', '"op"').replace('"x"', '"p"').replace('"y"', '"q"'))
    swapped = copy.deepcopy(st)
    swapped["forall"]["body"]["equals"].reverse()
    body = st["forall"]["body"]
    xx = mul(var("x"), var("x"))
    rewordings = [st, renamed, swapped, forall(["x"], forall(["y"], body)), forall(["x", "y", "z"], body),
                  {"not": {"not": st}}, forall(["x", "y"], {"and": [body, eq(var("x"), var("x"))]}),
                  {"implies": {"if": ASSOC, "then": st}}, forall(["x", "y"], eq(mul(xx, var("y")), mul(var("y"), xx)))]
    for f in rewordings:
        assert H.regression_failures([ASSOC, f]) == ["CONJ-SQUARES-COMMUTE"]
    assert H.regression_failures([ASSOC]) == []
    right_zero = forall(["x", "y"], eq(mul(var("x"), var("y")), var("y")))
    assert H.regression_failures([st], axioms=[ASSOC, right_zero]) == ["CONJ-SQUARES-COMMUTE"]
    assert H.regression_failures([st], axioms=[COMM]) == []             # true there: the fixture is no model of it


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
    assert res["status"] == "SURVIVED" and [lv["level"] for lv in res["levels"]] == ["L1", "L2", "L3"]
    assert res["reach"]["exhausted_to"] == 3 and res["reach"]["z3_unsat_sizes"] == [4] and res["reach"]["l3_models"] > 0
    lb = {x["dropped"]: x["load_bearing"] for x in H.load_bearing(conj, 990_001, ADVGEN, budgets)}
    assert lb == {"AX-ASSOC": "not shown", "AX-COMM": "candidate"}            # commutativity alone implies it


# ----------------------------------------------------------------------- unsound verdicts and lost results
def brute_force(conj, n):
    """The smallest-index countermodel of size n, by trying every structure."""
    import itertools
    sizes = [n ** a for _, a in conj.signature.symbols]
    for flat in itertools.product(range(n), repeat=sum(sizes)):
        s, k = {}, 0
        for (name, _), z in zip(conj.signature.symbols, sizes):
            s[name], k = flat[k:k + z], k + z
        if H.is_countermodel(conj, s, n):
            return s
    return None


def random_conjecture(rng, sig):
    def term(d):
        if d == 0 or rng.random() < 0.3:
            return ("var", rng.choice("xy"))
        name, a = rng.choice(sig.symbols)
        return ("const", name) if a == 0 else ("app", name, tuple(term(d - 1) for _ in range(a)))
    f = lambda: ("forall", ("x", "y"), ("eq", term(2), term(2)))
    return H.Conjecture("R", "C", sig, tuple((f"A{i}", f()) for i in range(rng.randint(1, 2))), f())


def test_l2_agrees_with_brute_force_at_sizes_2_and_3():
    rng, seen = random.Random(5), set()
    for sig, n in [(MUL, 2), (H.Signature((("f", 1), ("c", 0))), 3), (H.Signature((("f", 1), ("g", 1))), 3)] * 20:
        conj = random_conjecture(rng, sig)
        truth = brute_force(conj, n)
        res = H.level_l2(conj, H.BUDGETS, n)
        assert (res["verdict"] == "WITNESS") == (truth is not None), conj
        assert truth is not None or res["solver_unsat_at_size"] == n
        seen.add(truth is not None)
    assert seen == {True, False}


def test_a_solver_timeout_is_never_a_proof():
    out = H.level_l2(SQ, dict(H.BUDGETS, L2_timeout_ms=1, L2_calls=3), 4)
    assert out["verdict"] in ("BUDGET_SPENT", "WITNESS")
    if out["verdict"] == "BUDGET_SPENT":
        assert set(out["consumed"]["outcomes"]) == {"unknown"} and out["solver_unsat_at_size"] is None


def test_two_open_handles_see_each_others_uses(tmp_path):
    a, b = (H.AlgebraHoldoutLedger(str(tmp_path / "h2.jsonl")) for _ in range(2))
    a.use("v1", [Z(2)])
    b.use("v2", [Z(3)])
    for handle, member in ((a, Z(3)), (b, Z(2))):
        with pytest.raises(HoldoutContaminationError):
            handle.use("v3", [member])


def test_a_false_witness_is_refused():
    with pytest.raises(H.HoldoutError):                                 # falsifies the consequence, breaks the axiom
        H._accept_witness(SQ, {"level": "L2", "n": 2, "structure": {"mul": [1, 0, 1, 0]}})
    with pytest.raises(H.HoldoutError):
        H._accept_witness(SQ, {"level": "L1", "n": 2, "structure": {"mul": [0, 1, 1, 0]}, "assignment": {"x": 0, "y": 1}})
    with pytest.raises(H.HoldoutError):
        H._accept_witness(SQ, {"level": "L1", "n": 2, "structure": {"mul": [0, 0, 1, 1]}, "assignment": {"x": 0, "y": 0}})


def _stub(tmp_path, text):
    p = tmp_path / "stub"
    p.write_text("#!/bin/sh\n" + text)
    p.chmod(0o755)
    return str(p)


def test_a_missing_or_slow_generator_is_a_verdict_and_not_a_survival(tmp_path):
    budgets = dict(H.BUDGETS, L2_calls=1, L2_max_size=2, L3_seconds=1)
    res = H.search(SQ.without("AX-ASSOC"), 7, str(tmp_path / "absent"), budgets)
    assert res["levels"][0]["verdict"] == "UNAVAILABLE" and res["refuted"]         # Z3 still ran, from size 1
    theorem = H.conjecture_of(candidate([("A", ASSOC)], ASSOC), "CONJ")
    assert H.search(theorem, 7, str(tmp_path / "absent"), budgets)["status"] == "INCOMPLETE"
    out = H.level_l3(SQ, 7, _stub(tmp_path, "exec sleep 5\n"), budgets)
    assert out["verdict"] == "BUDGET_SPENT" and out["consumed"]["complete"] is False


def test_the_seed_reaches_the_generator_and_study_seeds_avoid_development(tmp_path):
    log = tmp_path / "args"
    stub = _stub(tmp_path, f'echo "$@" > {log}\necho \'{{"verdict":"BUDGET_SPENT","level":"L3","consumed":{{}}}}\'\n')
    H.level_l3(SQ, 4242, stub)
    assert "--seed 4242" in log.read_text() and "--restarts 10000" in log.read_text()
    a, b = H.study_seeds("STUDY-A", 5), H.study_seeds("STUDY-B", 5)
    assert len(set(a + b)) == 10 and not set(a + b) & set(H.DEVELOPMENT_SEEDS) and a == H.study_seeds("STUDY-A", 5)


def test_ablation_keeps_a_valid_candidate():
    from umsd.generative_schema import validate_candidate_document
    c = H.ablate(FIXTURE, "AX-ASSOC")
    validate_candidate_document(c)
    assert [a["id"] for a in c["axioms"]] == ["AX-TRIVIAL-X-EQ-X"]
    proved = json.loads(json.dumps(FIXTURE))
    proved["axioms"].append(dict(proved["axioms"][0], id="AX-B"))
    proved["predicted_consequences"][0].update(status="proved_theorem", uses_axioms=["AX-ASSOC", "AX-B"], proof={
        "system": "Lean", "artifact_ref": "x", "axiom_dependencies": ["AX-ASSOC", "AX-B"]})
    validate_candidate_document(proved)
    validate_candidate_document(H.ablate(proved, "AX-B"))
    for bad in (lambda: H.ablate(FIXTURE, "NO"), lambda: SQ.without("NO")):
        with pytest.raises(H.HoldoutError):
            bad()


@needs_advgen
def test_a_level_that_did_no_work_is_not_a_survival():
    conj = H.conjecture_of(candidate([("A", ASSOC)], ASSOC), "CONJ")
    small = dict(H.BUDGETS, L3_restarts=2, L3_steps=10, L2_calls=1)
    ok = H.search(conj, [990_001], ADVGEN, small)
    assert ok["status"] == "SURVIVED" and ok["development_seeds"] and ok["l3_seeds"] == [990_001]
    assert H.search(conj, [], ADVGEN, small)["status"] == "INCOMPLETE"
    for k in ("L3_restarts", "L2_calls"):
        assert H.search(conj, [990_001], ADVGEN, dict(small, **{k: 0}))["status"] == "INCOMPLETE"
    with pytest.raises(H.HoldoutError):
        H.search(conj, [1, 1], ADVGEN, small)


@needs_advgen
def test_size_3_is_searched_when_l1_stops_at_size_2():
    syms = [{"id": x, "kind": "function", "input_sorts": ["Carrier", "Carrier"], "output_sort": "Carrier"} for x in ("mul", "add")]
    add = lambda a, b: {"apply": {"symbol": "add", "arguments": [a, b]}}
    x, y = var("x"), var("y")
    conj = H.conjecture_of(candidate([("I", forall(["x"], eq(mul(x, x), x))), ("C", COMM),
                                      ("S", forall(["x", "y"], eq(mul(x, mul(x, y)), y))),
                                      ("D", forall(["x", "y"], eq(add(x, y), add(y, x))))],
                                     forall(["x", "y"], eq(x, y)), syms), "CONJ")
    res = H.search(conj, 990_001, ADVGEN, dict(H.BUDGETS, L3_restarts=1))
    assert res["refuted"] and res["witness"]["n"] == 3 and res["witness"]["level"] == "L2"


@needs_advgen
def test_schema_names_the_generator_cannot_take_are_renamed_and_mapped_back():
    text = json.dumps(FIXTURE).replace('"mul"', '"mul.op:1"').replace("AX-ASSOC", "AX.ASSOC")
    conj = H.conjecture_of(json.loads(text), "CONJ-SQUARES-COMMUTE")
    res = H.level_l1(conj, ADVGEN)
    assert res["verdict"] == "WITNESS" and set(res["structure"]) == {"mul.op:1"} and set(res["assignment"]) == {"x", "y"}
    wide = forall([f"v{i}" for i in range(9)], eq(var("v0"), var("v8")))
    out = H.level_l1(H.conjecture_of(candidate([("A", ASSOC)], wide), "CONJ"), ADVGEN)
    assert out["verdict"] == "UNAVAILABLE" and "refused" in out["reason"]


@pytest.mark.skipif(not os.environ.get("LEAN") and not H.shutil.which("lean"), reason="needs Lean 4")
def test_the_lean_kernel_certifies_a_witness_and_refuses_a_false_one():
    lean = os.environ.get("LEAN")
    good = H.certify(FIXTURE, "CONJ-SQUARES-COMMUTE", {"n": 2, "structure": {"mul": [0, 0, 1, 1]}}, lean)
    assert good["certified"], good
    bad = H.certify(FIXTURE, "CONJ-SQUARES-COMMUTE", {"n": 2, "structure": {"mul": [0, 1, 1, 0]}}, lean)
    assert not bad["certified"]
    dropped = H.ablate(FIXTURE, "AX-ASSOC")
    assert H.certify(dropped, "CONJ-SQUARES-COMMUTE", {"n": 2, "structure": {"mul": [0, 0, 1, 1]}}, lean)["certified"]
