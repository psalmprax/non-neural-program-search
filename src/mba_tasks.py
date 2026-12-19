"""Study 34, part 2: seeded tasks for proof-carrying synthesis.

A task hides a short 64-bit program (the planted target: 1 to 3 lines of voc_b64) inside a longer expression made
with mixed boolean-arithmetic (MBA) identities, which hold for every input modulo 2^64. The specification is that
expression, given as a Python function, a Z3 formula and a C function (for clang). When a task is made, Z3 proves
the planted target equal to the specification, so every task has a known solution of `target_lines` lines.
superopt.py's loop sees only input/output examples and Z3's answers, never the expression; the expression is what
a compiler, or a language model, would have to see through.

    make_tasks(seed, n, nin_choices=(1, 2), lines=(1, 2, 3), rewrites=(2, 4))  ->  tasks in superopt.py's form,
    plus "target" (voc_b64 program), "target_lines", "target_text", "spec" (C expression), "spec_ops", "c".
"""
import random

import voc_b64 as V

s64 = V.s64
BIN = {"add": lambda a, b: a + b, "sub": lambda a, b: a - b, "mul": lambda a, b: a * b,
       "and": lambda a, b: a & b, "or": lambda a, b: a | b, "xor": lambda a, b: a ^ b}
UN = {"not": lambda a: ~a, "neg": lambda a: -a}
C_OP = {"add": "+", "sub": "-", "mul": "*", "and": "&", "or": "|", "xor": "^"}

# MBA identities, each true for all a, b modulo 2^64 (test_mba_tasks.py proves each with Z3).
RULES = {
    "add": [lambda a, b: ("add", ("xor", a, b), ("mul", ("c", 2), ("and", a, b))),
            lambda a, b: ("add", ("or", a, b), ("and", a, b))],
    "sub": [lambda a, b: ("sub", ("xor", a, b), ("mul", ("c", 2), ("and", ("not", a), b))),
            lambda a, b: ("add", ("add", a, ("not", b)), ("c", 1))],
    "xor": [lambda a, b: ("sub", ("or", a, b), ("and", a, b))],
    "or": [lambda a, b: ("add", ("xor", a, b), ("and", a, b)),
           lambda a, b: ("add", ("and", a, ("not", b)), b)],
    "and": [lambda a, b: ("sub", ("add", a, b), ("or", a, b))],
    "not": [lambda a: ("sub", ("neg", a), ("c", 1))],
    "neg": [lambda a: ("add", ("not", a), ("c", 1))],
}

# voc_b64 operations a target may use, and the expression each one is.
TARGET_OPS = {
    "NOT": (1, lambda a: ("not", a)), "NEG": (1, lambda a: ("neg", a)),
    "INC": (1, lambda a: ("add", a, ("c", 1))), "DEC": (1, lambda a: ("sub", a, ("c", 1))),
    "SHL1": (1, lambda a: ("add", a, a)),
    "AND": (2, lambda a, b: ("and", a, b)), "OR": (2, lambda a, b: ("or", a, b)),
    "XOR": (2, lambda a, b: ("xor", a, b)), "ANDN": (2, lambda a, b: ("and", a, ("not", b))),
    "ADD": (2, lambda a, b: ("add", a, b)), "SUB": (2, lambda a, b: ("sub", a, b)),
}
# MUL is left out: in development Z3 could not prove a 64-bit product of variables hidden by MBA within 20 s
# ("unknown"), and superopt.py's final proof uses the same solver, so such tasks would measure Z3, not the search.


def evaluate(e, xs):
    """Exact integer evaluation; every operation used commutes with reduction modulo 2^64."""
    kind = e[0]
    if kind == "x":
        return xs[e[1]]
    if kind == "c":
        return e[1]
    if kind in UN:
        return UN[kind](evaluate(e[1], xs))
    return BIN[kind](evaluate(e[1], xs), evaluate(e[2], xs))


def to_z3(e, xs):
    import z3
    kind = e[0]
    if kind == "x":
        return xs[e[1]]
    if kind == "c":
        return z3.BitVecVal(e[1], xs[0].sort())
    if kind in UN:
        return UN[kind](to_z3(e[1], xs))
    return BIN[kind](to_z3(e[1], xs), to_z3(e[2], xs))


def to_c(e):
    kind = e[0]
    if kind == "x":
        return f"x{e[1]}"
    if kind == "c":
        return f"{e[1]}ull"
    if kind == "not":
        return f"(~{to_c(e[1])})"
    if kind == "neg":
        return f"(0ull - {to_c(e[1])})"
    return f"({to_c(e[1])} {C_OP[kind]} {to_c(e[2])})"


def n_ops(e):
    return 0 if e[0] in ("x", "c") else 1 + sum(n_ops(k) for k in e[1:])


def _paths(e, path=()):
    """Paths to nodes that have an MBA rule, in pre-order."""
    out = [path] if e[0] in RULES else []
    if e[0] not in ("x", "c"):
        for i, k in enumerate(e[1:], start=1):
            out += _paths(k, path + (i,))
    return out


