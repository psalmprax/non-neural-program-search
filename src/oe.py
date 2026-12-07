"""Python side of oe.c (study 25): search with no learning for the DeepCoder-style language.

  exact(task, maxd)                  mode B: a shortest program of at most maxd lines that fits, or None
  exact(task, maxd, fresh=..., count=True)
                                     mode C: also the number of distinct values, on the examples and on the fresh
                                     inputs, of all programs of that length that fit the examples
  bottomup(task, ...)                mode A (see oe.c)

Programs come back in this project's form: [(function index, (argument variables))], inputs first.
The benchmark's interpreter is used (run24.bench()): call setup() after it.
"""
import ctypes
import os
import subprocess

import numpy as np

import deepcoder as DC

HERE = os.path.dirname(os.path.abspath(__file__))
MAXLEN, MAXEX, CRASH = 10, 24, -2


class Cell(ctypes.Structure):
    _fields_ = [("len", ctypes.c_int8), ("v", ctypes.c_int8 * MAXLEN)]


def _lib():
    so, src = os.path.join(HERE, "liboe.so"), os.path.join(HERE, "oe.c")
    if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
        subprocess.check_call(["gcc", "-O2", "-shared", "-fPIC", "-std=gnu11", "-o", so, src])
    lib = ctypes.CDLL(so)
    P = ctypes.POINTER
    lib.oe_apply.argtypes = [ctypes.c_int, P(Cell), P(Cell), P(Cell)]
    lib.oe_setup.argtypes = [ctypes.c_int, ctypes.c_int]
    lib.oe_exact.argtypes = [ctypes.c_int, P(ctypes.c_int8), P(Cell), ctypes.c_int, P(Cell), ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                             ctypes.c_longlong, ctypes.c_double, P(ctypes.c_int), P(ctypes.c_longlong), P(ctypes.c_double)]
    if hasattr(lib, "oe_bottomup"):
        lib.oe_bottomup.argtypes = [ctypes.c_int, P(ctypes.c_int8), P(Cell), ctypes.c_int, P(Cell), ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                    ctypes.c_longlong, ctypes.c_double, P(ctypes.c_int), P(ctypes.c_longlong), P(ctypes.c_double)]
    return lib


LIB = _lib()


def setup():
    """The interpreter of deepcoder.py as it stands (call after run24.bench())."""
    neg = DC.FUNCS[DC.NAMES.index("TAKE")][3](-1, [1, 2]) is not None
    assert DC.CAP <= 127
    LIB.oe_setup(DC.CAP, int(neg))


def cell(v):
    c = Cell()
    if v is None:
        c.len = CRASH
        return c
    if isinstance(v, list):
        assert len(v) <= MAXLEN and all(-128 <= a <= 127 for a in v)
        c.len = len(v)
        for i, a in enumerate(v):
            c.v[i] = a
    else:
        c.len = 1
        c.v[0] = v
    return c


def uncell(c, typ):
    if c.len == CRASH:
        return None
    return [c.v[i] for i in range(c.len)] if typ == 0 else c.v[0]


def apply(f, args):
    """One function through the C interpreter (for the parity check)."""
    a = cell(args[0])
    b = cell(args[1]) if len(args) > 1 else Cell()
    o = Cell()
    ok = LIB.oe_apply(f, ctypes.byref(a), ctypes.byref(b), ctypes.byref(o))
    return uncell(o, 0 if DC.FUNCS[f][2] == DC.L_ else 1) if ok else None


def _arrays(task, fresh):
    ins = list(task["ins"]) + [x for x, _ in (fresh or [])]
    outs = list(task["outs"]) + [y for _, y in (fresh or [])]
    nex, nin = len(ins), len(task["sig"])
    assert nex <= MAXEX
    types = (ctypes.c_int8 * nin)(*[0 if t == DC.L_ else 1 for t in task["sig"]])
    cells = (Cell * (nin * nex))()
    for j in range(nin):
        for e in range(nex):
            cells[j * nex + e] = cell(ins[e][j])
    tgt = (Cell * nex)()
    for e in range(nex):
        tgt[e] = cell(outs[e])
    return nin, types, cells, 0 if task["out_type"] == DC.L_ else 1, tgt, nex


def _result(out, cpu, extra=()):
    n = int(out[0])
    prog = []
    for i in range(n):
        f, a, b = (int(out[8 + 3 * i + j]) for j in range(3))
        prog.append((f, (a,) if b < 0 else (a, b)))
    r = {"lines": n or None, "prog": prog or None, "exec": int(out[1]), "exec_fit": int(out[2]) if n else None, "stopped": bool(out[5]),
         "values": int(out[6]), "done": int(out[7]), "cpu": float(cpu)}
    for k, i in extra:
        r[k] = int(out[i])
    return r


def exact(task, maxd, fresh=None, count=False, max_exec=0, time_limit=0.0, perm=None):
    nin, types, cells, tt, tgt, nex = _arrays(task, fresh)
    out = (ctypes.c_longlong * 64)()
    cpu = ctypes.c_double()
    pm = (ctypes.c_int * DC.NF)(*(perm if perm is not None else range(DC.NF)))
    LIB.oe_exact(nin, types, cells, tt, tgt, nex, len(task["ins"]), maxd, int(count), int(max_exec), float(time_limit), pm, out, ctypes.byref(cpu))
    return _result(out, cpu.value, (("distinct", 3), ("ref_seen", 4)) if count else ())


def bottomup(task, maxd=5, max_exec=0, time_limit=0.0, perm=None, k=1):
    nin, types, cells, tt, tgt, nex = _arrays(task, None)
    out = (ctypes.c_longlong * 64)()
    cpu = ctypes.c_double()
    pm = (ctypes.c_int * DC.NF)(*(perm if perm is not None else range(DC.NF)))
    LIB.oe_bottomup(nin, types, cells, tt, tgt, nex, maxd, int(k), int(max_exec), float(time_limit), pm, out, ctypes.byref(cpu))
    r = _result(out, cpu.value)
    r["per_level"] = [int(out[40 + s]) for s in range(1, 5)]
    return r
