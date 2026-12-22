"""Finite models of laws of one binary operation, and countermodels of implications between them, beyond size 6.

Two searches, both with budgets counted in steps and never in seconds, so that an answer does not depend on the machine's load:

* sat_search: every table of one size. Table cells and subterms are one-hot, decided by Z3's finite-domain solver, with the
  least-number symmetry breaking (an element not mentioned yet is interchangeable with every other such element).
* symmetric_search: src/symsearch (C), every table of one size that has an assumed automorphism, given by its cycle lengths. n cells
  and not n^2 are free when the automorphism is one n-cycle. Linear models a*x + b*y over a field of n elements have the cycles
  (1, n-1): multiplication by a generator fixes 0 and permutes the rest. "EXHAUSTED" there says nothing about other tables.

find dovetails both over sizes without being told one. Every table is checked by plain evaluation before it is returned. Laws are
("forall", variables, ("eq", term, term)) with the operation "mul", as etp_laws.parse_law reads them.
"""
from __future__ import annotations

import itertools
import os
import re
import subprocess
import tempfile
from typing import Any, Iterable

import etp_laws as E

SYMSEARCH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "symsearch", "symsearch")
SAT_MAX_CLAUSES = 6_000_000


class FinderError(ValueError):
    pass


# ------------------------------------------------------------------------------------------------ laws
def names(f: tuple) -> list[str]:
    return [v if isinstance(v, str) else v[0] for v in f[1]]


def holds(f: tuple, table, n: int) -> bool:
    def ev(t, env):
        return env[t[1]] if t[0] == "var" else table[ev(t[2][0], env) * n + ev(t[2][1], env)]
    vs = names(f)
    return all(ev(f[2][1], env) == ev(f[2][2], env) for env in (dict(zip(vs, x)) for x in itertools.product(range(n), repeat=len(vs))))


def prefix(f: tuple) -> str:
    letter = {v: chr(97 + i) for i, v in enumerate(names(f))}

    def t(x):
        return letter[x[1]] if x[0] == "var" else "*" + t(x[2][0]) + t(x[2][1])
    return t(f[2][1]) + "=" + t(f[2][2])


def _count(t, v) -> int:
    return int(t[1] == v) if t[0] == "var" else sum(_count(x, v) for x in t[2])


def latin(premises: Iterable[tuple]) -> tuple[bool, bool]:
    """(rows, columns): whether some premise forces every row (column) of every FINITE model to be a permutation. For x = T(x, ...):
    the outermost operation is onto, and the innermost one around a single x is one to one; on a finite set either makes it both."""
    rows = cols = False
    for f in premises:
        for x, t in ((f[2][1], f[2][2]), (f[2][2], f[2][1])):
            if x[0] != "var" or t[0] == "var":
                continue
            other = lambda s: s[0] == "var" and s[1] != x[1]
            rows |= other(t[2][0])
            cols |= other(t[2][1])
            if _count(t, x[1]) == 1:
                while t[0] != "var":
                    a, b = t[2]
                    if b == x:
                        rows |= other(a)
                    if a == x:
                        cols |= other(b)
                    t = a if _count(a, x[1]) else b
    return rows, cols


def _checked(table, premises, conclusion, n):
    if len(table) != n * n or not all(holds(f, table, n) for f in premises) or (conclusion is not None and holds(conclusion, table, n)):
        raise FinderError("a search returned a table that is not what was asked for")
    return table


