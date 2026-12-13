from hashlib import sha256
import shutil
import subprocess

import pytest

from scientia_x.lean_operator import render_operator, verify_operator


LEAN = pytest.mark.skipif(shutil.which("lean") is None, reason="requires Lean 4")


@LEAN
@pytest.mark.parametrize("coefficients", [
    (0, 0, 1), (-5, 1, -1, 1), (12, 0, 0, 0, 1), (2, 1, 3, 0, 0, 4),
    (0, 1, 1, 1, 1, 1, 1), (-1_000_000, 0, 0, 0, 0, 0, 0, 1_000_000),
])
def test_lean_proves_uniqueness_and_checked_decoding(coefficients):
    source = render_operator(coefficients)
    assert source == render_operator(list(coefficients))
    assert "theorem rdte_injective" in source and "theorem rdte_checked" in source
    assert "sorry" not in source and "admit" not in source
    verified = verify_operator(coefficients)
    assert verified["status"] == "VERIFIED", verified
    assert verified["source_sha256"] == sha256(source.encode()).hexdigest()
    assert set(verified["axioms"]) <= {"propext", "Classical.choice", "Quot.sound"}


@LEAN
def test_forward_check_and_kernel_rejection_of_wrong_difference():
    source = render_operator((-5, 1, -1, 1))
    # P(3)=16, P(2)=1, and P(0) is negative.
    examples = """
example : rdte_check rdte_op 16 3 = true := by decide
example : rdte_check rdte_op 16 2 = false := by decide
example : rdte_check rdte_op (-5) 0 = true := by decide
"""
    def lean(text):
        return subprocess.run(["lean", "--stdin", "-j", "1", "-M", "512"],
                              input=text, capture_output=True, encoding="utf-8", timeout=20)
    assert lean(source + examples).returncode == 0
    corrupted = source.replace("rdte_eval (x + 1)", "rdte_eval (x + 2)")
    assert corrupted != source and lean(corrupted).returncode != 0


@pytest.mark.parametrize("bad", [
    (), (1, 1), (1,)*9, (0, 1, 0), (0, 1, -1), (0, False, 1), (0, 1.0, 1),
    (1_000_001, 0, 1), (-1_000_001, 0, 1), (0, "#eval 1", 1), "123", None,
    # The first two inputs collide. The last polynomial is injective but its
    # forward difference 1 - n + 3*n² is outside this sufficient certificate.
    (0, -1, 1), (0, 2, -2, 1),
])
def test_malformed_or_unsupported_coefficients_never_reach_lean(bad, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected process"))
    with pytest.raises(ValueError):
        render_operator(bad)
    assert verify_operator(bad)["status"] == "INVALID_INPUT"


def test_unrelated_audit_cannot_verify_the_operator(monkeypatch):
    def unrelated(*args, **kwargs):
        return subprocess.CompletedProcess([], 0, "'rdte_identity' depends on axioms: [propext]", "")
    monkeypatch.setattr(subprocess, "run", unrelated)
    assert verify_operator((1, 0, 1))["status"] == "AUDIT_FAILED"
