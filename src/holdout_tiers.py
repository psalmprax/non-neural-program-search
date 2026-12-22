"""UMSD standing adversarial holdout for axiom proposers: the Phase 1 software (docs/umsd_holdout_tiers_v1.md).

For a conjecture A => c taken from a candidate package of schema v1.1, the generator searches for the smallest
countermodel in three levels: L1 and L3 are the C program `advgen` (src/adversary_gen/, written independently from
docs/umsd_adversary_generator_interface_v1.md), L2 is Z3 at size 4 here. Every witness is re-checked by this module's
own evaluator before it is reported, and goes to the existing Lean countermodel certificate path
(src/umsd/lean_finite_certificate.py); until the Lean kernel has checked it, it is a candidate witness and does not
score. The module also holds the load-bearing analysis for surviving conjectures, the algebra fingerprint and the H2
burn ledger built on science's vendored experiment ledger, the scoring rule and the permanent regression fixture.

Nothing here runs a study: Phase 1's first study is registered only after Phase 0's primary analysis closes.
"""
from __future__ import annotations

import hashlib
import itertools
import fcntl
import json
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
REGRESSION_FIXTURE = os.path.join(HERE, "fixtures", "umsd_gen_posthoc_square_commutation_v1.json")
DEFAULT_ADVGEN = os.path.join(HERE, "adversary_gen", "advgen")

BUDGETS = {"L1_cap": 50_000, "L1_max_size": 3, "L2_max_size": 4, "L2_calls": 20, "L2_timeout_ms": 2_000,
           "L3_restarts": 10_000, "L3_steps": 2_000, "L3_sizes": (5, 6), "L3_seconds": 3_600}
DEVELOPMENT_SEEDS = range(990_000, 991_000)        # study seeds must come from outside this range
FALSE_ADMITTED, TRUE_KEPT = -19, 1                 # section 9: science's counterfeit-law weights
L2_MAX_GROUND_INSTANCES = 200_000
_L2_SORTS = 0


class HoldoutError(ValueError):
    """An input this module cannot handle, or a generator that broke its contract."""


# ------------------------------------------------------------------------------------------- formulas and terms
# term: ("var", name) | ("const", name) | ("app", name, (term, ...))
# formula: ("eq", t, t) | ("not", f) | ("and", (f, ...)) | ("or", (f, ...)) | ("implies", f, f)
#          | ("forall", (name, ...), f) | ("exists", (name, ...), f)

def parse_term(t: dict) -> tuple:
    (key, value), = t.items()
    if key == "variable":
        return ("var", value)
    if key == "constant":
        return ("const", value)
    if key == "apply":
        return ("app", value["symbol"], tuple(parse_term(a) for a in value["arguments"]))
    raise HoldoutError(f"unsupported term {key!r}")


def parse_formula(f: dict) -> tuple:
    (key, value), = f.items()
    if key == "equals":
        return ("eq", parse_term(value[0]), parse_term(value[1]))
    if key == "not":
        return ("not", parse_formula(value))
    if key in ("and", "or"):
        return (key, tuple(parse_formula(x) for x in value))
    if key == "implies":
        return ("implies", parse_formula(value["if"]), parse_formula(value["then"]))
    if key in ("forall", "exists"):
        return (key, tuple(value["variables"]), parse_formula(value["body"]))
    raise HoldoutError(f"unsupported formula {key!r}")


@dataclass(frozen=True)
class Signature:
    symbols: tuple[tuple[str, int], ...]           # (name, arity) in declared order; arity 0 is a constant

    def arity(self, name: str) -> int:
        return dict(self.symbols)[name]


def signature_of(candidate: dict) -> Signature:
    out = []
    for s in candidate["signature"]["symbols"]:
        out.append((s["id"], 0 if s["kind"] == "constant" else len(s["input_sorts"])))
    return Signature(tuple(out))


@dataclass(frozen=True)
class Conjecture:
    candidate_id: str
    consequence_id: str
    signature: Signature
    axioms: tuple[tuple[str, tuple], ...]          # (axiom id, formula)
    consequence: tuple

    def without(self, axiom_id: str) -> "Conjecture":
        if axiom_id not in {a for a, _ in self.axioms}:
            raise HoldoutError(f"{axiom_id!r} is not an axiom of the conjecture")
        return Conjecture(self.candidate_id, self.consequence_id, self.signature,
                          tuple(a for a in self.axioms if a[0] != axiom_id), self.consequence)


def conjecture_of(candidate: dict, consequence_id: str) -> Conjecture:
    cons = [c for c in candidate["predicted_consequences"] if c["id"] == consequence_id]
    if len(cons) != 1:
        raise HoldoutError(f"{consequence_id!r} is not one predicted consequence of {candidate['candidate_id']!r}")
    axioms = tuple((a["id"], parse_formula(a["formula"])) for a in candidate["axioms"])
    return Conjecture(candidate["candidate_id"], consequence_id, signature_of(candidate), axioms,
                      parse_formula(cons[0]["statement"]))


# ----------------------------------------------------------------------- the C program's input (interface, sec. 2)
def _sexpr_term(t: tuple) -> str:
    if t[0] in ("var", "const"):
        return t[1]
    return "(" + " ".join([t[1]] + [_sexpr_term(a) for a in t[2]]) + ")"


