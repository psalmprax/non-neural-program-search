"""Checks for the string engine's hooks (sx.c, sx.py, nnps/strings.py): with no hook set the search is study 30's,
and each hook does what it says."""
import json
import os
import shutil
import subprocess
import tempfile

import pytest

import bustle
import run30
import sx
from nnps.strings import synthesize_strings

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def _show(E, r, consts):
    return run30.show(run30.lit(r["prog"], consts)) if r["found"] else None


def test_defaults_are_study30():
    """the stored development runs of study 30 (plain search) are found again, program for program"""
    f = os.path.join(RES, "results30_dev_plain_a_1.json")
    if not os.path.exists(os.path.join(run30.CACHE, "tasks30_dev.json")) or not os.path.exists(f):
        pytest.skip("study 30 development files not here")
    rows = {x["name"]: x for x in json.load(open(f))["rows"]}
    E = sx.Engine()
    n = 0
    for i, t in enumerate(run30.load_set("dev")):
        x = rows.get(t.get("name", str(i)))
        if not x or not x.get("found") or x["cpu"] > 1.5:
            continue
        c = bustle.constants(t["train_in"], t["train_out"])
        r = E.search(t["train_in"], t["train_out"], c, time_limit=10.0, maxb=64)
        assert _show(E, r, c) == x["program"], (i, x["program"])
        n += 1
    assert n >= 5


def test_op_weights():
    ex = [(["ab", "cd"], "abcd"), (["x", "yz"], "xyz"), (["hello", " w"], "hello w")]
    r = synthesize_strings(ex, time_limit=2.0)
    assert r and "Concatenate" in r["text"]
    r2 = synthesize_strings(ex, time_limit=2.0, op_weights={"Concatenate": 0})
    assert r2 is None or "Concatenate" not in r2["text"]
    r3 = synthesize_strings(ex, time_limit=2.0, op_weights={"Concatenate": 3})
    assert r3 and r3["weight"] == r["weight"] + 2


def test_constants():
    ex = [(["abcdefghij"], "abcdefg"), (["0123456789xyz"], "0123456"), (["ABCDEFGHI"], "ABCDEFG")]
    r = synthesize_strings(ex, time_limit=3.0)
    r2 = synthesize_strings(ex, time_limit=3.0, constants=[(7, 1)])
    assert r2 and r2["text"] == "Left(in1, 7)" and r2["weight"] == 3
    assert r is None or r["weight"] > 3


def test_seeds():
    ex = [(["ab-cdef"], "CDE"), (["x-yzwv"], "YZW"), (["long-tail"], "TAI")]
    seed = ("Mid", [("in", 0), ("Add", [("Find", [("lit", "-"), ("in", 0)]), ("lit", 1)]), ("lit", 3)])
    r = synthesize_strings(ex, time_limit=2.0, seeds=[(seed, 1)])
    assert r and r["text"].startswith("Upper(Mid(") and r["weight"] == 2
    assert r["run"](["qq-rstu"]) == "RST"


def test_max_len():
    a, b = "a" * 70, "b" * 80
    ex = [([a], a + a), ([b], b + b), (["c" * 60], "c" * 120)]
    assert synthesize_strings(ex, time_limit=1.0) is None           # 140-160 characters: past BUSTLE's filter
    r = synthesize_strings(ex, time_limit=1.0, max_len=300)
    assert r and r["text"] == "Concatenate(in1, in1)"
    assert bustle.MAX_STR == 100                                     # restored


def test_unify():
    ex = [(["abcd"], "ABCD"), (["xyz"], "xyz"), (["hello"], "HELLO"), (["ab"], "ab"), (["q"], "q"), (["tests"], "TESTS")]
    E = sx.Engine()
    c = bustle.constants([i for i, _ in ex], [o for _, o in ex])
    r = E.search([i for i, _ in ex], [o for _, o in ex], c, max_exec=20000, maxb=64)
    assert not r["found"]
    u = E.unify()
    assert u is not None
    w, ci, ai, bi = u
    tree = (18, [E.program(i, None, len(c)) for i in (ci, ai, bi)])
    tree = run30.lit(tree, c)
    assert all(run30.ev(tree, i) == o for i, o in ex), run30.show(tree)


def test_occam():
    path = os.path.join(run30.CACHE, "scorer30_32.txt")
    if not os.path.exists(path):
        pytest.skip("no study 30 scorer here")
    ex = [(["Hello", "hello"], "yes"), (["abc", "ABD"], "no"), (["Same", "SAME"], "yes"), (["x", "y"], "no")]
    r = synthesize_strings(ex, time_limit=5.0, scorer=path, occam=True)
    assert r is not None
    ws = [f["weight"] for f in r["fits_found"]]
    assert r["weight"] == min(ws)