def _replace(e, path, new):
    if not path:
        return new
    i = path[0]
    return e[:i] + (_replace(e[i], path[1:], new),) + e[i + 1:]


def _get(e, path):
    for i in path:
        e = e[i]
    return e


def obfuscate(e, k, rng):
    """Apply k MBA rewrites at random nodes; nodes made by earlier rewrites can be rewritten again."""
    for _ in range(k):
        paths = _paths(e)
        if not paths:
            break
        p = rng.choice(paths)
        node = _get(e, p)
        e = _replace(e, p, rng.choice(RULES[node[0]])(*node[1:]))
    return e


def _random_target(nin, lines, rng):
    """A voc_b64 program of `lines` lines where each line uses the one before (no dead code), and its expression."""
    names = list(TARGET_OPS)
    while True:
        env, exprs, prog = list(range(nin)), [("x", i) for i in range(nin)], []
        for k in range(lines):
            name = rng.choice(names)
            arity, build = TARGET_OPS[name]
            pool = list(range(nin + k))
            args = [nin + k - 1] if k else [rng.randrange(nin)]
            args += [rng.choice(pool) for _ in range(arity - 1)]
            rng.shuffle(args)
            prog.append((V.NAMES.index(name), args))
            exprs.append(build(*[exprs[a] for a in args]))
        used = {a for _, args in prog for a in args}
        if all(i in used for i in range(nin)):
            return prog, exprs[-1]


def _run(prog, ins):
    env = list(ins)
    for f, args in prog:
        env.append(V.apply(f, [env[a] for a in args]))
    return env[-1]


def _text(prog, nin):
    names = [f"x{i}" for i in range(nin)] + [f"t{k}" for k in range(len(prog))]
    return "; ".join(f"{names[nin + k]} = {V.NAMES[f]}({', '.join(names[a] for a in args)})"
                     for k, (f, args) in enumerate(prog))


def _probe(nin, rng, n=48):
    special = [0, 1, -1, 2, -2, 1 << 63, (1 << 63) - 1, 0x5555555555555555, 0xFF]
    vals = [s64(v) for v in special] + [s64(rng.getrandbits(64)) for _ in range(n)]
    return [tuple(rng.choice(vals) for _ in range(nin)) for _ in range(n)]


def _prove_equal(nin, a_z3, b_z3, timeout_ms=20000):
    import z3
    ctx = z3.Context()
    xs = [z3.BitVec(f"x{i}", 64, ctx) for i in range(nin)]
    s = z3.Solver(ctx=ctx)
    s.set("timeout", timeout_ms)
    s.add(a_z3(xs) != b_z3(xs))
    return str(s.check())


def make_tasks(seed, n, nin_choices=(1, 2), lines=(1, 2, 3), rewrites=(2, 4)):
    """n tasks from `seed`; make_tasks.skipped counts candidates dropped because Z3 returned unknown."""
    make_tasks.skipped = 0
    rng = random.Random(seed)
    tasks, seen = [], set()
    while len(tasks) < n:
        nin = rng.choice(nin_choices)
        L = rng.choice(lines)
        prog, target = _random_target(nin, L, rng)
        probe = _probe(nin, rng)
        outs = tuple(_run(prog, p) for p in probe)
        if len(set(outs)) == 1 or any(outs == tuple(p[i] for p in probe) for i in range(nin)):
            continue                                   # constant or an input: nothing to find
        if (nin, outs) in seen:
            continue                                   # the same function as an earlier task
        spec = obfuscate(target, rng.randint(*rewrites), rng)
        py = (lambda e: lambda *xs: s64(evaluate(e, xs)))(spec)
        zf = (lambda e: lambda *xs: to_z3(e, list(xs)))(spec)
        tz = (lambda p: lambda xs: _target_z3(p, xs))(prog)
        if any(py(*p) != o for p, o in zip(probe, outs)):
            raise AssertionError(f"MBA rewrite broke task {len(tasks)} of seed {seed}")
        status = _prove_equal(nin, lambda xs: zf(*xs), tz)
        if status == "unknown":
            make_tasks.skipped += 1                    # Z3 could not settle it: not a task with a known proof
            continue
        if status != "unsat":
            raise AssertionError(f"MBA rewrite broke task {len(tasks)} of seed {seed} (Z3: {status})")
        seen.add((nin, outs))
        args = ", ".join(f"uint64_t x{i}" for i in range(nin))
        tasks.append({"id": f"S{seed}-{len(tasks):03d}", "what": "planted: " + _text(prog, nin), "nin": nin,
                      "py": py, "z3": zf, "target": prog, "target_lines": L, "target_text": _text(prog, nin),
                      "spec": to_c(spec), "spec_ops": n_ops(spec),
                      "c": f"#include <stdint.h>\nuint64_t f({args}) {{ return {to_c(spec)}; }}\n"})
    return tasks


def _target_z3(prog, xs):
    ops = V.z3_ops()
    env = list(xs)
    for f, args in prog:
        env.append(ops[V.NAMES[f]](*[env[a] for a in args]))
    return env[-1]