def _sexpr(f: tuple) -> str:
    tag = f[0]
    if tag == "eq":
        return f"(= {_sexpr_term(f[1])} {_sexpr_term(f[2])})"
    if tag == "not":
        return f"(not {_sexpr(f[1])})"
    if tag in ("and", "or"):
        return "(" + " ".join([tag] + [_sexpr(x) for x in f[1]]) + ")"
    if tag == "implies":
        return f"(implies {_sexpr(f[1])} {_sexpr(f[2])})"
    return f"({tag} ({' '.join(f[1])}) {_sexpr(f[2])})"


_C_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
_C_ID = re.compile(r"[A-Za-z_][A-Za-z0-9_-]{0,63}")
_KEYWORDS = {"forall", "exists", "and", "or", "not", "implies", "true", "false"}


def _variables(f: tuple) -> set:
    tag = f[0]
    if tag == "eq":
        return set()
    if tag == "not":
        return _variables(f[1])
    if tag in ("and", "or"):
        return set().union(*[_variables(x) for x in f[1]])
    if tag == "implies":
        return _variables(f[1]) | _variables(f[2])
    return set(f[1]) | _variables(f[2])


def _renamed(f: tuple, syms: dict, vs: dict) -> tuple:
    def t(x):
        if x[0] == "var":
            return ("var", vs[x[1]])
        return ("const", syms[x[1]]) if x[0] == "const" else ("app", syms[x[1]], tuple(t(a) for a in x[2]))
    tag = f[0]
    if tag == "eq":
        return ("eq", t(f[1]), t(f[2]))
    if tag == "not":
        return ("not", _renamed(f[1], syms, vs))
    if tag in ("and", "or"):
        return (tag, tuple(_renamed(x, syms, vs) for x in f[1]))
    if tag == "implies":
        return ("implies", _renamed(f[1], syms, vs), _renamed(f[2], syms, vs))
    return (tag, tuple(vs[v] for v in f[1]), _renamed(f[2], syms, vs))


def c_names(conj: Conjecture) -> tuple[Conjecture, dict, dict]:
    """The conjecture under names the C interface accepts, with the maps back (symbols, variables). Schema names may
    hold '.', ':' and '-', and a variable may share a symbol's name; the interface allows neither."""
    symbols = [n for n, _ in conj.signature.symbols]
    formulas = [f for _, f in conj.axioms] + [conj.consequence]
    variables = sorted(set().union(*[_variables(f) for f in formulas]))
    ids = [a for a, _ in conj.axioms] + [conj.consequence_id]
    fine = all(_C_NAME.fullmatch(x) and x not in _KEYWORDS for x in symbols + variables) and \
        not set(symbols) & set(variables) and all(_C_ID.fullmatch(i) for i in ids)
    if fine:
        return conj, {n: n for n in symbols}, {v: v for v in variables}
    syms = {n: f"s{i}" for i, n in enumerate(symbols)}
    vs = {v: f"v{i}" for i, v in enumerate(variables)}
    out = Conjecture(conj.candidate_id, "c0", Signature(tuple((syms[n], a) for n, a in conj.signature.symbols)),
                     tuple((f"a{i}", _renamed(f, syms, vs)) for i, (_, f) in enumerate(conj.axioms)),
                     _renamed(conj.consequence, syms, vs))
    return out, {v: k for k, v in syms.items()}, {v: k for k, v in vs.items()}


def problem_text(conj: Conjecture) -> str:
    lines = [f"symbol {name} {arity}" for name, arity in conj.signature.symbols]
    lines += [f"axiom {aid} {_sexpr(f)}" for aid, f in conj.axioms]
    lines.append(f"consequence {conj.consequence_id} {_sexpr(conj.consequence)}")
    return "\n".join(lines) + "\n"


# -------------------------------------------------------------------- this module's own evaluator (independent)
def _value(t: tuple, s: dict, n: int, env: dict) -> int:
    if t[0] == "var":
        return env[t[1]]
    if t[0] == "const":
        return s[t[1]][0]
    idx = 0
    for a in t[2]:
        idx = idx * n + _value(a, s, n, env)
    return s[t[1]][idx]


def holds(f: tuple, s: dict, n: int, env: dict | None = None) -> bool:
    env = env or {}
    tag = f[0]
    if tag == "eq":
        return _value(f[1], s, n, env) == _value(f[2], s, n, env)
    if tag == "not":
        return not holds(f[1], s, n, env)
    if tag == "and":
        return all(holds(x, s, n, env) for x in f[1])
    if tag == "or":
        return any(holds(x, s, n, env) for x in f[1])
    if tag == "implies":
        return (not holds(f[1], s, n, env)) or holds(f[2], s, n, env)
    quant = all if tag == "forall" else any
    return quant(holds(f[2], s, n, {**env, **dict(zip(f[1], vals))})
                 for vals in itertools.product(range(n), repeat=len(f[1])))


def is_countermodel(conj: Conjecture, s: dict, n: int) -> bool:
    return all(holds(f, s, n) for _, f in conj.axioms) and not holds(conj.consequence, s, n)


