"""Translate bounded integer ASTs and ask a local Lean 4 kernel to check them.

Only the generated theorem enters Lean. Variable labels are positional and
no user text is inserted. REJECTED means the tactic failed to prove the goal,
which alone is not a disproof. The Lean executable and its core are trusted.
"""

from hashlib import sha256
import re
import subprocess


_OPS = {"add": "+", "sub": "-", "mul": "*"}
_STANDARD = {"propext", "Classical.choice", "Quot.sound"}


def render_identity(program, reference, variables) -> str:
    """Standalone proof over Int using core Lean's polynomial normalization."""
    if (type(variables) not in (tuple, list) or len(variables) > 64
            or any(type(n) is not str or not 1 <= len(n) <= 256 for n in variables)
            or len(set(variables)) != len(variables)):
        raise ValueError("expected at most 64 distinct bounded variable names")
    symbols = {name: f"_v{i}" for i, name in enumerate(variables)}
    nodes = 0

    def emit(expr, depth=1):
        nonlocal nodes
        nodes += 1
        if nodes > 512 or depth > 64:
            raise ValueError("identity exceeds size or depth limit")
        if (type(expr) not in (list, tuple) or len(expr) not in (2, 3)
                or type(expr[0]) is not str or len(expr[0]) > 5):
            raise ValueError("invalid polynomial expression")
        op = expr[0]
        if len(expr) == 2:
            value = expr[1]
            if op == "var" and type(value) is str and len(value) <= 256 and value in symbols:
                return symbols[value]
            if op == "const" and type(value) is int and value.bit_length() <= 128:
                # A literal-only subtraction must not default to truncated Nat subtraction.
                return f"({value} : Int)"
        elif op in _OPS:
            left, right = emit(expr[1], depth + 1), emit(expr[2], depth + 1)
            return f"({left} {_OPS[op]} {right})"
        raise ValueError("unsupported term, unbound variable or invalid integer")

    binders = f" ({' '.join(symbols.values())} : Int)" if symbols else ""
    return ("import Init\n"
            "set_option autoImplicit false\n"
            "set_option maxHeartbeats 400000\n"
            f"theorem rdte_identity{binders} :\n"
            f"    {emit(program)} = {emit(reference)} := by\n"
            "  grind\n"
            "#print axioms rdte_identity\n")


def verify_identity(program, reference, variables) -> dict:
    """Require a successful Lean exit and an explicit, allowlisted axiom audit."""
    try:
        source = render_identity(program, reference, variables)
    except ValueError as exc:
        return {"status": "INVALID_INPUT", "detail": str(exc)}
    return _check(source, "rdte_identity")


def _check(source, theorem):
    """Run only internally generated Lean modules and audit their final theorem."""
    digest = sha256(source.encode()).hexdigest()

    def result(status, **extra):
        return dict(status=status, source_sha256=digest, **extra)

    try:
        proc = subprocess.run(
            ["lean", "--stdin", "-j", "1", "-M", "512"], input=source, capture_output=True,
            encoding="utf-8", errors="replace", timeout=20, check=False,
        )
    except subprocess.TimeoutExpired:
        return result("TIMEOUT")
    except OSError:
        return result("UNAVAILABLE")

    output = proc.stdout.strip()
    if proc.returncode:
        message = (proc.stderr.strip() or output)[:512]
        lower = message.lower()
        if "heartbeat" in lower or "timeout" in lower:
            return result("TIMEOUT", detail=message)
        if "memory" in lower or proc.returncode < 0:
            return result("RESOURCE_LIMIT", detail=message)
        if "toolchain" in lower or "unknown module prefix" in lower:
            return result("UNAVAILABLE", detail=message)
        return result("REJECTED", detail=message)

    if output == f"'{theorem}' does not depend on any axioms":
        axioms = []
    else:
        audit = re.fullmatch(rf"'{re.escape(theorem)}' depends on axioms: \[([^\]]+)\]", output)
        if not audit:
            return result("AUDIT_FAILED")
        axioms = [a.strip() for a in audit[1].split(",")]
    if not set(axioms) <= _STANDARD:
        return result("AUDIT_FAILED")
    return result("VERIFIED", axioms=sorted(axioms))
