"""Study 34's proof tasks: identities proved, specifications consistent in Python, Z3 and C, generation seeded."""
import ctypes
import os
import random
import shutil
import subprocess
import tempfile

import pytest

import mba_tasks as M

z3 = pytest.importorskip("z3")


def test_every_mba_rule_holds_for_all_64_bit_inputs():
    a, b = z3.BitVec("a", 64), z3.BitVec("b", 64)
    xa, xb = ("x", 0), ("x", 1)
    for op, rules in M.RULES.items():
        lhs = (op, xa) if op in M.UN else (op, xa, xb)
        for rule in rules:
            rhs = rule(xa) if op in M.UN else rule(xa, xb)
            s = z3.Solver()
            s.add(M.to_z3(lhs, [a, b]) != M.to_z3(rhs, [a, b]))
            assert s.check() == z3.unsat, (op, rhs)


def test_generation_is_seeded():
    t1, t2 = M.make_tasks(7, 6), M.make_tasks(7, 6)
    assert [t["spec"] for t in t1] == [t["spec"] for t in t2]
    assert [t["id"] for t in t1] == [f"S7-{i:03d}" for i in range(6)]
    assert [t["spec"] for t in M.make_tasks(8, 6)] != [t["spec"] for t in t1]


def test_python_z3_and_planted_target_agree():
    rng = random.Random(1)
    for t in M.make_tasks(3, 12):
        assert 1 <= t["target_lines"] <= 3 and t["spec_ops"] > t["target_lines"]
        xs = [z3.BitVec(f"x{i}", 64) for i in range(t["nin"])]
        expr = t["z3"](*xs)
        for _ in range(20):
            vals = [M.s64(rng.getrandbits(64)) for _ in range(t["nin"])]
            got = z3.simplify(z3.substitute(expr, *[(x, z3.BitVecVal(v, 64)) for x, v in zip(xs, vals)]))
            assert M.s64(got.as_long()) == t["py"](*vals) == M._run(t["target"], vals)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="needs gcc")
def test_c_form_matches_python():
    rng = random.Random(2)
    for t in M.make_tasks(4, 4):
        with tempfile.TemporaryDirectory() as d:
            src, lib = os.path.join(d, "f.c"), os.path.join(d, "f.so")
            open(src, "w").write(t["c"])
            subprocess.run(["gcc", "-O0", "-shared", "-fPIC", "-o", lib, src], check=True)
            f = ctypes.CDLL(lib).f
            f.restype = ctypes.c_uint64
            f.argtypes = [ctypes.c_uint64] * t["nin"]
            for _ in range(20):
                vals = [M.s64(rng.getrandbits(64)) for _ in range(t["nin"])]
                assert M.s64(f(*[v & (2**64 - 1) for v in vals])) == t["py"](*vals)
