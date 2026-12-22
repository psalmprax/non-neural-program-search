"""The skeleton canonical form v1.1 (src/skeleton_canon.py): worked examples, the parser, and the bit-stability gates
T-BS1 to T-BS10 of docs/umsd_skeleton_miner_v0.1.md (T-BS4 needs the independent Rust build; see the bottom)."""
import json
import os
import random
import re
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction

import pytest

import skeleton_canon as K

HERE = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(HERE, "fixtures", "umsd_skeleton_fixtures_001.json")


def enc(kind, n, body):
    return K.encode(kind, n, body)


def all_records():
    doc = json.load(open(FIXTURES))
    return doc["drawn"] + doc["planted"] + doc["control_bases"] + doc["kind_shuffled"] + doc["degree_shifted"]


RECORDS = all_records()


def canon(rec):
    return K.canonicalize(enc(rec["kind"], rec["n"], rec["body"]))


# ----------------------------------------------------------------------------------- worked examples (section 8)
@pytest.mark.parametrize("kind,n,body,expected,orbit,sigma,lam", [
    ("PI", 2, "2/1*x0^1|3/1*x1^1", "1/1*x0^1|2/3*x1^1", 2, [1, 0], "3/1"),
    ("PI", 2, "3/1*x0^1|2/1*x1^1", "1/1*x0^1|2/3*x1^1", 2, None, None),
    ("VF", 2, "E0:2/1*x0^1|-1/1*x0^1*x1^1;E1:-3/1*x1^1|1/1*x0^1*x1^1",
     "E0:1/1*x0^1|-1/2*x0^1*x1^1;E1:1/2*x0^1*x1^1|-3/2*x1^1", 2, None, None),
    ("PI", 1, "4/1*x0^2|-2/1", "1/1|-2/1*x0^2", 1, [0], "-2/1"),
    ("OT", 2, "0,0,1,1", "0,0,1,1", 1, None, None),
    ("PH", 2, "-1/1,0/1<=0/1;0/1,-1/1<=0/1;2/1,4/1<=8/1", "-1/1,0/1<=0/1;0/1,-1/1<=0/1;1/1,1/2<=2/1", 2, None, None),
    ("IF", 2, "2/1*x0^1|1/1*x1^2", "1/1*x0^1|1/2*x1^2", None, None, None),
])
def test_worked_examples(kind, n, body, expected, orbit, sigma, lam):
    data = enc(kind, n, body)
    c = K.canonical_of(K.parse(data))
    assert c.canonical == enc(kind, n, expected)
    if orbit is not None:
        assert c.orbit_size == orbit
    if sigma is not None:
        assert K.explain(data) == (sigma, lam)


def test_version_1_counterexample_is_one_orbit():
    assert K.canonicalize(enc("PI", 2, "3/1*x0^1|2/1*x1^1")) == K.canonicalize(enc("PI", 2, "2/1*x0^1|3/1*x1^1"))


@pytest.mark.parametrize("data", [
    b"SKEL2\x01\x01E0:1/1", b"SKEL1\x09\x01", b"SKEL1\x01\x00", b"SKEL1\x01\x09E0:",
    enc("VF", 2, "E0:1/1;E0:1/1"), enc("VF", 2, "E0:1/1*x2^1;E1:"), enc("PH", 2, "0/1,0/1<=1/1"),
    enc("OT", 2, "0,0,2,1"), enc("PI", 1, "1/0"), enc("PI", 1, "1/1*x0^1*x0^2"), enc("PI", 1, "01/1"),
    enc("PI", 1, "1/1 * x0^1"), enc("PI", 1, "-0/1"),
])
def test_invalid_inputs_are_refused(data):
    with pytest.raises(K.SkeletonInputError):
        K.parse(data)


def test_batch_mode_line():
    line = K.batch_line(enc("PI", 2, "2/1*x0^1|3/1*x1^1").hex())
    can, digest, orbit, sigma, lam = line.split("\t")
    assert bytes.fromhex(can) == enc("PI", 2, "1/1*x0^1|2/3*x1^1") and orbit == "2" and sigma == "1,0" and lam == "3/1"
    assert K.batch_line("zz").startswith("ERROR")


