"""The Phase 0 skeleton miner (src/skeleton_mine.py) and its store (src/skeleton_store.py) on small hand-made systems."""
import json
import os

import pytest

import skeleton_canon as K
import skeleton_mine as M
import skeleton_store as S

D0 = ["0"] * 7
L = ["1", "0", "0", "0", "0", "0", "0"]
LT = ["1", "0", "-1", "0", "0", "0", "0"]


def vf(rid, n, body, field, source, dims=None, cdims=None, results=None):
    return {"id": rid, "kind": "VF", "n": n, "body": body, "field": field, "source": source, "stratum": "TEST",
            "dims": dims, "cdims": cdims, "results": results or {}}


OSC = "E0:1/1*x1^1;E1:-4/1*x0^1|-1/2*x1^1"
OSC_CDIMS = [{"x1^1": ["0", "0", "0", "0", "0", "0", "0"]},
             {"x0^1": ["0", "0", "-2", "0", "0", "0", "0"], "x1^1": ["0", "0", "-1", "0", "0", "0", "0"]}]


def test_envelope_passes_homogeneous_and_fails_shuffled_dimensions():
    ok = vf("a", 2, OSC, "physics", "s", dims=[L, LT], cdims=OSC_CDIMS)
    shuffled = dict(ok, dims=[LT, L])
    assert M.envelope(ok, K.parse(M.record_bytes(ok))) == "PASS"
    assert M.envelope(shuffled, K.parse(M.record_bytes(shuffled))) == "FAIL"
    assert M.envelope(vf("b", 2, OSC, "physics", "s"), K.parse(M.record_bytes(ok))) == "UNDECLARED"


def test_redundant_row_is_removed_and_the_rule_is_order_free():
    rows = "-1/1,0/1,0/1<=0/1;0/1,-1/1,0/1<=0/1;0/1,0/1,-1/1<=0/1;1/1,0/1,1/1<=2/1;-1/1,0/1,-1/1<=-2/1;0/1,1/1,1/1<=3/1;0/1,-1/1,-1/1<=-3/1"
    sys_ = K.parse(K.encode("PH", 3, rows))
    reduced, removed, ops, ok = M.irredundant(sys_)
    assert ok and len(removed) == 1 and removed[0][0] == (0, -1, 0)      # B >= 0 follows from A >= 0 and the totals
    shuffled = ";".join(reversed(rows.split(";")))
    again, _, _, _ = M.irredundant(K.parse(K.encode("PH", 3, shuffled)))
    assert K.canonical_of(again).canonical == K.canonical_of(reduced).canonical


def test_duplicate_rows_collapse():
    sys_ = K.parse(K.encode("PH", 1, "1/1<=1/1;2/1<=2/1;-1/1<=0/1"))
    reduced, removed, _, ok = M.irredundant(sys_)
    assert ok and len(reduced.data) == 2


def test_trivial_systems_are_quarantined():
    out, _, _ = M.ingest(vf("t", 1, "E0:1/1*x0^1", "physics", "s"))
    assert out["status"] == "TRIVIAL_NODES"
    sym = vf("u", 2, "E0:1/1*x0^1|-1/1*x0^1*x1^1;E1:1/1*x1^1|-1/1*x0^1*x1^1", "ecology", "s")
    out, _, _ = M.ingest(sym)
    assert out["status"] == "TRIVIAL_SYMMETRY"


def test_budget_and_parse_quarantines():
    out, _, _ = M.ingest({"id": "big", "kind": "OT", "n": 9, "body": ",".join("0" * 81), "field": "f", "source": "s"})
    assert out["status"] == "BUDGET_N"
    out, _, _ = M.ingest(vf("bad", 2, "E0:1/1*x5^1;E1:", "f", "s"))
    assert out["status"] == "PARSE"


SN = "E0:-1/1|1/1*x0^2"


