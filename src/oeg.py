"""Python side of oeg.c (study 26): bottom-up search ordered by cost, with learned guidance or without.

  search(task, cost=None, model=False, ...)    cost: 38 integer costs (None: all 1); model: use the value scorer
  trace(task, ...)                             features and labels of new values (training the scorer)
  set_model(booster)                           a LightGBM booster, written into C arrays
  features(value, type, task)                  the 50 relations of a value to the target (checks)
"""
import ctypes
import os
import subprocess

import numpy as np

import deepcoder as DC
import oe
from oe import Cell

HERE = os.path.dirname(os.path.abspath(__file__))
NFT = 50


def _lib():
    so, src = os.path.join(HERE, "liboeg.so"), os.path.join(HERE, "oeg.c")
    if not os.path.exists(so) or max(os.path.getmtime(src), os.path.getmtime(os.path.join(HERE, "oe.c"))) > os.path.getmtime(so):
        subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-std=gnu11", "-o", so, src, "-lm"], cwd=HERE)
    lib = ctypes.CDLL(so)
    P = ctypes.POINTER
    I, D, LL = ctypes.c_int, ctypes.c_double, ctypes.c_longlong
    lib.oe_setup.argtypes = [I, I]
    lib.oeg_search.argtypes = [I, P(ctypes.c_int8), P(Cell), I, P(Cell), I, I, P(I), I, D, D, I, LL, D, P(I),
                               I, P(Cell), P(ctypes.c_int8), P(ctypes.c_float), P(ctypes.c_int8), I, I, I, P(LL), P(D)]
    lib.oeg_set_model.argtypes = [I, P(I), P(I), I, P(I), P(ctypes.c_double), P(I), P(I), I, P(ctypes.c_float), D]
    lib.oeg_score_cells.argtypes = [I, P(Cell), P(ctypes.c_float)]
    lib.oeg_score_cells.restype = D
    lib.oeg_gen_cells.argtypes = [I, P(Cell), P(ctypes.c_float)]
    lib.oeg_gen_cells.restype = None
    lib.oeg_set_mode.argtypes = [I, I, I, I, I, P(I)]
    lib.oeg_pool_layout.argtypes = [P(I), P(I), P(I), P(I)]
    return lib


LIB = _lib()


def setup():
    neg = DC.FUNCS[DC.NAMES.index("TAKE")][3](-1, [1, 2]) is not None
    LIB.oe_setup(DC.CAP, int(neg))


def set_mode(features="hand", fn=True, oneline=False, dagbase=False, sel=()):
    """Study 27. features: "hand" (study 26's 50), "pool" (every generated relation, for traces), "gen" (the
    generated relations in sel); fn: the function that made the value as one more input (generated modes);
    oneline: make every one-line value before the buckets; dagbase: count shared lines once in a value's cost."""
    mode = {"hand": 0, "pool": 1, "gen": 2}[features]
    sel = list(sel)
    LIB.oeg_set_mode(mode, int(fn), int(oneline), int(dagbase), len(sel), (ctypes.c_int * max(1, len(sel)))(*sel))


def width():
    return LIB.oeg_width()


def pool_names():
    """Names of the generated relations, in their order."""
    n = LIB.oeg_pool_size()
    sf, st, rs, rk = (ctypes.c_int * 64)(), (ctypes.c_int * 64)(), (ctypes.c_int * n)(), (ctypes.c_int * n)()
    LIB.oeg_pool_layout(sf, st, rs, rk)
    LK = ["equal", "same length", "same multiset", "set within", "set contains", "prefix of", "has prefix", "suffix of", "aligned share", "occurs in", "is length of"]
    NK = ["contains", "length is", "equal", "smaller", "larger"]
    out = []
    for j in range(n):
        sl = rs[j]
        slot = ("target" if sf[sl] < 0 else f"{DC.NAMES[sf[sl]]}(target)") + (" [list]" if sf[sl] < 0 and st[sl] == 0 else " [number]" if sf[sl] < 0 else "")
        out.append(f"value {LK[rk[j]] if st[sl] == 0 else NK[rk[j]]} {slot}")
    return out


def set_model(booster):
    """LightGBM trees into flat arrays: per tree its root (node index, or ~leaf) and the offset of its leaves."""
    dump = booster.dump_model()
    feat, thr, left, right, leaf, root, leafoff = [], [], [], [], [], [], []
    for tr in dump["tree_info"]:
        base_n, base_l = len(feat), len(leaf)
        leafoff.append(base_l)

        def walk(nd):
            if "leaf_index" in nd or "leaf_value" in nd and "split_feature" not in nd:
                k = len(leaf) - base_l
                leaf.append(nd["leaf_value"])
                return ~k
            assert nd["decision_type"] == "<=" and not nd.get("default_left") is None
            i = len(feat)
            feat.append(nd["split_feature"]); thr.append(nd["threshold"]); left.append(0); right.append(0)
            left[i] = walk(nd["left_child"])
            right[i] = walk(nd["right_child"])
            if left[i] >= 0:
                left[i] = left[i]
            return i
        r = walk(tr["tree_structure"])
        root.append(r)
    A = lambda xs, t: (t * max(len(xs), 1))(*xs)
    LIB.oeg_set_model(len(root), A(root, ctypes.c_int), A(leafoff, ctypes.c_int), len(feat), A(feat, ctypes.c_int), A(thr, ctypes.c_double),
                      A(left, ctypes.c_int), A(right, ctypes.c_int), len(leaf), A(leaf, ctypes.c_float), 0.0)
    return len(root), len(feat), len(leaf)


