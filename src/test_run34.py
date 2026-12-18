"""Study 34's runner: the C form of every voc_b64 operation, the summary, and the registration guard."""
import ctypes
import os
import random
import shutil
import subprocess
import tempfile

import pytest

import run34
import voc_b64 as V

MASK = 2**64 - 1


def _compile(src, d):
    path, lib = os.path.join(d, "f.c"), os.path.join(d, "f.so")
    open(path, "w").write(src)
    subprocess.run(["gcc", "-O0", "-shared", "-fPIC", "-o", lib, path], check=True)
    return ctypes.CDLL(lib)


@pytest.mark.skipif(shutil.which("gcc") is None, reason="needs gcc")
def test_every_operation_in_c_matches_voc_b64():
    assert set(run34.C_OPS) == set(V.NAMES)
    rng = random.Random(0)
    special = [0, 1, -1, 63, 64, 65, -64, 1 << 62, -(1 << 63), (1 << 63) - 1]
    with tempfile.TemporaryDirectory() as d:
        src = "".join(run34.prog_to_c([(f, list(range(len(V.FUNCS[f][1]))))], len(V.FUNCS[f][1]), name=f"op{f}")
                      .replace("#include <stdint.h>\n", "") for f in range(len(V.NAMES)))
        lib = _compile("#include <stdint.h>\n" + src, d)
        for f, (name, sig, _, _) in enumerate(V.FUNCS):
            fn = getattr(lib, f"op{f}")
            fn.restype, fn.argtypes = ctypes.c_uint64, [ctypes.c_uint64] * len(sig)
            for _ in range(200):
                args = [V.s64(rng.choice(special + [rng.getrandbits(64)])) for _ in sig]
                assert V.s64(fn(*[a & MASK for a in args])) == V.apply(f, args), (name, args)


def test_summary_counts_proofs_targets_and_clang():
    rows = [{"clang_spec_ir": 5, "clang_target_ir": 2, "arms": {
                "plain": {"status": "proved", "within_target": True, "spent": 0.1, "ir": 2},
                "partner": {"status": "proved", "within_target": False, "spent": 0.05, "ir": 5}}},
            {"clang_spec_ir": 2, "clang_target_ir": 2, "arms": {
                "plain": {"status": "time", "spent": 60.0},
                "partner": {"status": "proved", "within_target": True, "spent": 1.0, "ir": 2}}}]
    s = run34.summarize(rows)
    assert s["plain"] == {"proved": 1, "within_target": 1, "cpu_s_median": 60.0, "beats_clang_ir": 1, "ties_clang_ir": 0}
    assert s["partner"]["proved"] == 2 and s["partner"]["ties_clang_ir"] == 2
    assert s["clang_reaches_target_ir"] == 1


def test_test_mode_needs_a_committed_registration(monkeypatch, tmp_path):
    monkeypatch.setattr(run34, "PREREG", str(tmp_path / "missing.json"))
    monkeypatch.setattr(run34, "RES", str(tmp_path))
    with pytest.raises(SystemExit, match="must be committed"):
        run34.main(["test"])