# ------------------------------------------------------------------------------------- relabelling (T-BS1/2/5)
def relabel(rec, rng, sigma=None, scale=Fraction(1)):
    """A random relabelling of a record: variables renamed by sigma, terms and rows reordered, scaled."""
    sys_ = K.parse(enc(rec["kind"], rec["n"], rec["body"]))
    n = sys_.n
    s = list(sigma) if sigma is not None else rng.sample(range(n), n)

    def poly(items):
        terms = [K.term_str(K._rename(m, s), c * scale) for m, c in items]
        rng.shuffle(terms)
        return "|".join(terms)

    if sys_.kind == K.VF:
        parts = [None] * n
        for i, eq in enumerate(sys_.data):
            parts[s[i]] = f"E{s[i]}:" + poly(eq)
        rng.shuffle(parts)
        return enc("VF", n, ";".join(parts))
    if sys_.kind == K.PI:
        return enc("PI", n, poly(sys_.data[0]))
    if sys_.kind == K.IF:
        gens = [poly(g) for g in sys_.data]
        rng.shuffle(gens)
        return enc("IF", n, ";".join(gens))
    if sys_.kind == K.PH:
        rows = []
        for a, b in sys_.data:
            na = [None] * n
            for i, v in enumerate(a):
                na[s[i]] = v
            rows.append(",".join(K.fmt(v * scale) for v in na) + "<=" + K.fmt(b * scale))
        rng.shuffle(rows)
        return enc("PH", n, ";".join(rows))
    table = [[0] * n for _ in range(n)]
    for a in range(n):
        for b in range(n):
            table[s[a]][s[b]] = s[sys_.data[a][b]]
    return enc("OT", n, ",".join(str(v) for row in table for v in row))


@pytest.mark.parametrize("rec", RECORDS, ids=[r["id"] for r in RECORDS])
def test_tbs1_ten_random_relabellings(rec):
    rng = random.Random(zlib.crc32(rec["id"].encode()))
    base = canon(rec)
    for _ in range(10):
        scale = Fraction(rng.choice([1, 2, 3, 5]), rng.choice([1, 2, 7])) * (1 if rec["kind"] == "PH" else rng.choice([1, -1]))
        assert K.canonicalize(relabel(rec, rng, scale=scale)) == base


@pytest.mark.parametrize("rec", RECORDS, ids=[r["id"] for r in RECORDS])
def test_tbs2_reversed_variables(rec):
    rng = random.Random(0)
    assert K.canonicalize(relabel(rec, rng, sigma=list(reversed(range(rec["n"]))))) == canon(rec)


@pytest.mark.parametrize("rec", [r for r in RECORDS if r["kind"] in ("VF", "PH")], ids=lambda r: r["id"])
def test_tbs5_scale(rec):
    rng = random.Random(1)
    base = canon(rec)
    for k in (Fraction(2), Fraction(3, 7)):
        assert K.canonicalize(relabel(rec, rng, sigma=list(range(rec["n"])), scale=k)) == base
    flipped = K.canonicalize(relabel(rec, rng, sigma=list(range(rec["n"])), scale=Fraction(-5)))
    if rec["kind"] == "VF":
        assert flipped == base
    else:
        assert flipped != base                      # a negative scale turns every halfspace round
        rows = K.parse(enc("PH", rec["n"], rec["body"])).data      # and a different positive scale on each row
        per_row = ";".join(",".join(K.fmt(v * k) for v in a) + "<=" + K.fmt(b * k)
                           for (a, b), k in zip(rows, [Fraction(2), Fraction(3, 7)] * len(rows)))
        assert K.canonicalize(enc("PH", rec["n"], per_row)) == base


# ----------------------------------------------------------------------------------------------------- T-BS3
def test_tbs3_hash_seeds_in_separate_processes():
    code = ("import json,sys; sys.path.insert(0, %r); import skeleton_canon as K;"
            "doc=json.load(open(%r)); rs=doc['drawn']+doc['planted']+doc['control_bases']+doc['kind_shuffled']"
            "+doc['degree_shifted'];"
            "print(''.join(K.canonical_sha(K.encode(r['kind'],r['n'],r['body'])).hex() for r in rs))") % (HERE, FIXTURES)
    outs = set()
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        outs.add(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, check=True).stdout)
    assert len(outs) == 1


# ----------------------------------------------------------------------------------------------------- T-BS6
@pytest.mark.parametrize("rec", [r for r in RECORDS if r["kind"] == "VF" and r["body"].count("/") >= 2],
                         ids=lambda r: r["id"])