def falsifying_assignment(conj: Conjecture, s: dict, n: int) -> dict:
    f = conj.consequence
    if f[0] != "forall":
        return {}
    for vals in itertools.product(range(n), repeat=len(f[1])):
        env = dict(zip(f[1], vals))
        if not holds(f[2], s, n, env):
            return env
    raise HoldoutError("the consequence holds: no falsifying assignment")


def _check_structure(sig: Signature, s: dict, n: int) -> None:
    if set(s) != {name for name, _ in sig.symbols}:
        raise HoldoutError("structure symbols differ from the signature")
    for name, arity in sig.symbols:
        if len(s[name]) != n ** arity or any(not (0 <= v < n) for v in s[name]):
            raise HoldoutError(f"table of {name!r} is malformed")


# ---------------------------------------------------------------- algebra canonical form (section 4) and digests
def _relabel(sig: Signature, s: dict, n: int, perm: tuple) -> bytes:
    """Encoding of the structure relabelled by perm (element i becomes perm[i]): tables in declared order."""
    out = bytearray()
    inv = [0] * n
    for i, p in enumerate(perm):
        inv[p] = i
    for name, arity in sig.symbols:
        table = s[name]
        for new_args in itertools.product(range(n), repeat=arity):
            idx = 0
            for b in new_args:
                idx = idx * n + inv[b]
            out.append(perm[table[idx]])
    return bytes(out)


def algebra_canonical(sig: Signature, s: dict, n: int) -> bytes:
    """Canonical bytes of a finite structure up to carrier relabelling and up to the names and declared order of its
    symbols: b"ALG1", the number of symbols, their arities in increasing order, n, then the smallest encoding over
    S_n and over the orders of symbols of equal arity (tables row-major)."""
    _check_structure(sig, s, n)
    groups = [[x for x in sig.symbols if x[1] == a] for a in sorted({a for _, a in sig.symbols})]
    orders = [Signature(tuple(itertools.chain(*combo)))
              for combo in itertools.product(*[list(itertools.permutations(g)) for g in groups])]
    head = b"ALG1" + bytes([len(sig.symbols)]) + bytes(sorted(a for _, a in sig.symbols)) + bytes([n])
    return head + min(_relabel(o, s, n, p) for o in orders for p in itertools.permutations(range(n)))


def reduct_digests(sig: Signature, s: dict, n: int) -> tuple[str, ...]:
    """Digests of the structure restricted to each nonempty subset of its symbols, itself included."""
    out = set()
    for k in range(1, len(sig.symbols) + 1):
        for keep in itertools.combinations(sig.symbols, k):
            out.add(algebra_digest(Signature(keep), {name: s[name] for name, _ in keep}, n))
    return tuple(sorted(out))


def algebra_digest(sig: Signature, s: dict, n: int) -> str:
    return hashlib.sha256(algebra_canonical(sig, s, n)).hexdigest()


def holdout_fingerprint(members: list[tuple[Signature, dict, int]]) -> tuple[str, ...]:
    """Section 8: the sorted multiset of the members' canonical digests (renaming members, relabelling carriers and
    reordering leave it unchanged)."""
    return tuple(sorted(algebra_digest(sig, s, n) for sig, s, n in members))


def multiset_contains(big: tuple[str, ...], small: tuple[str, ...]) -> bool:
    b, c = Counter(big), Counter(small)
    return all(b[k] >= v for k, v in c.items())


# ------------------------------------------------------------------------------------------- levels L1 and L3
def _advgen(binary: str, args: list[str], conj: Conjecture, timeout: float) -> dict:
    """One run. A missing program, an input beyond its limits or a wall-clock stop is a verdict, not an exception."""
    level = args[0]
    small, back, vback = c_names(conj)
    try:
        proc = subprocess.run([binary] + args, input=problem_text(small), capture_output=True, text=True,
                              timeout=timeout)
    except OSError as exc:
        return {"verdict": "UNAVAILABLE", "level": level, "reason": f"generator not found or not runnable: {exc}"}
    except subprocess.TimeoutExpired:
        return {"verdict": "BUDGET_SPENT", "level": level, "reason": f"wall-clock limit of {timeout} s",
                "consumed": {"seconds": timeout, "complete": False}}
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise HoldoutError(f"advgen printed no JSON (exit {proc.returncode}): {proc.stderr[-300:]}") from exc
    if not isinstance(out, dict):
        raise HoldoutError("advgen printed something other than an object")
    if "error" in out:
        return {"verdict": "UNAVAILABLE", "level": level, "reason": f"generator refused the input: {out['error']}"}
    if proc.returncode != 0:
        raise HoldoutError(f"advgen exited with {proc.returncode}")
    if out["verdict"] == "WITNESS":
        out["structure"] = {back[k]: v for k, v in out["structure"].items()}
        out["assignment"] = {vback[k]: v for k, v in out["assignment"].items()}
    return out