def gen_features(value, typ, task):
    """Every generated relation of a value (its values on the task's examples), for the check against Python."""
    nin, types, cells, tt, tgt, nex = oe._arrays(task, None)
    LIB.oeg_search(nin, types, cells, tt, tgt, nex, 6, None, 0, 0.0, 0.0, 0, 1, 0.0, (ctypes.c_int * DC.NF)(*range(DC.NF)),
                   0, None, None, None, None, 0, 0, 1, (ctypes.c_longlong * 64)(), ctypes.byref(ctypes.c_double()))
    v = (Cell * nex)(*[oe.cell(x) for x in value])
    n = LIB.oeg_pool_size()
    x = (ctypes.c_float * n)()
    LIB.oeg_gen_cells(0 if typ == DC.L_ else 1, v, x)
    return np.array(list(x), dtype=np.float32)


def features(value, typ, task):
    """The scorer's features of a value (its values on the task's examples) and its score."""
    nin, types, cells, tt, tgt, nex = oe._arrays(task, None)
    LIB.oe_setup  # (target and inputs are read from the last search; set them up with a search of budget 1)
    LIB.oeg_search(nin, types, cells, tt, tgt, nex, 6, None, 0, 0.0, 0.0, 0, 1, 0.0, (ctypes.c_int * DC.NF)(*range(DC.NF)),
                   0, None, None, None, None, 0, 0, 1, (ctypes.c_longlong * 64)(), ctypes.byref(ctypes.c_double()))
    v = (Cell * nex)(*[oe.cell(x) for x in value])
    x = (ctypes.c_float * NFT)()
    z = LIB.oeg_score_cells(0 if typ == DC.L_ else 1, v, x)
    return np.array(list(x), dtype=np.float32), z


def _costs(cost):
    return (ctypes.c_int * DC.NF)(*([int(c) for c in cost] if cost is not None else [1] * DC.NF))


def search(task, cost=None, model=False, wpen=1.0, zref=0.0, pmax=12, maxl=6, max_exec=0, time_limit=0.0, perm=None):
    nin, types, cells, tt, tgt, nex = oe._arrays(task, None)
    out = (ctypes.c_longlong * 64)()
    cpu = ctypes.c_double()
    pm = (ctypes.c_int * DC.NF)(*(perm if perm is not None else range(DC.NF)))
    LIB.oeg_search(nin, types, cells, tt, tgt, nex, maxl, _costs(cost), int(model), float(wpen), float(zref), int(pmax), int(max_exec), float(time_limit), pm,
                   0, None, None, None, None, 0, 0, 1, out, ctypes.byref(cpu))
    r = oe._result(out, cpu.value)
    r["scored"] = int(out[40])
    r["bucket"] = int(out[7])
    return r


def trace(task, cost=None, maxl=6, max_exec=200000, time_limit=0.0, cap=2000, capneg=400, stride=50, model=False, wpen=1.0, zref=0.0, pmax=12):
    """Features and labels of the new values of one search: label 1 for a value equal to a line of the reference
    program (not the last), else 0 (every stride-th, at most capneg)."""
    nin, types, cells, tt, tgt, nex = oe._arrays(task, None)
    env = DC.run(task["prog"], task["sig"], task["ins"][0]) and [DC.run(task["prog"], task["sig"], ins) for ins in task["ins"]]
    n_in = len(task["sig"])
    pos = []
    for k in range(len(task["prog"]) - 1):
        vals = [e[n_in + k] for e in env]
        typ = DC.FUNCS[task["prog"][k][0]][2]
        pos.append((vals, 0 if typ == DC.L_ else 1))
    pc = (Cell * max(1, len(pos) * nex))()
    pt = (ctypes.c_int8 * max(1, len(pos)))()
    for k, (vals, typ) in enumerate(pos):
        pt[k] = typ
        for e in range(nex):
            pc[k * nex + e] = oe.cell(vals[e])
    W = width()
    X = (ctypes.c_float * (cap * W))()
    Y = (ctypes.c_int8 * cap)()
    out = (ctypes.c_longlong * 64)()
    cpu = ctypes.c_double()
    pm = (ctypes.c_int * DC.NF)(*range(DC.NF))
    LIB.oeg_search(nin, types, cells, tt, tgt, nex, maxl, _costs(cost), int(model), float(wpen), float(zref), int(pmax), int(max_exec), float(time_limit), pm,
                   len(pos), pc, pt, X, Y, cap, capneg, stride, out, ctypes.byref(cpu))
    n = int(out[41])
    return np.frombuffer(X, dtype=np.float32, count=n * W).reshape(n, W).copy(), np.frombuffer(Y, dtype=np.int8, count=n).copy(), oe._result(out, cpu.value)