# ------------------------------------------------------------------------------------------------ every table of one size
def sat_search(premises: list[tuple], conclusion: tuple | None, n: int, steps: int, *, seed: int = 0, symmetry: bool = True) -> dict[str, Any]:
    """FOUND with a table, NONE (the solver's word: no proof is kept), LIMIT, or TOO_LARGE. steps is Z3's rlimit."""
    import z3
    R, clauses = range(n), 0
    ctx = z3.Context()                                               # the step counter is per context: start it at zero
    s = z3.SolverFor("QF_FD", ctx=ctx)
    s.set("rlimit", steps)
    s.set("random_seed", seed)
    ids = itertools.count()

    def add(*lits):
        nonlocal clauses
        clauses += 1
        if clauses > SAT_MAX_CLAUSES:
            raise MemoryError
        s.add(z3.Or(list(lits)) if len(lits) != 1 else lits[0])

    def onehot():
        k = next(ids)
        v = [z3.Bool(f"v{k}_{c}", ctx) for c in R]
        add(*v)
        for a, b in itertools.combinations(v, 2):
            add(z3.Not(a), z3.Not(b))
        return v
    try:
        mul = [[onehot() for _ in R] for _ in R]
        rows, cols = latin(premises)
        for on, line in ((rows, lambda a, b: mul[a][b]), (cols, lambda a, b: mul[b][a])):
            if on:
                for a, c in itertools.product(R, R):
                    add(*[line(a, b)[c] for b in R])
                    for b, d in itertools.combinations(R, 2):
                        add(z3.Not(line(a, b)[c]), z3.Not(line(a, d)[c]))
        memo: dict = {}

        def value(t, env):
            """An element (int) or a one-hot vector, with a key that names it."""
            if t[0] == "var":
                return env[t[1]]
            (x, kx), (y, ky) = value(t[2][0], env), value(t[2][1], env)
            k = (kx, ky)
            if k not in memo:
                if isinstance(x, int) and isinstance(y, int):
                    memo[k] = mul[x][y]
                else:
                    r = onehot()
                    for a in ([x] if isinstance(x, int) else R):
                        for b in ([y] if isinstance(y, int) else R):
                            pre = ([] if isinstance(x, int) else [z3.Not(x[a])]) + ([] if isinstance(y, int) else [z3.Not(y[b])])
                            for c in R:
                                add(*pre, z3.Not(mul[a][b][c]), r[c])
                    memo[k] = r
            return memo[k], k

        def equal(l, r):
            if isinstance(l, int) and isinstance(r, int):
                if l != r:
                    add(z3.BoolVal(False, ctx))
            elif isinstance(l, int) or isinstance(r, int):
                add((r if isinstance(l, int) else l)[l if isinstance(l, int) else r])
            else:
                for c in R:
                    add(z3.Not(l[c]), r[c])
        for f in premises:
            for vs in itertools.product(R, repeat=len(names(f))):
                env = {v: (a, a) for v, a in zip(names(f), vs)}
                equal(value(f[2][1], env)[0], value(f[2][2], env)[0])
        order = []                                                   # (elements already named, one-hot value), first to last
        if conclusion is not None:
            env = {v: (onehot(), "free " + v) for v in names(conclusion)}
            l, r = value(conclusion[2][1], env)[0], value(conclusion[2][2], env)[0]
            for c in R:
                add(z3.Not(l[c]), z3.Not(r[c]))
            order += [(-1, env[v][0]) for v in names(conclusion)]
        order += [(max(a, b), mul[a][b]) for a, b in sorted(itertools.product(R, R), key=lambda p: (max(p), p))]
        if symmetry:
            used = None                                              # used[k]: some value so far is at least k
            for named, v in order:
                for c in range(named + 2, n):                        # c is new here only if c - 1 has been mentioned
                    add(z3.Not(v[c]), *([used[c - 1]] if used else []))
                new = [z3.Bool(f"u{next(ids)}", ctx) for _ in R]
                for k in R:
                    add(z3.Not(new[k]), *v[k:], *([used[k]] if used else []))
                used = new
    except MemoryError:
        return {"verdict": "TOO_LARGE", "n": n, "steps": 0}
    got = s.check()
    st = s.statistics()
    spent = int(st.get_key_value("rlimit count")) if "rlimit count" in st.keys() else None
    if got == z3.unknown:
        return {"verdict": "LIMIT", "n": n, "steps": spent}
    if got == z3.unsat:
        return {"verdict": "NONE", "n": n, "steps": spent}
    m = s.model()
    table = [next(c for c in R if z3.is_true(m.eval(mul[a][b][c], model_completion=True))) for a in R for b in R]
    return {"verdict": "FOUND", "n": n, "steps": spent, "table": _checked(table, premises, conclusion, n)}


