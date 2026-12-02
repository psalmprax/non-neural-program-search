"""Checks for cmx.c: lossless coding, state carried in bytes, save and load, scoring with a frozen model that does
not depend on the order of entities, the same bits from builds with different compiler flags, and learning."""
import hashlib
import json
import math
import os
import random
import shutil
import subprocess
import tempfile

import numpy as np

import cmx


def streams(n_ent=12, length=300, V=256, seed=0):
    """entities with habits of their own: each repeats a few patterns of its own symbols, with noise"""
    rng = random.Random(seed)
    out = {}
    for k in range(n_ent):
        alpha = [rng.randrange(V) for _ in range(rng.randint(3, 8))]
        pats = [[rng.choice(alpha) for _ in range(rng.randint(2, 5))] for _ in range(3)]
        s, aux = [], []
        while len(s) < length:
            p = rng.choice(pats)
            for x in p:
                s.append(x if rng.random() > 0.05 else rng.randrange(V))
                aux.append(len(s) % 7)
        out[k] = (s[:length], aux[:length])
    return out


def interleaved(st, seed=1, chunk=(1, 9)):
    rng = random.Random(seed)
    pos = {k: 0 for k in st}
    order = []
    while any(pos[k] < len(st[k][0]) for k in st):
        k = rng.choice([k for k in st if pos[k] < len(st[k][0])])
        m = min(rng.randint(*chunk), len(st[k][0]) - pos[k])
        order.append((k, pos[k], pos[k] + m))
        pos[k] += m
    return order


def trained(nbits=8, seed=0, **kw):
    m = cmx.CMX(nbits=nbits, hbits=16, **kw)
    st = streams(V=1 << nbits, seed=seed)
    ents = {k: m.entity() for k in st}
    for k, a, b in interleaved(st, seed=seed + 5):
        _, ents[k] = m.score(ents[k], st[k][0][a:b], st[k][1][a:b], mode=7)
    return m


def test_roundtrip():
    for nbits in (8, 12):
        m = trained(nbits)
        st = streams(V=1 << nbits, seed=9)
        for mode in (4, 7):
            for k, (s, aux) in list(st.items())[:5]:
                e = m.entity()
                for use_aux in (None, aux):
                    if mode == 7:                    # learning changes the model: code and decode from the same copy
                        path = tempfile.mktemp(); m.save(path)
                        m1, m2 = cmx.CMX.load(path), cmx.CMX.load(path); os.remove(path)
                    else:
                        m1 = m2 = m
                    data, e1 = m1.compress(e, s, use_aux, mode=mode)
                    back, e2 = m2.decompress(e, data, len(s), use_aux, mode=mode)
                    assert back == list(s) and e1 == e2, (nbits, mode, k)
                    assert len(data) < len(s) * nbits / 8


def test_state_in_bytes():
    m = trained()
    s, aux = streams(seed=3)[0]
    e0 = m.entity()
    c_all, e_all = m.score_q16(e0, s, aux, mode=4)
    e, parts = e0, []
    for a in range(0, len(s), 37):                 # the same events in pieces, the state passed along as bytes
        c, e = m.score_q16(e, s[a:a + 37], aux[a:a + 37], mode=4)
        parts.append(c)
    assert np.array_equal(np.concatenate(parts), c_all) and e == e_all
    assert len(e) == m.esize                       # fixed size, whatever the stream's length


def test_save_load():
    m = trained()
    path = tempfile.mktemp()
    m.save(path)
    m2 = cmx.CMX.load(path)
    os.remove(path)
    assert m2.fingerprint() == m.fingerprint()
    s, aux = streams(seed=4)[1]
    assert np.array_equal(m.score_q16(m.entity(), s, aux, mode=4)[0], m2.score_q16(m2.entity(), s, aux, mode=4)[0])


def test_frozen_order():
    m = trained()
    st = streams(seed=6)
    fp = m.fingerprint()
    res = []
    for seed in (1, 2):
        ents = {k: m.entity() for k in st}
        costs = {k: [] for k in st}
        for k, a, b in interleaved(st, seed=seed):
            c, ents[k] = m.score_q16(ents[k], st[k][0][a:b], st[k][1][a:b], mode=4)
            costs[k].append(c)
        res.append({k: np.concatenate(costs[k]) for k in st})
    assert all(np.array_equal(res[0][k], res[1][k]) for k in st)
    assert m.fingerprint() == fp                   # a frozen model is not changed by scoring