def test_tbs6_coupling_ratio_changes_the_form(rec):
    sys_ = K.parse(enc("VF", rec["n"], rec["body"]))
    eqs = [dict(e) for e in sys_.data]
    i = next(k for k, e in enumerate(eqs) if e)
    m = sorted(eqs[i], key=lambda t: K.mono_key(t).encode())[-1]
    eqs[i][m] *= 2                                   # one coupling doubled, the rest unchanged
    other = enc("VF", rec["n"], ";".join(f"E{k}:" + K.poly_str(e) for k, e in enumerate(eqs)))
    if sum(len(e) for e in eqs) > 1:
        assert K.canonicalize(other) != canon(rec)


# ----------------------------------------------------------------------------------------------------- T-BS7
def test_tbs7_kinds_never_collide():
    body = "1/1*x0^1|2/1*x1^1"
    pi, fam = K.canonical_of(K.parse(enc("PI", 2, body))), K.canonical_of(K.parse(enc("IF", 2, body)))
    assert pi.body == fam.body and pi.canonical != fam.canonical and pi.sha256 != fam.sha256


# ----------------------------------------------------------------------------------------------------- T-BS8
@pytest.mark.parametrize("rec", RECORDS, ids=[r["id"] for r in RECORDS])
def test_tbs8_idempotent(rec):
    once = canon(rec)
    assert K.canonicalize(once) == once


# ----------------------------------------------------------------------------------------------------- T-BS9
_FACTOR = re.compile(r"x(\d+)\^")


def _text_relabel(kind, n, body, sigma):
    """Rename the variables of an input by editing its text (sigma[i] = new index of variable i), without any of the
    reference's own renaming code: the oracle of section 9 must be able to catch a mistake there."""
    sub = lambda text: _FACTOR.sub(lambda m: f"x{sigma[int(m.group(1))]}^", text)
    if kind == "VF":
        eqs = []
        for part in body.split(";"):
            label, rhs = part.split(":", 1)
            eqs.append(f"E{sigma[int(label[1:])]}:" + sub(rhs))
        return ";".join(eqs)
    if kind in ("PI", "IF"):
        return sub(body)
    if kind == "PH":
        rows = []
        for row in (body.split(";") if body else []):
            a, b = row.split("<=")
            a = a.split(",")
            new = [None] * n
            for i, v in enumerate(a):
                new[sigma[i]] = v
            rows.append(",".join(new) + "<=" + b)
        return ";".join(rows)
    t = [int(v) for v in body.split(",")]
    new = [0] * (n * n)
    for a in range(n):
        for b in range(n):
            new[sigma[a] * n + sigma[b]] = sigma[t[a * n + b]]
    return ",".join(map(str, new))


def _orbit_by_transpositions(kind, n, body):
    """Section 9: apply the adjacent transpositions to the input, repeatedly, until no new body appears; the body of
    each relabelled input is taken at the identity, so the reference's permutation code is not used."""
    ident = tuple(range(n))
    body_of = lambda text: K.body_and_lambda(K.parse(enc(kind, n, text)), ident)[0]
    seen = {body_of(body): body}
    frontier = [body]
    while frontier:
        nxt = []
        for text in frontier:
            for i in range(n - 1):
                swap = list(ident)
                swap[i], swap[i + 1] = swap[i + 1], swap[i]
                moved = _text_relabel(kind, n, text, swap)
                key = body_of(moved)
                if key not in seen:
                    seen[key] = moved
                    nxt.append(moved)
        frontier = nxt
    return set(seen)


def _random_system(rng, kind, n):
    monos = [tuple(rng.randrange(3) for _ in range(n)) for _ in range(6)]
    coefs = [Fraction(rng.choice([-3, -2, -1, 1, 2, 3]), rng.choice([1, 1, 2, 3])) for _ in monos]
    if kind == "VF":
        parts = []
        for i in range(n):
            k = rng.randrange(0, 4)
            terms = {monos[(i + j) % 6]: coefs[(i + j) % 6] for j in range(k)}
            parts.append(f"E{i}:" + K.poly_str(terms))
        return enc("VF", n, ";".join(parts))
    if kind == "IF":
        return enc("IF", n, ";".join(K.poly_str({monos[j]: coefs[j], monos[j + 1]: coefs[j + 1]}) for j in range(0, 4, 2)))
    if kind == "PH":
        rows = []
        for _ in range(rng.randrange(1, 5)):
            a = [Fraction(rng.choice([-2, -1, 0, 1, 2])) for _ in range(n)]
            if all(v == 0 for v in a):
                a[0] = Fraction(1)
            rows.append(",".join(K.fmt(v) for v in a) + "<=" + K.fmt(Fraction(rng.randrange(-2, 5))))
        return enc("PH", n, ";".join(rows))
    return enc("OT", n, ",".join(str(rng.randrange(n)) for _ in range(n * n)))


