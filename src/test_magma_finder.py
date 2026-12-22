"""The finite-model finder (src/magma_finder.py, src/symsearch) against brute force."""
import itertools
import os
import random

import pytest

import etp_laws as E
import magma_finder as M

L = E.parse_law
ASSOC, COMM = L("(x ◇ y) ◇ z = x ◇ (y ◇ z)"), L("x ◇ y = y ◇ x")
IDEMPOTENT, CENTRAL = L("x = x ◇ x"), L("x = (y ◇ x) ◇ (x ◇ z)")
needs = pytest.mark.skipif(not os.path.exists(M.SYMSEARCH) and os.environ.get("MAGMA_REQUIRE_SYMSEARCH") != "1",
                           reason="src/symsearch/symsearch is not built")


def random_law(rng, ops=4):
    def t(k):
        if k == 0:
            return ("var", rng.choice("xyz"))
        a = rng.randrange(k)
        return ("app", "mul", (t(a), t(k - 1 - a)))
    k = rng.randint(1, ops)
    a = rng.choice([0, 0, rng.randrange(k + 1)])
    return E.law(t(a), t(k - a))


def tables(n):
    return itertools.product(range(n), repeat=n * n)


ALL3 = [(2, t) for t in tables(2)] + [(3, t) for t in tables(3)]


def brute(premises, conclusion, n, cycles=None):
    if cycles:
        s, at = {}, 0
        for c in cycles:
            s.update({at + i: at + (i + 1) % c for i in range(c)})
            at += c
    for m, t in ALL3:
        if m == n and (not cycles or all(t[s[a] * n + s[b]] == s[t[a * n + b]] for a in range(n) for b in range(n))):
            if all(M.holds(f, t, n) for f in premises) and (conclusion is None or not M.holds(conclusion, t, n)):
                return True
    return False


def test_sat_search_agrees_with_brute_force_with_and_without_symmetry_breaking():
    pytest.importorskip("z3")
    rng, seen = random.Random(5), set()
    for _ in range(25):
        p, c = [random_law(rng)], rng.choice([None, random_law(rng)])
        for n, sym in ((2, True), (3, True), (3, False)):
            r = M.sat_search(p, c, n, 10**9, symmetry=sym)
            assert (r["verdict"] == "FOUND") == brute(p, c, n) and r["verdict"] in ("FOUND", "NONE")
            seen.add(r["verdict"])
    assert seen == {"FOUND", "NONE"}


@needs
def test_symmetric_search_agrees_with_brute_force():
    rng, seen = random.Random(6), set()
    for _ in range(40):
        p, c = [random_law(rng)], rng.choice([None, random_law(rng)])
        for cycles in ((1, 1), (2,), (1, 1, 1), (1, 2), (3,)):
            n = sum(cycles)
            for seed in (0, 3):
                r = M.symmetric_search(p, c, cycles, 10**9, seed=seed)
                assert (r["verdict"] == "FOUND") == brute(p, c, n, cycles) and r["verdict"] in ("FOUND", "EXHAUSTED")
                seen.add((r["verdict"], cycles))
    assert len(seen) == 10


@needs
def test_the_two_searches_agree_at_size_4():
    pytest.importorskip("z3")
    rng, seen = random.Random(7), set()
    for _ in range(30):
        p, c = [random_law(rng)], random_law(rng)
        a, b = M.sat_search(p, c, 4, 10**9), M.symmetric_search(p, c, (1, 1, 1, 1), 30_000_000)
        if "LIMIT" not in (a["verdict"], b["verdict"]):
            assert (a["verdict"] == "FOUND") == (b["verdict"] == "FOUND")
            seen.add(a["verdict"])
    assert seen == {"FOUND", "NONE"}


def test_forced_permutations_hold_in_every_small_model():
    rng, hits = random.Random(8), 0
    for _ in range(300):
        f = random_law(rng)
        rows, cols = M.latin([f])
        if rows or cols:
            for n, t in ALL3[:16] + ALL3[16::37]:
                if M.holds(f, t, n):
                    hits += n > 1
                    assert not rows or all(len(set(t[a * n:(a + 1) * n])) == n for a in range(n))
                    assert not cols or all(len(set(t[a::n])) == n for a in range(n))
    assert hits > 20 and M.latin([ASSOC]) == (False, False) and M.latin([L("x = y ◇ (x ◇ z)")])[0]


@needs
def test_a_linear_model_has_the_cycles_the_docstring_says():
    p, a, b = 11, 3, 5
    table = [(a * x + b * y) % p for x in range(p) for y in range(p)]
    medial = L("(x ◇ y) ◇ (z ◇ w) = (x ◇ z) ◇ (y ◇ w)")
    assert M.holds(medial, table, p) and (1, p - 1) in M.cycle_types(p) and M.cycle_types(p)[0] in ((p,), (1, p - 1))
    r = M.symmetric_search([medial, IDEMPOTENT], COMM, (p,), 10**6)
    assert r["verdict"] == "FOUND" and len(r["table"]) == p * p


@needs
def test_find_is_told_no_size_and_answers_do_not_change():
    pytest.importorskip("z3")
    # idempotent central groupoid-like laws have models of square sizes only
    a = M.find([CENTRAL], None, max_size=9, sat_sizes=4)
    assert a["found"]["n"] == 4 and [t["n"] for t in a["tried"]] == [2, 3, 4]
    assert a == M.find([CENTRAL], None, max_size=9, sat_sizes=4)
    none = M.find([COMM], L("x ◇ y = y ◇ x"), max_size=4, sat_sizes=3, rounds=(1000,))
    assert none["found"] is None and any(t["how"] == "symmetric" for t in none["tried"])


def test_a_sealed_law_and_its_mirror_image_are_refused():
    f = L("x = y ◇ (x ◇ (y ◇ y))")
    sealed = frozenset({E.key(f)})
    for g in (f, E.dual(f), L("a = b ◇ (a ◇ (b ◇ b))")):
        with pytest.raises(M.FinderError):
            M.find([g], None, forbidden=sealed)


@needs
def test_bad_input_is_refused():
    with pytest.raises(M.FinderError):
        M.symmetric_search([COMM], None, (70,), 10)
    with pytest.raises(M.FinderError):
        M._checked([0, 0, 1, 1], [COMM], None, 2)


@pytest.mark.skipif(not os.environ.get("LEAN"), reason="set LEAN to a Lean 4 binary")
def test_the_lean_kernel_accepts_true_claims_and_refuses_false_ones():
    lean, n = os.environ["LEAN"], 26
    add = [(a + b) % n for a in range(n) for b in range(n)]
    assert M.certify([ASSOC], None, add, n, lean)[0] and M.certify([ASSOC, COMM], IDEMPOTENT, add, n, lean)[0]
    assert not M.certify([ASSOC], COMM, add, n, lean)[0]             # commutativity holds, so it is not broken
    add[5] = (add[5] + 1) % n
    assert not M.certify([ASSOC], None, add, n, lean)[0]
    assert not M.certify([L("x = x ◇ x")], None, [0], 1, lean)[0]    # one element is not a nontrivial model