def test_same_search_in_webassembly():
    """sx.c built for WebAssembly (32-bit pointers, no C library, run by node) does the same search as the native
    build: same counts, same program, with and without the hooks"""
    if not (shutil.which("clang") and shutil.which("node") and shutil.which("wasm-ld")):
        pytest.skip("no clang, wasm-ld or node")
    here = os.path.dirname(os.path.abspath(__file__))
    d = tempfile.mkdtemp()
    wasm = os.path.join(d, "sx.wasm")
    subprocess.check_call(["clang", "--target=wasm32", "-O2", "-nostdlib", "-DSX_FREESTANDING", "-Wl,--no-entry", "-Wl,--export-all",
                           "-Wl,--allow-undefined", "-o", wasm, os.path.join(here, "sx.c")])
    low, up, tit, cased = sx.case_tables()
    case = os.path.join(d, "case.bin")
    with open(case, "wb") as f:
        f.write(bytes(low) + bytes(up) + bytes(tit) + bytes(cased))
    E = sx.Engine()
    tasks = [([["abcd"], ["xyz"], ["hello"], ["ab"], ["q"], ["tests"]], ["ABCD", "xyz", "HELLO", "ab", "q", "TESTS"], {"unify": True, "max_exec": 20000})]
    tasks.append(([["ab-cdef"], ["x-yzwv"], ["long-tail"]], ["cde", "yzw", "tai"], {"max_exec": 300000}))
    tasks.append(([["ab", "cd"], ["x", "yz"], ["hello", " w"]], ["abcd", "xyz", "hello w"], {"max_exec": 100000, "op_weights": {"Concatenate": 0}}))
    tasks.append(([["a" * 70], ["b" * 80]], ["a" * 140, "b" * 160], {"max_exec": 100000, "max_len": 300}))
    tasks.append(([["abcdefghij"], ["0123456789xyz"]], ["abcdefg", "0123456"], {"max_exec": 200000, "extra": [7], "leaf_weights": True}))
    tasks.append(([["john", "NYC"], ["ann", "Boston"], ["bob", "LA"]], ["JOHN (NYC)", "ANN (Boston)", "BOB (LA)"],
                  {"max_exec": 200000, "split": True, "patience": 1, "top_k": 1}))
    tasks.append(([["Ann Smith"], ["Bob Lee"], ["Tim Wu"]], ["Ann", "Bob", "Tim"],
                  {"max_exec": 400000, "split": True, "patience": 2, "top_k": 4, "unlabeled": [["Christopher Diaz"], ["Al Patel"]]}))
    names = [o[0] for o in bustle.OPS]
    jobs, native = [], []
    for ins, outs, h in tasks:
        c = bustle.constants(ins, outs) + h.get("extra", [])
        unl = h.get("unlabeled") or []
        nex, nv, vals, vlen, tgt, tn = E.task_arrays(ins + unl, outs, c)
        opw = [int(h.get("op_weights", {}).get(n, 1)) for n in names] if "op_weights" in h else None
        lw = [1] * (len(c) - len(h.get("extra", []))) + [1] * len(h.get("extra", [])) + [1] * len(ins[0]) if h.get("leaf_weights") else None
        if lw:
            lw[len(c) - 1] = 2
        jobs.append({"nex": nex, "vals": bytes(vals)[:sum(vlen[:nv])].hex(), "vlen": list(vlen[:nv]), "tgt": bytes(tgt).hex(), "max_exec": h["max_exec"],
                     "maxb": 64, "op_weights": opw, "leaf_weights": lw, "max_len": h.get("max_len", 100), "unify": h.get("unify", False),
                     "split": h.get("split", False), "patience": h.get("patience", 0), "top_k": h.get("top_k", 1),
                     "nfit": len(outs) if unl else 0, "cons_pen": h.get("cons_pen", 0), "piece_pen": h.get("piece_pen", 0)})
        E.set_max_len(h.get("max_len", 100))
        E.set_op_weights(h.get("op_weights"))
        E.set_leaf_weights(lw)
        E.set_split(h.get("split", False))
        E.set_patience(h.get("patience", 0))
        r = E.search(ins, outs, c, max_exec=h["max_exec"], maxb=64, unlabeled=unl or None,
                     cons_pen=h.get("cons_pen", 0), piece_pen=h.get("piece_pen", 0), top_k=h.get("top_k", 1))
        u = E.unify() if h.get("unify") and not r["found"] else None
        native.append((r, u, len(c), h))
        E.set_max_len(100)
        E.set_op_weights(None)
        E.set_leaf_weights(None)
        E.set_split(False)
        E.set_patience(0)
        E.set_topk(1)
        E.lib.sx_set_unlabeled(0, 0, 0)
    jp = os.path.join(d, "job.json")
    json.dump({"case": case, "arity": [len(o[1]) for o in bustle.OPS], "tasks": jobs}, open(jp, "w"))
    w = json.loads(subprocess.check_output(["node", os.path.join(here, "sx_wasm.js"), wasm, jp]))
    shutil.rmtree(d)

    def tree(p, nconst):
        if "leaf" in p:
            k = p["leaf"]
            return ("const", k) if k < nconst else ("in", k - nconst)
        return (p["op"], [tree(a, nconst) for a in p["args"]])
    for (r, u, nconst, h), x in zip(native, w):
        o = x["out"]
        assert len(o) == 13
        assert (bool(o[0]), o[1], o[2], o[4], o[11]) == (r["found"], r["exec"], r["values"], r["bucket"], r["pieces"])
        if o[0] and o[11] > 0:
            assert o[12] == r["weight"]
        assert (tree(x["prog"], nconst) if x["prog"] else None) == r["prog"]
        assert (tuple(x["unify"]) if x["unify"] else None) == u
        if h.get("top_k", 1) > 1:
            assert len(x["fits"]) == len(r["fits"])
            for wf, nf in zip(x["fits"], r["fits"]):
                assert (wf["weight"], wf["pieces"], tree(wf["prog"], nconst)) == (nf["weight"], nf["pieces"], nf["prog"])
    assert any(r["found"] for r, _, _, _ in native) and any(u for _, u, _, _ in native)
    assert any(r["pieces"] > 0 for r, _, _, _ in native) and any(len(r["fits"]) >= 2 for r, _, _, _ in native)