def test_cluster_gates_and_transfers():
    eq = {"equilibria": [["1"], ["-1"]]}
    pool = [vf("p1", 1, SN, "physics", "src1", results=eq), vf("p2", 1, SN, "chemistry", "src2"),
            vf("p3", 1, SN, "neuroscience", "src3")]
    res = M.mine(pool)
    (c,) = [c for c in res["clusters"] if "members" in c]
    assert c["status"] == "LIFTED" and c["diversity"] == 3 and c["support"] == 3 and c["lift"]["transfers_checked"] == 4   # 2 equilibria x 2 other members
    same_source = [dict(r, source="one") for r in pool]
    (c,) = [c for c in M.mine(same_source)["clusters"] if "members" in c]
    assert c["status"] == "SINGLE_SOURCE"
    two_fields = [dict(pool[0]), dict(pool[1]), dict(pool[2], field="physics")]
    (c,) = [c for c in M.mine(two_fields)["clusters"] if "members" in c]
    assert c["status"] == "LOW_DIVERSITY"


def test_a_false_declared_result_rejects_the_cluster():
    wrong = {"equilibria": [["2"]]}
    pool = [vf("p1", 1, SN, "physics", "src1", results=wrong), vf("p2", 1, SN, "chemistry", "src2"),
            vf("p3", 1, SN, "neuroscience", "src3")]
    (c,) = [c for c in M.mine(pool)["clusters"] if "members" in c]
    assert c["status"] == "TRANSFER_FAIL"


def test_invariant_transfers_through_a_permutation():
    sir = "E0:-3/10*x0^1*x1^1;E1:3/10*x0^1*x1^1|-1/10*x1^1;E2:1/10*x1^1"
    # the same system with S and R swapped in the listing (R is x0, I is x1, S is x2)
    sir_swapped = "E0:1/10*x1^1;E1:3/10*x1^1*x2^1|-1/10*x1^1;E2:-3/10*x1^1*x2^1"
    inv = {"invariants": ["1/1*x0^1|1/1*x1^1|1/1*x2^1"], "equilibria": [["1", "0", "0"]]}
    pool = [vf("a", 3, sir, "epidemiology", "s1", results=inv), vf("b", 3, sir_swapped, "chemistry", "s2"),
            vf("c", 3, sir, "social", "s3")]
    (c,) = [c for c in M.mine(pool)["clusters"] if "members" in c]
    assert c["status"] == "LIFTED"


def test_store_chain_detects_tampering(tmp_path):
    path = str(tmp_path / "store.jsonl")
    st = S.SkeletonStore(path)
    st.append({"event": "a", "x": 1})
    st.append({"event": "b", "x": 2})
    assert S.verify(path) and len(S.read(path)) == 2
    lines = open(path).read().splitlines()
    lines[0] = lines[0].replace('"x":1', '"x":3')
    open(path, "w").write("\n".join(lines) + "\n")
    with pytest.raises(S.StoreIntegrityError):
        S.verify(path)


def test_null_model_is_deterministic_and_matched():
    doc = json.load(open(os.path.join(os.path.dirname(__file__), "fixtures", "umsd_skeleton_fixtures_001.json")))
    drawn = [r for r in doc["drawn"] if r["stratum"] == "CAT"]
    a, b = M.null_model(drawn), M.null_model(drawn)
    assert a == b and len(a) == 10 * len(drawn)
    kinds = {r["id"]: r["kind"] for r in drawn}
    assert all(x["kind"] == kinds[x["id"][5:].rsplit("-", 1)[0]] for x in a)
    assert all(K.parse(K.encode(x["kind"], x["n"], x["body"])) for x in a)


# ---- replay in both directions (miner specification, section 6) ----

def _records():
    doc = json.load(open(os.path.join(os.path.dirname(__file__), "fixtures", "umsd_skeleton_fixtures_001.json")))
    return doc["drawn"] + doc["planted"] + doc["control_bases"]