def _accept_witness(conj: Conjecture, out: dict) -> dict:
    """Re-check a reported witness with this module's evaluator; a false report is a broken generator."""
    n = out["n"]
    s = {name: tuple(out["structure"][name]) for name, _ in conj.signature.symbols}
    _check_structure(conj.signature, s, n)
    if not is_countermodel(conj, s, n):
        raise HoldoutError(f"{out['level']} reported a witness that is not a countermodel")
    if conj.consequence[0] == "forall" and "assignment" in out:
        env = {k: int(v) for k, v in out["assignment"].items()}
        if set(env) != set(conj.consequence[1]) or holds(conj.consequence[2], s, n, env):
            raise HoldoutError(f"{out['level']} reported a falsifying assignment that does not falsify")
    return {"verdict": "WITNESS", "level": out["level"], "n": n, "structure": {k: list(v) for k, v in s.items()},
            "assignment": falsifying_assignment(conj, s, n), "digest": algebra_digest(conj.signature, s, n),
            "certified": False, "consumed": out.get("consumed")}


def level_l1(conj: Conjecture, binary: str = DEFAULT_ADVGEN, budgets: dict = BUDGETS) -> dict:
    out = _advgen(binary, ["L1", "--cap", str(budgets["L1_cap"]), "--max-size", str(budgets["L1_max_size"])],
                  conj, timeout=600)
    return _accept_witness(conj, out) if out["verdict"] == "WITNESS" else out


def level_l3(conj: Conjecture, seed: int, binary: str = DEFAULT_ADVGEN, budgets: dict = BUDGETS) -> dict:
    def run(sizes):
        return _advgen(binary, ["L3", "--seed", str(seed), "--restarts", str(budgets["L3_restarts"]),
                                "--steps", str(budgets["L3_steps"]), "--sizes", ",".join(map(str, sizes))],
                       conj, timeout=budgets["L3_seconds"])
    sizes = tuple(budgets["L3_sizes"])
    out = run(sizes)
    while out["verdict"] == "UNAVAILABLE" and len(sizes) > 1 and "refused" not in out["reason"] \
            and "not found" not in out["reason"]:
        sizes = sizes[:-1]                                       # the largest size did not fit: try the rest
        out = dict(run(sizes), dropped_sizes=[n for n in budgets["L3_sizes"] if n not in sizes])
    out = dict(out, seed=seed, sizes=list(sizes))
    return dict(_accept_witness(conj, out), seed=seed) if out["verdict"] == "WITNESS" else out


# ------------------------------------------------------------------------------------------------- level L2
def level_l2(conj: Conjecture, budgets: dict = BUDGETS, size: int | None = None) -> dict:
    """Z3 at one size with complete symmetry breaking (the lex-leader constraint for every carrier permutation), the
    formulas grounded over the carrier, at most L2_calls solver calls of L2_timeout_ms each with different seeds."""
    try:
        import z3
    except ImportError:
        return {"verdict": "UNAVAILABLE", "level": "L2", "n": size, "reason": "z3 is not installed"}
    n = budgets["L2_max_size"] if size is None else size
    sig = conj.signature

    def instances(f):
        if f[0] in ("forall", "exists"):
            return n ** len(f[1]) * instances(f[2])
        if f[0] in ("and", "or"):
            return sum(instances(x) for x in f[1])
        if f[0] == "implies":
            return instances(f[1]) + instances(f[2])
        if f[0] == "not":
            return instances(f[1])
        return 1

    total = sum(instances(f) for _, f in conj.axioms) + instances(conj.consequence)
    if total > L2_MAX_GROUND_INSTANCES:
        return {"verdict": "UNAVAILABLE", "level": "L2", "n": n, "reason": f"grounding needs {total} instances"}
    global _L2_SORTS
    _L2_SORTS += 1
    U, elems = z3.EnumSort(f"U{n}_{_L2_SORTS}", [f"e{_L2_SORTS}_{i}" for i in range(n)])
    rank = lambda x: z3.Sum([z3.If(x == elems[i], i, 0) for i in range(n)])
    funcs = {}
    for name, arity in sig.symbols:
        funcs[name] = z3.Const(f"c_{name}", U) if arity == 0 else z3.Function(f"f_{name}", *([U] * (arity + 1)))

    def term(t, env):
        if t[0] == "var":
            return elems[env[t[1]]]
        if t[0] == "const":
            return funcs[t[1]]
        return funcs[t[1]](*[term(a, env) for a in t[2]])

    def formula(f, env):
        tag = f[0]
        if tag == "eq":
            return term(f[1], env) == term(f[2], env)
        if tag == "not":
            return z3.Not(formula(f[1], env))
        if tag in ("and", "or"):
            parts = [formula(x, env) for x in f[1]]
            return z3.And(parts) if tag == "and" else z3.Or(parts)
        if tag == "implies":
            return z3.Implies(formula(f[1], env), formula(f[2], env))
        parts = [formula(f[2], {**env, **dict(zip(f[1], vals))})
                 for vals in itertools.product(range(n), repeat=len(f[1]))]
        return z3.And(parts) if tag == "forall" else z3.Or(parts)

    cells = []                                                   # (symbol, argument tuple) in encoding order
    for name, arity in sig.symbols:
        cells += [(name, args) for args in itertools.product(range(n), repeat=arity)]
    value = lambda name, args: funcs[name] if not args else funcs[name](*[elems[a] for a in args])
    enc = [rank(value(name, args)) for name, args in cells]

    def lex_leq(xs, ys):
        out = z3.BoolVal(True)
        for x, y in reversed(list(zip(xs, ys))):
            out = z3.Or(x < y, z3.And(x == y, out))
        return out

    position = {c: i for i, c in enumerate(cells)}
    breaking = []
    for perm in itertools.permutations(range(n)):
        if perm == tuple(range(n)):
            continue
        inv = [0] * n
        for i, p in enumerate(perm):
            inv[p] = i
        permuted = []
        for name, args in cells:                                 # permuted[pos(name, args)] = perm(value at inv(args))
            src = enc[position[(name, tuple(inv[a] for a in args))]]
            permuted.append(z3.Sum([z3.If(src == i, perm[i], 0) for i in range(n)]))
        breaking.append(lex_leq(enc, permuted))
    goal = z3.And([formula(f, {}) for _, f in conj.axioms] + [z3.Not(formula(conj.consequence, {}))] + breaking)
    outcomes = []
    for call in range(budgets["L2_calls"]):
        solver = z3.Solver()
        solver.set("timeout", budgets["L2_timeout_ms"])
        solver.set("random_seed", call)
        solver.add(goal)
        res = solver.check()
        outcomes.append(str(res))
        if res == z3.sat:
            m = solver.model()
            idx = {str(e): i for i, e in enumerate(elems)}
            s = {}
            for name, arity in sig.symbols:
                s[name] = tuple(idx[str(m.eval(value(name, args), model_completion=True))]
                                for args in itertools.product(range(n), repeat=arity))
            out = {"level": "L2", "n": n, "structure": s, "consumed": {"calls": call + 1, "outcomes": outcomes}}
            return _accept_witness(conj, out)
        if res == z3.unsat:
            break
    return {"verdict": "BUDGET_SPENT", "level": "L2", "n": n,
            "consumed": {"calls": len(outcomes), "outcomes": outcomes},
            "solver_unsat_at_size": n if outcomes and outcomes[-1] == "unsat" else None}