def test_same_bits_across_builds():
    st = streams(seed=7)
    outs = []
    for flags in (("-O0",), ("-O2",), ("-O3", "-march=native", "-ffast-math", "-funroll-loops")):
        m = cmx.CMX(nbits=8, hbits=16, flags=flags)
        ents = {k: m.entity() for k in st}
        blob = []
        for k, a, b in interleaved(st, seed=2):
            c, ents[k] = m.score_q16(ents[k], st[k][0][a:b], st[k][1][a:b], mode=7)
            blob.append(c.tobytes())
        data, _ = m.compress(m.entity(), st[0][0], st[0][1], mode=4)
        outs.append((m.fingerprint(), b"".join(blob), data))
    assert all(o == outs[0] for o in outs[1:])


def test_learns():
    """on streams with habits, the model beats an adaptive order-0 code of each stream (the same symbols seen online,
    Krichevsky-Trofimov counts over 256 symbols), and learns across entities"""
    st = streams(seed=8, length=600)
    m = cmx.CMX(nbits=8, hbits=16)
    late = []
    for k, (s, aux) in st.items():
        c, _ = m.score(m.entity(), s, aux, mode=7)
        cnt = np.zeros(256)
        kt = 0.0
        for i, x in enumerate(s):
            kt -= math.log2((cnt[x] + 0.5) / (i + 128.0))
            cnt[x] += 1
        assert float(c.sum()) < kt, (k, float(c.sum()), kt)
        late.append(float(c[300:].mean()))
    assert np.mean(late) < 2.0 and all(math.isfinite(x) for x in late)


def test_bytes_and_file_agree():
    m = trained()
    path = tempfile.mktemp()
    m.save(path)
    with open(path, "rb") as f:
        assert f.read() == m.to_bytes()
    os.remove(path)
    assert cmx.CMX.from_bytes(m.to_bytes()).fingerprint() == m.fingerprint()


def test_same_bits_in_webassembly():
    """the native build and a WebAssembly build (32-bit pointers, no C library, run by node) give the same model,
    the same costs and the same compressed bytes"""
    if not (shutil.which("clang") and shutil.which("node") and shutil.which("wasm-ld")):
        import pytest
        pytest.skip("no clang, wasm-ld or node")
    d = tempfile.mkdtemp()
    here = os.path.dirname(os.path.abspath(__file__))
    wasm = os.path.join(d, "cmx.wasm")
    subprocess.check_call(["clang", "--target=wasm32", "-O2", "-nostdlib", "-DCMX_FREESTANDING", "-Wl,--no-entry", "-Wl,--export-all",
                           "-o", wasm, os.path.join(here, "cmx.c")])
    st = streams(seed=11, n_ent=6, length=200)
    steps = [[k, [int(x) for x in st[k][0][a:b]], 7 if a < 120 else 4] for k, a, b in interleaved(st, seed=3)]
    comp = [int(x) for x in st[0][0]]
    job = {"nbits": 8, "hbits": 14, "lbits": 6, "limit_g": 255, "limit_l": 60, "lr": 6, "steps": steps, "compress": comp}
    jp = os.path.join(d, "job.json")
    json.dump(job, open(jp, "w"))
    w = json.loads(subprocess.check_output(["node", os.path.join(here, "cmx_wasm.js"), wasm, jp]))
    m = cmx.CMX(nbits=8, hbits=14, lbits=6, limit_g=255, limit_l=60, lr=6)
    ents, costs = {}, []
    for k, syms, mode in steps:
        e = ents.get(k) or m.entity()
        c, ents[k] = m.score_q16(e, syms, mode=mode)
        costs += [str(int(x)) for x in c]
    data, _ = m.compress(m.entity(), comp, mode=4)
    shutil.rmtree(d)
    assert w["entity_bytes"] == m.esize
    assert w["costs"] == costs
    assert int(w["fingerprint"]) == m.fingerprint()
    assert w["data"] == data.hex()
    assert w["model_sha256"] == hashlib.sha256(m.to_bytes()).hexdigest()