# ------------------------------------------------------------------------------------------------ one assumed automorphism
def cycle_types(n: int, max_fixed: int = 2) -> list[tuple[int, ...]]:
    """Automorphisms to assume at size n: k cycles of one length and at most max_fixed fixed elements, fewest free cells first."""
    out = {}
    for d in range(2, n + 1):
        for k in range(1, n // d + 1):
            fixed = n - k * d
            if fixed <= max_fixed:
                out[(1,) * fixed + (d,) * k] = (k * k * d + 2 * k * fixed + fixed * fixed, -d)
    return sorted(out, key=lambda t: out[t])


def symmetric_search(premises: list[tuple], conclusion: tuple | None, cycles: tuple[int, ...], checks: int, *, seed: int = 0,
                     binary: str = SYMSEARCH) -> dict[str, Any]:
    """FOUND, EXHAUSTED (no table with this automorphism), LIMIT, or TOO_LARGE. checks: laws evaluated at one assignment."""
    n = sum(cycles)
    rows, cols = latin(premises)
    cmd = [binary, str(n), ",".join(map(str, cycles)), str(checks), str(seed), str(int(rows)), str(int(cols)),
           "-" if conclusion is None else prefix(conclusion), *map(prefix, premises)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise FinderError(r.stderr.strip() or f"symsearch ended with {r.returncode}")
    out = r.stdout.split("\n")
    res = {"verdict": out[0], "n": n, "cycles": list(cycles), "steps": int(out[1])}
    if out[0] == "FOUND":
        res["table"] = _checked([int(x) for x in out[2].split()], premises, conclusion, n)
    return res


# ------------------------------------------------------------------------------------------------ without being told a size
def find(premises: list[tuple], conclusion: tuple | None = None, *, max_size: int = 30, sat_sizes: int = 8, sat_steps: int = 50_000_000,
         rounds: tuple[int, ...] = (100_000, 3_000_000, 100_000_000), forbidden: frozenset[str] = frozenset(), log=None) -> dict[str, Any]:
    """The smallest sizes completely (sat_search up to sat_sizes), then rounds of growing budgets over every size and assumed
    automorphism. Reports everything that was tried. forbidden: keys of laws this call must refuse (a sealed test)."""
    for f in premises + ([conclusion] if conclusion is not None else []):
        if E.key(f) in forbidden or E.key(E.dual(f)) in forbidden:
            raise FinderError("this law belongs to a sealed test")
    tried: list[dict] = []

    def note(r, how):
        tried.append({"how": how, **{k: v for k, v in r.items() if k != "table"}})
        if log:
            log(tried[-1])
        return r["verdict"] == "FOUND"
    for n in range(2, sat_sizes + 1):
        r = sat_search(premises, conclusion, n, sat_steps)
        if note(r, "sat"):
            return {"found": r, "tried": tried}
    closed = {t["n"] for t in tried if t["verdict"] == "NONE"}
    jobs = [c for n in range(2, max_size + 1) if n not in closed for c in cycle_types(n)]
    for k, checks in enumerate(rounds):
        left = []
        for c in jobs:
            r = symmetric_search(premises, conclusion, c, checks, seed=k)
            if note(r, "symmetric"):
                return {"found": r, "tried": tried}
            if r["verdict"] == "LIMIT":
                left.append(c)
        jobs = left
    return {"found": None, "tried": tried}


# ------------------------------------------------------------------------------------------------ Lean
def lean_text(premises: list[tuple], conclusion: tuple | None, table, n: int) -> str:
    """A file for plain Lean 4: the table as one number in base n, and the claims as theorems decided by the kernel (no
    native_decide, so no compiler is trusted). Without a conclusion the last theorem says that the model has two elements."""
    code = sum(v * n**i for i, v in enumerate(table))

    def t(x):
        return x[1] if x[0] == "var" else f"op ({t(x[2][0])}) ({t(x[2][1])})"
    letter = lambda f: {v: f"x{i}" for i, v in enumerate(names(f))}

    def rename(x, m):
        return ("var", m[x[1]]) if x[0] == "var" else ("app", "mul", tuple(rename(a, m) for a in x[2]))

    def claim(f):
        m = letter(f)
        return f"∀ {' '.join(m.values())} : Fin {n}, {t(rename(f[2][1], m))} = {t(rename(f[2][2], m))}"
    out = [f"def table : Nat := {code}", f"def op (a b : Fin {n}) : Fin {n} := ⟨table / {n} ^ (a.val * {n} + b.val) % {n}, Nat.mod_lt _ (by decide)⟩"]
    out += [f"theorem premise{i} : {claim(f)} := by decide +kernel" for i, f in enumerate(premises)]
    last = f"¬ ({claim(conclusion)})" if conclusion is not None else f"¬ ∀ a b : Fin {n}, a = b"
    out += [f"theorem breaks : {last} := by decide +kernel"]
    out += [f"#print axioms {x}" for x in [f"premise{i}" for i in range(len(premises))] + ["breaks"]]
    return "\n".join(out) + "\n"


def certify(premises: list[tuple], conclusion: tuple | None, table, n: int, lean: str, seconds: int = 1_800) -> tuple[bool, str]:
    """Whether Lean's kernel accepts it, using no axiom beyond Lean's own three."""
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "Check.lean"), "w", encoding="utf-8") as f:
            f.write(lean_text(premises, conclusion, table, n))
        try:
            r = subprocess.run([lean, "Check.lean"], cwd=tmp, capture_output=True, text=True, timeout=seconds)
        except subprocess.TimeoutExpired:
            return False, f"lean did not finish in {seconds} s"
    said = re.findall(r"^'(\w+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])", r.stdout, re.M)
    used = {a.strip() for _, g in said for a in g.split(",") if a.strip()}
    want = [f"premise{i}" for i in range(len(premises))] + ["breaks"]
    ok = r.returncode == 0 and [x for x, _ in said] == want and used <= {"propext", "Classical.choice", "Quot.sound"}
    return ok, f"axioms {sorted(used)}" if ok else (r.stdout + r.stderr)[-400:]
