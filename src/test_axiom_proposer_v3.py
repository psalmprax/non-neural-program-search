"""Proposer version 0.3 (src/umsd/axiom_proposer_v3.py) and the reader of the Equational Theories Project's laws."""
import os

import pytest

import etp_laws as E
import holdout_tiers as H
from umsd import axiom_proposer_v3 as V
from umsd.axiom_proposers import AxiomProposerError

Z2, LZ, RZ = (2, (0, 1, 1, 0)), (2, (0, 0, 1, 1)), (2, (0, 1, 0, 1))
ASSOC = E.parse_law("(x ◇ y) ◇ z = x ◇ (y ◇ z)")
needs = pytest.mark.skipif(not os.path.exists(H.DEFAULT_ADVGEN) and os.environ.get("HOLDOUT_REQUIRE_ADVGEN") != "1",
                           reason="src/adversary_gen/advgen is not built")
# level 2 stops on wall-clock time: at its usual 2 s, one false law (xxyx = xyxx, countermodel of size 4) survives on a busy machine
SMALL = dict(H.BUDGETS, L2_calls=1, L2_timeout_ms=60_000, L3_restarts=5, L3_steps=100)


def keys(formulas):
    return {E.key(H.parse_formula(f)) for f in formulas}


def test_laws_are_read_and_keyed_up_to_names_and_sides():
    assert ASSOC[1] == ("x", "y", "z") and ASSOC[2][1][2][1] == ("var", "z")
    assert E.key(E.parse_law("y ◇ z = z")) == E.key(E.parse_law("b = a ◇ b"))
    assert E.key(E.parse_law("x ◇ y = x")) != E.key(E.parse_law("x ◇ y = y"))
    assert E.key(E.dual(E.parse_law("x ◇ y = x"))) == E.key(E.parse_law("x ◇ y = y"))
    laws = [E.parse_law(t) for t in ("x ◇ y = x", "x ◇ y = y", "x = x ◇ x")]
    assert E.split(laws)[0] == E.split(laws)[1]
    for bad in ("x ◇ = y", "x ◇ y", "x = y)"):
        with pytest.raises((ValueError, IndexError)):
            E.parse_law(bad)


@needs
def test_version_3_drops_the_false_identity_that_version_1_admitted_and_keeps_the_true_ones():
    square = E.key(E.parse_law("(x ◇ x) ◇ (y ◇ y) = (y ◇ y) ◇ (x ◇ x)"))
    tables = [Z2, (3, (0, 1, 2, 1, 2, 0, 2, 0, 1))]
    v2 = keys(V.propose_v2(tables)["admitted"])
    out = V.propose_v3([("A", ASSOC)], tables, [990_001], budgets=SMALL)
    v3 = keys(out["admitted"])
    assert square in v2 and square not in v3 and E.key(ASSOC) in v3 and v3 < v2
    for f in map(H.parse_formula, out["admitted"]):              # exactly the laws of semigroups: words agree
        assert E.variables(f[2][1]) == E.variables(f[2][2])
    assert len(out["tables"]) > len(tables) and len(out["rounds"]) <= V.ROUNDS


def test_refuted_in_the_last_round_is_not_admitted_and_nothing_is_searched_twice():
    seen = []

    def search(conj, seeds, binary, budgets):
        seen.append(conj.consequence_id)
        for n, t in (LZ, RZ):
            if not H.holds(conj.consequence, {"mul": t}, n):
                return {"refuted": True, "status": "REFUTED", "witness": {"level": "L1", "n": n, "structure": {"mul": list(t)}}}
        return {"refuted": False, "status": "SURVIVED", "witness": None}
    out = V.propose_v3([("A", ASSOC)], [Z2, (1, (0,))], [1], rounds=1, search=search)
    for f in map(H.parse_formula, out["admitted"]):
        assert all(H.holds(f, {"mul": t}, n) for n, t in (LZ, RZ))
    seen.clear()
    V.propose_v3([("A", ASSOC)], [Z2, (1, (0,))], [1], search=search)
    assert len(seen) == len(set(seen))


def test_training_tables_must_be_models():
    with pytest.raises(AxiomProposerError):
        V.propose_v3([("A", ASSOC)], [Z2, (2, (1, 0, 0, 0))], [1])