@pytest.mark.parametrize("kind", ["VF", "IF", "PH", "OT"])
def test_tbs9_orbit_completeness_small_n(kind):
    rng = random.Random({"VF": 1, "IF": 2, "PH": 3, "OT": 4}[kind])
    for _ in range(60):
        n = rng.randrange(1, 5)
        data = _random_system(rng, kind, n)
        sys_ = K.parse(data)
        orbit = _orbit_by_transpositions(kind, n, data[7:].decode())
        c = K.canonical_of(sys_)
        assert c.body == min(orbit, key=lambda b: b.encode()) and c.orbit_size == len(orbit)
        assert K.apply(sys_, c.sigma, c.lam) == c.body       # reachability through explain


@pytest.mark.parametrize("rec", [r for r in RECORDS if r["n"] <= 4], ids=lambda r: r["id"])
def test_tbs9_every_fixture(rec):
    sys_ = K.parse(enc(rec["kind"], rec["n"], rec["body"]))
    orbit = _orbit_by_transpositions(rec["kind"], rec["n"], rec["body"])
    c = K.canonical_of(sys_)
    assert c.body == min(orbit, key=lambda b: b.encode()) and c.orbit_size == len(orbit)
    assert K.apply(sys_, c.sigma, c.lam) == c.body


# ---------------------------------------------------------------------------------------------------- T-BS10
def test_tbs10_threads():
    serial = [canon(r) for r in RECORDS]
    with ThreadPoolExecutor(max_workers=8) as pool:
        parallel = list(pool.map(canon, RECORDS))
    assert parallel == serial


# ----------------------------------------------------------------------------------------------------- T-BS4
RUST = os.environ.get("SKELETON_CANON_RUST")


@pytest.mark.skipif(not RUST and os.environ.get("SKELETON_REQUIRE_RUST") != "1",
                    reason="T-BS4 runs where SKELETON_CANON_RUST names the axiom-gtc build (the umsd-skeleton CI job)")
def test_tbs4_independent_rust_implementation_agrees_on_every_fixture():
    assert RUST, "SKELETON_REQUIRE_RUST=1 but SKELETON_CANON_RUST is unset"
    lines = [enc(r["kind"], r["n"], r["body"]).hex() for r in RECORDS]
    out = subprocess.run([RUST], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True).stdout
    theirs = out.strip("\n").split("\n")
    ours = [K.batch_line(line) for line in lines]
    assert len(theirs) == len(ours)
    diverging = [(r["id"], a, b) for r, a, b in zip(RECORDS, ours, theirs) if a != b]
    assert diverging == []


# ---- the permanent divergence set (section 11) ----

DIVERGENCES = os.path.join(HERE, "fixtures", "umsd_skeleton_divergences_v1.json")


def _token(line):
    return "ERROR" if line.startswith("ERROR") else line


def _batch(cmd, lines):
    out = subprocess.run(cmd, input="".join(x + "\n" for x in lines), capture_output=True, text=True, check=True).stdout
    return out.split("\n")[:-1]


def test_divergence_set_holds_for_the_reference():
    entries = json.load(open(DIVERGENCES))["entries"]
    assert entries, "the divergence set is never empty once a divergence has been found"
    lines = [e["input_line"] for e in entries]
    got = _batch([sys.executable, os.path.join(HERE, "skeleton_canon.py"), "--batch"], lines)
    assert len(got) == len(lines)                      # one output line per input line, blank ones included
    for e, g in zip(entries, got):
        assert _token(g) == e["expected_after_repair"], e["id"]


@pytest.mark.skipif(not RUST and os.environ.get("SKELETON_REQUIRE_RUST") != "1", reason="no Rust build given (SKELETON_CANON_RUST)")
def test_divergence_set_holds_for_the_rust_build():
    entries = json.load(open(DIVERGENCES))["entries"]
    got = _batch([RUST], [e["input_line"] for e in entries])
    assert [_token(g) for g in got] == [e["expected_after_repair"] for e in entries]


def test_batch_mode_keeps_one_output_line_per_input_line():
    good = K.encode("PI", 1, "1/1*x0^1").hex()
    got = _batch([sys.executable, os.path.join(HERE, "skeleton_canon.py"), "--batch"], ["", good, good.upper(), good + " "])
    assert [_token(g) for g in got] == ["ERROR", K.batch_line(good), "ERROR", "ERROR"]
