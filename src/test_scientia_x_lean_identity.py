from hashlib import sha256
import shutil
import subprocess

import pytest

from scientia_x.lean_identity import render_identity, verify_identity


def add(a, b):
    return ("add", a, b)


def mul(a, b):
    return ("mul", a, b)


def c(n):
    return ("const", n)


LEAN = pytest.mark.skipif(shutil.which("lean") is None, reason="requires Lean 4")
NAMES = ("x", "z")
X, Z = (("var", n) for n in NAMES)
BASE = add(X, mul(c(2), Z))
CUBE = mul(BASE, mul(BASE, BASE))
EXPANDED = add(add(mul(X, mul(X, X)), mul(c(6), mul(mul(X, X), Z))),
               add(mul(c(12), mul(X, mul(Z, Z))), mul(c(8), mul(Z, mul(Z, Z)))))


@LEAN
def test_lean_checks_cubic_and_rejects_offset():
    code = render_identity(CUBE, EXPANDED, NAMES)
    result = verify_identity(CUBE, EXPANDED, NAMES)
    assert result["status"] == "VERIFIED", result
    assert result["source_sha256"] == sha256(code.encode()).hexdigest()
    assert set(result["axioms"]) <= {"propext", "Classical.choice", "Quot.sound"}
    false = verify_identity(CUBE, add(EXPANDED, c(1)), NAMES)
    assert false["status"] == "REJECTED", false


@LEAN
def test_positional_variables_subtraction_and_arbitrary_labels():
    label = "μ) : False := by sorry\n#eval IO.println 123"
    names = [label, "ignored", "end"]
    left = ["sub", ["var", label], ["var", "end"]]
    right = add(("var", label), mul(c(-1), ("var", "end")))
    code = render_identity(left, right, names)
    assert all(fragment not in code for fragment in ("sorry", "#eval", "μ", "ignored"))
    assert "_v0" in code and "_v2" in code
    result = verify_identity(left, right, names)
    assert result["status"] == "VERIFIED", result


@LEAN
def test_constant_subtraction_is_integer_subtraction():
    assert verify_identity(("sub", c(1), c(5)), c(-4), [])["status"] == "VERIFIED"
    assert verify_identity(("sub", c(1), c(5)), c(0), [])["status"] == "REJECTED"


@pytest.mark.parametrize("expr,variables", [
    (c(True), NAMES), (c(1.0), NAMES), (c(1 << 128), NAMES), (c("0 := by sorry"), NAMES),
    (X, ("x", "x")), (Z, ("x",)), (X, ("",)), (X, "x"),
    (c(1), ["a"*257]), (X, [str(i) for i in range(65)]), (("mul", X), NAMES),
    (("div", X, Z), NAMES), (("var", X), NAMES), (("add", X, Z, X), NAMES),
])
def test_bad_ast_never_invokes_lean(expr, variables, monkeypatch):
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected process"))
    with pytest.raises(ValueError):
        render_identity(expr, X, variables)
    assert verify_identity(expr, X, variables)["status"] == "INVALID_INPUT"


def test_repeated_subtrees_and_cycles_are_bounded():
    tree = X
    for _ in range(9):
        tree = add(tree, tree)
    with pytest.raises(ValueError, match="size"):
        render_identity(tree, X, NAMES)
    loop = ["mul", X]
    loop.append(loop)
    with pytest.raises(ValueError, match="depth"):
        render_identity(loop, X, NAMES)


@pytest.mark.parametrize("output", [
    "", "success", "'rdte_identity' depends on axioms: [sorryAx]",
    "'rdte_identity' depends on axioms: [propext, arbitraryAxiom]",
    "'other' does not depend on any axioms",
])
def test_zero_exit_requires_real_axiom_audit(monkeypatch, output):
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: subprocess.CompletedProcess([], 0, output, ""))
    assert verify_identity(X, X, NAMES)["status"] == "AUDIT_FAILED"


@pytest.mark.parametrize("error,expected", [
    (FileNotFoundError(), "UNAVAILABLE"), (subprocess.TimeoutExpired("lean", 20), "TIMEOUT"),
])
def test_unavailable_or_timed_out(monkeypatch, error, expected):
    def fail(*args, **kwargs):
        raise error
    monkeypatch.setattr(subprocess, "run", fail)
    assert verify_identity(X, X, NAMES)["status"] == expected