def test_split_and_unlabeled():
    """splitting the output finds a concatenation the plain search cannot reach in time; with inputs without outputs
    and shape penalties the last name is taken by a program that works on longer first names"""
    E = sx.Engine()
    ex = [(["John Smith", "NYC"], "Smith, J. (NYC)"), (["Ann Lee", "Boston"], "Lee, A. (Boston)"), (["Bob Diaz", "LA"], "Diaz, B. (LA)")]
    un = [["Christopher Li", "SF"], ["Maria Gonzalez", "Austin"], ["Al Xu", "Rome"]]
    ins, outs = [i for i, _ in ex], [o for _, o in ex]
    c = bustle.constants(ins, outs)
    assert not E.search(ins, outs, c, time_limit=1.0, maxb=64)["found"]
    E.set_split(True)
    try:
        r = E.search(ins, outs, c, time_limit=1.0, maxb=64)
        assert r["found"] and r["pieces"] >= 2
        assert all(run30.ev(run30.lit(r["prog"], c), i) == o for i, o in ex)
        r = E.search(ins, outs, c, time_limit=5.0, maxb=64, unlabeled=un, cons_pen=6, piece_pen=6)
        t = run30.lit(r["prog"], c)
        assert [run30.ev(t, u, filt=False) for u in un] == ["Li, C. (SF)", "Gonzalez, M. (Austin)", "Xu, A. (Rome)"]
        assert r["history"] and r["history"][-1][1] == r["weight"]
    finally:
        E.set_split(False)
        E.lib.sx_set_unlabeled(0, 0, 0)


def test_views():
    import views
    rows = [["Mar 3, 2014"], ["Dec 25, 2020"], ["Jul 4, 1999"], ["Jan 1, 2001"]]
    outs = ["2014-03-03", "2020-12-25", "1999-07-04"]
    cols, names = views.views(rows, 3, outs)
    assert any(n.endswith(".year(in1)") for n in names) and any(n.endswith(".mm(in1)") for n in names)
    E = sx.Engine()
    E.set_split(True)
    try:
        ext = [r + [col[i] for col in cols] for i, r in enumerate(rows)]
        c = bustle.constants(ext[:3], outs)
        E.set_leaf_weights([1] * len(c) + [1] + [2] * len(cols))
        r = E.search(ext[:3], outs, c, time_limit=2.0, maxb=64)
        assert r["found"] and run30.ev(run30.lit(r["prog"], c), ext[3], filt=False) == "2001-01-01"
    finally:
        E.set_split(False)
        E.set_leaf_weights(None)