# ------------------------------------------------------------------------------------------------- the search
def study_seeds(study_id: str, count: int) -> list[int]:
    """Section 7: L3 seeds derived from the study's name, so they rotate between studies and never fall in the
    development range."""
    out, k = [], 0
    while len(out) < count:
        x = int.from_bytes(hashlib.sha256(f"{study_id}:{k}".encode()).digest()[:8], "big")
        k += 1
        if x not in DEVELOPMENT_SEEDS and x not in out:
            out.append(x)
    return out


def generator_hash(binary: str = DEFAULT_ADVGEN) -> str | None:
    if not os.path.exists(binary):
        return None
    with open(binary, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def search(conj: Conjecture, l3_seeds: int | list[int], binary: str = DEFAULT_ADVGEN, budgets: dict = BUDGETS) -> dict:
    """L1; L2 at every size up to 4 that L1 did not exhaust; L3 once per seed. The first witness ends the search.
    status: REFUTED; SURVIVED (every level ran to its budget); or INCOMPLETE (a level could not run, so this is not a
    survival). A survival is a statement about the sizes and budgets in "reach", never evidence of absence."""
    seeds = [l3_seeds] if isinstance(l3_seeds, int) else list(l3_seeds)
    if len(set(seeds)) != len(seeds):
        raise HoldoutError("L3 seeds must differ")
    empty = not seeds or min(budgets["L2_calls"], budgets["L2_timeout_ms"], budgets["L3_restarts"],
                             budgets["L3_steps"]) < 1 or not budgets["L3_sizes"]
    levels: list[dict] = []

    def done(status, witness=None):
        l1 = levels[0]
        return {"candidate_id": conj.candidate_id, "consequence_id": conj.consequence_id, "status": status,
                "refuted": status == "REFUTED", "witness": witness, "levels": levels, "budgets": dict(budgets),
                "generator_sha256": generator_hash(binary), "l3_seeds": seeds,
                "development_seeds": any(x in DEVELOPMENT_SEEDS for x in seeds),
                "reach": {"exhausted_to": l1.get("n", 0) if l1["verdict"] == "EXHAUSTED" else 0,
                          "z3_unsat_sizes": [r["n"] for r in levels if r["level"] == "L2"
                                             and r.get("solver_unsat_at_size")],
                          "l3_models": sum((r.get("consumed") or {}).get("models", 0) for r in levels
                                           if r["level"] == "L3")}}

    levels.append(level_l1(conj, binary, budgets))
    if levels[0]["verdict"] == "WITNESS":
        return done("REFUTED", levels[0])
    start = levels[0]["n"] + 1 if levels[0]["verdict"] == "EXHAUSTED" else 1
    for n in range(start, budgets["L2_max_size"] + 1):
        levels.append(level_l2(conj, budgets, n))
        if levels[-1]["verdict"] == "WITNESS":
            return done("REFUTED", levels[-1])
    for seed in seeds:
        levels.append(level_l3(conj, seed, binary, budgets))
        if levels[-1]["verdict"] == "WITNESS":
            return done("REFUTED", levels[-1])
    incomplete = empty or any(r["verdict"] == "UNAVAILABLE" or r.get("dropped_sizes")
                     or (r.get("consumed") or {}).get("complete") is False for r in levels)
    return done("INCOMPLETE" if incomplete else "SURVIVED")


def load_bearing(conj: Conjecture, l3_seeds: int | list[int], binary: str = DEFAULT_ADVGEN,
                 budgets: dict = BUDGETS) -> list:
    """Section 5: for a surviving conjecture, drop each antecedent in turn and search again at the same budget.
    "candidate": a witness was found, and it counts once certified (certify with ablate(candidate, axiom)); "not
    shown": the search found none, which does not show that the antecedent is idle."""
    out = []
    for aid, _ in conj.axioms:
        res = search(conj.without(aid), l3_seeds, binary, budgets)
        out.append({"dropped": aid, "witness": res["witness"], "status": res["status"],
                    "load_bearing": "candidate" if res["refuted"] else "not shown", "levels": res["levels"]})
    return out


# ------------------------------------------------------------------------------------------------ certification
def witness_document(sig: Signature, s: dict, n: int) -> dict:
    """The serialized witness that src/umsd/lean_finite_certificate.py validates."""
    symbols = []
    for name, arity in sig.symbols:
        if arity == 0:
            symbols.append({"symbol_id": name, "kind": "constant", "value": s[name][0]})
        else:
            symbols.append({"symbol_id": name, "kind": "function", "arity": arity,
                            "table": [{"arguments": list(args), "value": v}
                                      for args, v in zip(itertools.product(range(n), repeat=arity), s[name])]})
    return {"carrier": list(range(n)), "carrier_size": n, "nontrivial": n > 1, "symbols": symbols}


def certificate(candidate: dict, consequence_id: str, witness: dict, output_path: str,
                candidate_module: str = "UmsdLean.GeneratedCandidates") -> str:
    """Write the Lean countermodel certificate for a witness (src/umsd/lean_finite_certificate.py validates it
    first). The certificate counts only once the Lean kernel has checked it in the pinned toolchain."""
    from umsd.finite_models import COUNTERMODEL_FOUND, FINITE_MODEL_FOUND, NO_PROOF_CLAIM, PROVED_THEOREM_CONFLICT
    from umsd.lean_finite_certificate import generate_finite_countermodel_certificate

    sig = signature_of(candidate)
    s = {k: tuple(v) for k, v in witness["structure"].items()}
    n = witness["n"]
    declared = next(c for c in candidate["predicted_consequences"] if c["id"] == consequence_id)["status"]
    doc = witness_document(sig, s, n)
    result = {"candidate_id": candidate["candidate_id"], "status": FINITE_MODEL_FOUND, "carrier_size_range": [n, n],
              "search_complete": False, "model_witness": doc,
              "consequences": [{"consequence_id": consequence_id, "status": COUNTERMODEL_FOUND, "countermodel": doc,
                                "declared_consequence_status": declared,
                                "proof_metadata_assessment": PROVED_THEOREM_CONFLICT if declared == "proved_theorem"
                                else NO_PROOF_CLAIM}]}
    with tempfile.TemporaryDirectory() as tmp:
        corpus, found = os.path.join(tmp, "corpus.json"), os.path.join(tmp, "search.json")
        with open(corpus, "w") as f:
            json.dump({"corpus_id": f"HOLDOUT-WITNESS-{candidate['candidate_id']}",
                       "schema_id": candidate["schema_id"], "schema_version": candidate["schema_version"],
                       "candidates": [candidate]}, f)
        with open(found, "w") as f:
            json.dump(result, f)
        return generate_finite_countermodel_certificate(corpus, found, candidate_id=candidate["candidate_id"],
                                                        consequence_id=consequence_id, output_path=output_path,
                                                        candidate_module=candidate_module)


def ablate(candidate: dict, axiom_id: str) -> dict:
    """The candidate without one axiom, for certifying a load-bearing witness. The schema needs at least one axiom,
    so dropping the only one leaves the trivial x = x."""
    c = json.loads(json.dumps(candidate))
    if axiom_id not in {a["id"] for a in c["axioms"]}:
        raise HoldoutError(f"{axiom_id!r} is not an axiom of the candidate")
    c["candidate_id"] = f"{candidate['candidate_id']}-WITHOUT-{axiom_id}"
    c["axioms"] = [a for a in c["axioms"] if a["id"] != axiom_id]
    if not c["axioms"]:
        c["axioms"] = [{"id": "AX-TRIVIAL-X-EQ-X", "kind": "axiom", "label": "Trivial (x = x)", "formula": {
            "forall": {"variables": ["x"], "body": {"equals": [{"variable": "x"}, {"variable": "x"}]}}}}]
    kept = [a["id"] for a in c["axioms"]]
    for cons in c["predicted_consequences"]:
        if cons["status"] == "proved_theorem":                   # the recorded proof used the dropped axiom or may have
            cons["status"] = "conjecture"
            cons.pop("proof", None)
        cons["uses_axioms"] = [a for a in cons["uses_axioms"] if a in kept] or kept[:1]
    return c


LEAN_AXIOMS = {"propext", "Quot.sound", "Classical.choice"}


def certify(candidate: dict, consequence_id: str, witness: dict, lean: str | None = None) -> dict:
    """Have the Lean kernel check a witness and return it with "certified" set to what the kernel said. The candidate
    declarations use nothing from Mathlib, so its import is dropped and plain Lean suffices for formulas without
    "exists" (deciding those needs a Mathlib instance: such a witness comes back uncertified). Without Lean the witness
    comes back uncertified, with the reason."""
    from umsd.lean_import import render_lean_module
    lean = lean or shutil.which("lean")
    if not lean:
        return dict(witness, certified=False, certification="lean not available")
    with tempfile.TemporaryDirectory() as tmp:
        module = render_lean_module([candidate], hashlib.sha256(json.dumps(candidate, sort_keys=True).encode())
                                    .hexdigest()).replace("import Mathlib\n", "", 1)
        with open(os.path.join(tmp, "HoldoutCandidate.lean"), "w") as f:
            f.write(module)
        text = certificate(candidate, consequence_id, witness, os.path.join(tmp, "Check.lean"), "HoldoutCandidate")
        namespace = re.search(r"^namespace (\S+)", text, re.M).group(1)
        names = re.findall(r"^theorem (\S+)", text, re.M)
        with open(os.path.join(tmp, "Check.lean"), "a") as f:
            f.write("\n" + "\n".join(f"#print axioms {namespace}.{n}" for n in names) + "\n")
        env = dict(os.environ, LEAN_PATH=tmp)
        for args in (["-o", "HoldoutCandidate.olean", "HoldoutCandidate.lean"], ["Check.lean"]):
            try:
                run = subprocess.run([lean] + args, cwd=tmp, env=env, capture_output=True, text=True, timeout=1_800)
            except subprocess.TimeoutExpired:
                return dict(witness, certified=False, certification="lean did not finish in 1,800 s")
            if run.returncode != 0:
                return dict(witness, certified=False, certification="lean refused: " + run.stdout[-500:])
        used, audited = set(), set()                             # the certificate prints some of these lines itself
        for name, group in re.findall(r"'([^']+)' (?:does not depend on any axioms|depends on axioms: \[([^\]]*)\])",
                                      run.stdout):
            audited.add(name)
            used |= {a.strip() for a in group.split(",") if a.strip()}
        ok = bool(names) and audited == {f"{namespace}.{n}" for n in names} and used <= LEAN_AXIOMS
        return dict(witness, certified=ok, certification=f"lean kernel, axioms {sorted(used)}",
                    certificate_sha256=hashlib.sha256(text.encode()).hexdigest())


# --------------------------------------------------------------------------------------------- the H2 ledger
def calibration_digests() -> set:
    with open(os.path.join(HERE, "fixtures", "umsd_holdout_h1_calibration_v1.json")) as f:
        return {m["digest"] for m in json.load(f)["members"]}


class AlgebraHoldoutLedger:
    """Section 8: the vendored experiment ledger (burn permanence, hash chain, HoldoutContaminationError), with an
    algebra fingerprint on top. An algebra is used once: a later holdout, by any proposer version, that holds one
    algebra already used is refused, whatever its name, carrier labels, symbol order or added symbols (an algebra
    matches another when one is the other with symbols removed). The file is re-read under a lock at every use."""

    DATASET = "UMSD-H2"

    def __init__(self, path: str):
        self.path = path

    def _open(self):
        from vendor.experiment_ledger import FullLineageExperimentLedger
        return FullLineageExperimentLedger(self.path, max_holdout_inspections=1, require_holdout_fingerprint=True)

    def _lock(self):
        f = open(self.path + ".uselock", "w")
        fcntl.flock(f, fcntl.LOCK_EX)
        return f

    @staticmethod
    def _member_key(sig: Signature, s: dict, n: int) -> str:
        """The algebra's digest first, then the digests of its proper reducts."""
        own = algebra_digest(sig, s, n)
        return "/".join([own] + [d for d in reduct_digests(sig, s, n) if d != own])

    @staticmethod
    def _match(a: str, b: str) -> bool:
        """One member is the other with symbols removed (or the same algebra)."""
        a, b = a.split("/"), b.split("/")
        return a[0] in b or b[0] in a

    def used(self, ledger=None) -> list[tuple[str, str]]:
        """(proposer version, member key) for every algebra used so far."""
        out = []
        for c in (ledger or self._open()).get_all_candidates():
            for e in c.data_exposures:
                if e.slice_identifier.startswith("algebras:"):
                    out += [(c.candidate_id, k) for k in e.slice_identifier.split(":", 1)[1].split(",")]
        return out

    def use(self, proposer_version: str, members: list[tuple[Signature, dict, int]], outcome: str = "IN_PROGRESS"):
        from vendor.experiment_ledger import DatasetRole, HoldoutContaminationError, HoldoutSliceFingerprint
        if not members:
            raise HoldoutError("an empty holdout confirms nothing")
        keys = sorted(self._member_key(*m) for m in members)
        own = [k.split("/")[0] for k in keys]
        if any(self._match(a, b) for a, b in itertools.combinations(keys, 2)):
            raise HoldoutError("the holdout holds one algebra twice")
        if any(self._match(k, d) for k in keys for d in calibration_digests()):
            raise HoldoutError("the holdout holds an H1 calibration algebra, which every proposer may have seen")
        with self._lock():
            ledger = self._open()
            for user, old in self.used(ledger):
                for k in keys:
                    if self._match(old, k):
                        raise HoldoutContaminationError(
                            f"H2 algebra {k[:12]} was already used by {user!r}: a confirmation algebra is used once")
            if proposer_version not in {c.candidate_id for c in ledger.get_all_candidates()}:
                ledger.register_candidate(proposer_version, proposer_id=proposer_version,
                                          formula=f"axiom proposer version {proposer_version}")
            content = hashlib.sha256(",".join(own).encode()).hexdigest()
            return ledger.record_data_exposure(
                proposer_version, self.DATASET, "algebras:" + ",".join(keys), DatasetRole.CONFIRMATION_HOLDOUT,
                outcome_status=outcome,
                fingerprint=HoldoutSliceFingerprint(content_hash=content, n_rows=len(own), n_cols=1))

    def close(self, proposer_version: str, passed: bool, reason: str = ""):
        """Record the confirmation's outcome; a rejection burns every slice the version inspected."""
        from vendor.experiment_ledger import CandidateLifecycleState as State
        with self._lock():
            ledger = self._open()
            if ledger.get_candidate(proposer_version).state != State.PROPOSED:
                raise HoldoutError(f"{proposer_version!r} already has an outcome")
            return ledger.update_lifecycle_state(
                proposer_version, State.CONFIRMED_VALID if passed else State.CONFIRMATION_REJECTED, reason or None)


# ------------------------------------------------------------------------------------------- scoring (section 9)
TRUTH_BASES = {"certified_witness", "decision_procedure", "proof"}


def refutation(result: dict) -> dict:
    """The truth fields a search result supports: false only through a certified witness (section 6)."""
    if result["refuted"] and result["witness"].get("certified"):
        return {"true": False, "basis": "certified_witness"}
    return {"true": None, "basis": None}


def score(decisions: list[dict], min_keep: int) -> dict:
    """decisions: {"admitted": bool, "true": bool | None, "basis": str | None} per conjecture. A known truth value
    needs a basis: a certified witness, a decision procedure for the axioms' theory, or a proof. A false identity
    admitted costs 19, a true identity kept gains 1, silence counts nothing; admitted conjectures of unknown truth do
    not score and are reported. A version that keeps fewer than the registered minimum of true identities fails
    whatever its score."""
    for d in decisions:
        if type(d["admitted"]) is not bool or not (d["true"] is None or type(d["true"]) is bool):
            raise HoldoutError("admitted must be a bool, and true a bool or None")
        if d["true"] is not None and d.get("basis") not in TRUTH_BASES:
            raise HoldoutError(f"a truth value needs a basis from {sorted(TRUTH_BASES)}")
        if d.get("basis") == "certified_witness" and d["true"] is not False:
            raise HoldoutError("a certified witness shows falsity only")
    false_admitted = sum(1 for d in decisions if d["admitted"] and d["true"] is False)
    true_kept = sum(1 for d in decisions if d["admitted"] and d["true"] is True)
    return {"score": FALSE_ADMITTED * false_admitted + TRUE_KEPT * true_kept, "false_admitted": false_admitted,
            "true_kept": true_kept, "unknown_admitted": sum(1 for d in decisions if d["admitted"] and d["true"] is None),
            "min_keep": min_keep, "meets_min_keep": true_kept >= min_keep}


def accept_version(new: dict, previous: dict, regression_failures_new: list) -> bool:
    """Section 11: beat the previous version's weighted score on the unburned H2 set and do not regress on the
    permanent fixtures; both, or the version does not ship."""
    return new["meets_min_keep"] and new["score"] > previous["score"] and not regression_failures_new


# ------------------------------------------------------------------------------- permanent regression (section 10)
def _function_symbols(f: tuple) -> set:
    def t(x):
        if x[0] == "app":
            return {(x[1], len(x[2]))}.union(*[t(a) for a in x[2]])
        return {(x[1], 0)} if x[0] == "const" else set()
    tag = f[0]
    if tag == "eq":
        return t(f[1]) | t(f[2])
    if tag == "not":
        return _function_symbols(f[1])
    if tag in ("and", "or"):
        return set().union(*[_function_symbols(x) for x in f[1]])
    if tag == "implies":
        return _function_symbols(f[1]) | _function_symbols(f[2])
    return _function_symbols(f[2])


def regression_failures(proposed: list[dict], axioms: list[dict] | None = None) -> list[str]:
    """proposed: schema v1.1 formulas over one binary operation that a proposer version admits as supported by the
    axioms (default: associativity). Each is evaluated in the two-element left-zero semigroup, which refuted the
    squares-commute identity, and in its mirror image, wherever they are models of the axioms; so no rewording of the
    identity, and nothing that implies it, gets past."""
    with open(REGRESSION_FIXTURE) as f:
        cand = json.load(f)["candidates"][0]

    def value(formula, table):
        parsed = parse_formula(formula)
        symbols = _function_symbols(parsed)
        if len(symbols) > 1 or any(a != 2 for _, a in symbols):
            raise HoldoutError("the regression fixture covers one binary operation")
        return holds(parsed, {name: table for name, _ in symbols}, 2)
    given = axioms if axioms is not None else [x["formula"] for x in cand["axioms"]]
    tables = [t for t in ((0, 0, 1, 1), (0, 1, 0, 1)) if all(value(a, t) for a in given)]
    return [cand["predicted_consequences"][0]["id"]] if any(not value(f, t) for f in proposed for t in tables) else []