def test_every_fixture_is_rebuilt_from_its_canonical_form():
    for rec in _records():
        sys_ = K.parse(M.record_bytes(rec))
        if sys_.kind == K.PH:
            sys_ = M.irredundant(sys_)[0]
        can = K.canonical_of(sys_)
        assert M._same_member(M.rebuild(can), sys_), rec["id"]


def test_rebuild_notices_a_wrong_scale_or_a_lost_row():
    import dataclasses
    from fractions import Fraction
    vf = K.parse(K.encode("VF", 2, OSC))
    can = K.canonical_of(vf)
    assert not M._same_member(M.rebuild(dataclasses.replace(can, lam=can.lam * 2)), vf)
    ph = K.parse(K.encode("PH", 2, "-1/1,0/1<=0/1;0/1,-1/1<=0/1;1/1,2/1<=4/1"))
    can = K.canonical_of(ph)
    body = can.canonical[7:].decode().split(";")
    short = dataclasses.replace(can, canonical=K.encode("PH", 2, ";".join(body[:-1])))
    assert not M._same_member(M.rebuild(short), ph)


def test_a_fault_shared_by_canonicalization_and_forward_replay_is_caught_by_the_rebuild(monkeypatch):
    real = K.body_and_lambda

    def drops_last_row(sys_, s):
        body, lam = real(sys_, s)
        if sys_.kind == K.PH and ";" in body:
            body = body.rsplit(";", 1)[0]
        return body, lam
    rows = "-1/1,0/1<=0/1;0/1,-1/1<=0/1;1/1,0/1<=2/1;1/1,2/1<=4/1"
    pool = [{"id": f"p{i}", "kind": "PH", "n": 2, "body": rows, "field": f, "source": f"s{i}"}
            for i, f in enumerate(["economics", "ecology", "electronics"])]
    monkeypatch.setattr(K, "body_and_lambda", drops_last_row)
    (c,) = [c for c in M.mine(pool)["clusters"] if "members" in c]
    assert c["status"] == "REPLAY_FAIL"


@pytest.mark.parametrize("kind", ["PH", "IF"])
def test_replay_catches_a_canonicalizer_that_merges_different_systems(monkeypatch, kind):
    """The replay must not rest on the canonicalizer's own body code: plant a fault that loses data and mine three
    genuinely different systems."""
    import re
    real = K.body_and_lambda

    def lossy(sys_, s):
        body, lam = real(sys_, s)
        if sys_.kind == K.PH:
            body = re.sub(r"<=[^;]*", "<=1/1", body)
        elif sys_.kind == K.IF:
            body = re.sub(r"-?\d+/\d+", "1/1", body)
        return body, lam
    bodies = {"PH": [f"-1/1,0/1<=0/1;0/1,-1/1<=0/1;1/1,2/1<={b}/1" for b in (3, 4, 5)],
              "IF": [f"1/1*x0^1|{c}/1*x1^2|3/1*x1^1" for c in (2, 5, 7)]}[kind]
    pool = [{"id": f"p{i}", "kind": kind, "n": 2, "body": b, "field": f"f{i}", "source": f"s{i}"}
            for i, b in enumerate(bodies)]
    assert not [c for c in M.mine(pool)["clusters"] if "members" in c]
    monkeypatch.setattr(K, "body_and_lambda", lossy)
    assert all(c["status"] == "REPLAY_FAIL" for c in M.mine(pool)["clusters"] if "members" in c)
    assert [c for c in M.mine(pool)["clusters"] if "members" in c]


def test_rebuild_of_tables_uses_the_inverse_permutation():
    table = "1,2,0,0,0,1,2,1,1"
    sys_ = K.parse(K.encode("OT", 3, table))
    for s in [(1, 2, 0), (2, 0, 1)]:
        body, _ = K.body_and_lambda(sys_, s)
        can = K.Canonical(K.encode("OT", 3, body), s, K.Fraction(1), 6)
        assert M._same_member(M.rebuild(can), sys_)
