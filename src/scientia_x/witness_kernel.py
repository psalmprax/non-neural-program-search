"""Experimental integer screening kernels for witness_search. No JIT on import."""
from __future__ import annotations

import ctypes
from functools import lru_cache
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np


# A program is op2(op1(row[a], row[b]), row[c]). Four bits per operand,
# three per operation. 0 passes through, 4 subtracts in reverse order.
# Up to three operands of magnitude <= 1024 fit comfortably in int64.
def pack(tree, slots):
    def join(node):
        kind, left, right = node
        op = {"add": 1, "sub": 2, "mul": 3}[kind]
        if right not in slots:
            left, right = right, left
            if op == 2:
                op = 4
        return left, right, op

    a = tree
    b = c = op1 = op2 = 0
    if tree not in slots:
        a, leaf, op2 = join(tree)
        c = slots[leaf]
        if a not in slots:
            a, leaf, op1 = join(a)
            b = slots[leaf]
    return slots[a] | (b << 4) | (c << 8) | (op1 << 12) | (op2 << 15)


def _apply(op, a, b):
    return np.choose(op, (a, a + b, a - b, a * b, b - a))


def _numpy(words, row, goal):
    a, b, c = (row[(words >> shift) & 15] for shift in (0, 4, 8))
    ab = _apply((words >> 12) & 7, a, b)
    return _apply((words >> 15) & 7, ab, c) == goal


_COMMON = r"""
typedef long long I;
typedef unsigned int U;
FN I apply(U op, I a, I b) {
    switch (op) {
    case 1: return a + b;
    case 2: return a - b;
    case 3: return a * b;
    case 4: return b - a;
    default: return a;
    }
}
FN unsigned char match(U p, const I *x, I goal) {
    I t = apply((p >> 12) & 7, x[p & 15], x[(p >> 4) & 15]);
    return apply((p >> 15) & 7, t, x[(p >> 8) & 15]) == goal;
}
FN unsigned short first_failure(U p, const I *x, const I *goals, U m) {
    for (U j=0; j<m; ++j) {
        if (!match(p, x+16*j, goals[j])) return (unsigned short)(j+1);
    }
    return 0;
}
"""
_CPU = "#define FN static inline\n" + _COMMON + r"""
void screen(const U *p, const I *x, const I *goals, unsigned short *out, U n, U m) {
    for (U i=0; i<n; ++i) out[i] = first_failure(p[i], x, goals, m);
}
"""
_CUDA = "#define FN __device__ __forceinline__\n" + _COMMON + r"""
extern "C" __global__ void screen(
        const U *p, const I *x, const I *goals, unsigned short *out, U n, U m) {
    U base = blockIdx.x * blockDim.x * ITEMS + threadIdx.x;
    #pragma unroll
    for (U j=0; j<ITEMS; ++j) {
        U i = base + j * blockDim.x;
        if (i<n) out[i] = first_failure(p[i], x, goals, m);
    }
}
"""
CUDA_PLANS = tuple(f"cuda-{b}-{i}" for b in (64, 128, 256) for i in (1, 4))
PLANS = ("numpy", "cpu-O2", "cpu-O3") + CUDA_PLANS


@lru_cache(maxsize=2)
def _cpu(opt):
    with TemporaryDirectory() as temp:
        lib = Path(temp) / "screen.so"
        subprocess.run(["cc", "-std=c99", "-shared", "-fPIC", opt, "-x", "c",
                        "-", "-o", os.fspath(lib)], input=_CPU, text=True,
                       check=True, timeout=60)
        fn = ctypes.CDLL(os.fspath(lib)).screen
    pointer = np.ctypeslib.ndpointer
    fn.argtypes = [pointer(np.uint32, 1, flags="C_CONTIGUOUS"),
                   pointer(np.int64, 2, flags="C_CONTIGUOUS"),
                   pointer(np.int64, 1, flags="C_CONTIGUOUS"),
                   pointer(np.uint16, 1, flags="C_CONTIGUOUS"),
                   ctypes.c_uint, ctypes.c_uint]
    fn.restype = None
    return fn


@lru_cache(maxsize=2)
def _cuda(items):
    import cupy as cp
    return cp.RawKernel(_CUDA, "screen", options=(f"-DITEMS={items}",))


def screen(words, row, goal, plan="numpy"):
    if type(goal) is not int or abs(goal) > 2**40 or not isinstance(row, np.ndarray):
        raise ValueError("invalid row or target")
    return first_failure(words, row[None, :], np.array([goal], dtype=np.int64), plan) == 0


def first_failure(words, rows, goals, plan):
    """One-based first mismatch, or zero. Host timing includes transfers."""
    if plan not in PLANS:
        raise ValueError("unknown plan")
    if (type(words) is not np.ndarray or words.ndim != 1
            or words.dtype != np.uint32 or not 1 <= words.size <= 100_000
            or type(rows) is not np.ndarray or rows.dtype != np.int64
            or rows.ndim != 2 or rows.shape[1] != 16 or not 1 <= len(rows) <= 256
            or rows.min() < -1024 or rows.max() > 1024
            or type(goals) is not np.ndarray or goals.dtype != np.int64
            or goals.shape != (len(rows),) or goals.min() < -(2**40) or goals.max() > 2**40):
        raise ValueError("invalid bounded kernel input")
    words, rows, goals = (np.require(a, requirements=["C", "A"]) for a in (words, rows, goals))
    out = np.zeros(words.size, dtype=np.uint16)
    if plan == "numpy":
        ids = np.arange(len(words))
        for j, (row, goal) in enumerate(zip(rows, goals), 1):
            keep = _numpy(words[ids], row, goal)
            out[ids[~keep]] = j
            ids = ids[keep]
            if not len(ids):
                break
        return out
    if plan.startswith("cpu-"):
        _cpu(plan[3:])(words, rows, goals, out, words.size, len(rows))
        return out
    import cupy as cp
    block, items = map(int, plan.split("-")[1:])
    blocks = (words.size + block * items - 1) // (block * items)
    wp, xp, yp = cp.asarray(words), cp.asarray(rows), cp.asarray(goals)
    dest = cp.empty(words.size, dtype=cp.uint16)
    _cuda(items)((blocks,), (block,), (wp, xp, yp, dest, np.uint32(words.size), np.uint32(len(rows))))
    dest.get(out=out, blocking=True)
    return out
