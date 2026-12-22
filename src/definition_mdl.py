"""UMSD definition discovery by compression, Phase 2 software (docs/umsd_definition_discovery_v0.1.md).

A candidate definition is a new function symbol d(x1, ..., xk) = body over a corpus's one-sorted signature. Candidates
come from anti-unification (the least general generalization) of pairs of subterms of the corpus's statements; a
definition earns its place by lowering the corpus's description length (ΔDL) under a frozen cost model and passing
gates G1 to G7, and keeps it only if it also lowers ΔDL on two disjoint corpora (src/definition_transfer.py).

Statements are schema v1.1 formulas, read with holdout_tiers.parse_formula into tuples:
  term: ("var", x) | ("const", c) | ("app", f, (t, ...)) | ("def", d, (t, ...)) | ("hole", k)
Readings this module takes where the specification leaves a choice (each also stated where it is used):
  - variables of statements are never shared across occurrences: anti-unification turns every variable into a hole;
  - "quantifier 4" is charged once per quantifier node; equality, not, and, or and implies are connectives (1 each);
  - the second frozen cost model charges every symbol 1 and a declaration 1 + arity;
  - a definition's ledger balance is its savings, -ΣΔDL; a negative balance (it costs more than it saves) retires it;
  - the cost-model audit's overlap is the Jaccard index of the two surviving sets, alpha-normalized bodies;
  - G3 counts the family's statements up to alpha-equivalence and needs at least 3 distinct ones.
No study runs here: the corpora for Phase 2 do not exist yet.
"""
from __future__ import annotations

import itertools
import statistics
from dataclasses import dataclass, field
from typing import Iterable

from holdout_tiers import parse_formula

MAX_ARITY, MAX_DEPTH = 3, 6
MIN_FAMILY, MIN_INSTANTIATIONS = 3, 2
MAX_LIVE, MAX_NEW_PER_CYCLE = 40, 5
AUDIT_OVERLAP = 0.6
KILL_TRANSFER, KILL_CYCLES = 0.2, 3


@dataclass(frozen=True)
class CostModel:
    name: str
    variable: int
    constant: int
    function_base: int        # an existing symbol costs base + arity
    defined_base: int         # a defined symbol costs base + arity
    quantifier: int
    connective: int
    declaration_base: int     # a definition's declaration costs base + arity
    per_arity: int            # 1 in the first model, 0 in the second (every symbol 1)


MODEL_A = CostModel("A", 1, 1, 2, 3, 4, 1, 3, 1)
MODEL_B = CostModel("B (every symbol 1)", 1, 1, 1, 1, 1, 1, 1, 0)


# ------------------------------------------------------------------------------------------------ term tools
def depth(t: tuple) -> int:
    if t[0] in ("app", "def"):
        return 1 + max((depth(a) for a in t[2]), default=0)
    return 0


def formula_terms(f: tuple) -> Iterable[tuple]:
    tag = f[0]
    if tag == "eq":
        yield f[1]
        yield f[2]
    elif tag == "not":
        yield from formula_terms(f[1])
    elif tag in ("and", "or"):
        for x in f[1]:
            yield from formula_terms(x)
    elif tag == "implies":
        yield from formula_terms(f[1])
        yield from formula_terms(f[2])
    else:
        yield from formula_terms(f[2])


def formula_depth(f: tuple) -> int:
    return max((depth(t) for t in formula_terms(f)), default=0)


def subterms(t: tuple) -> Iterable[tuple]:
    yield t
    if t[0] in ("app", "def"):
        for a in t[2]:
            yield from subterms(a)


def term_cost(t: tuple, m: CostModel) -> int:
    tag = t[0]
    if tag in ("var", "hole"):
        return m.variable
    if tag == "const":
        return m.constant
    base = m.function_base if tag == "app" else m.defined_base
    return base + m.per_arity * len(t[2]) + sum(term_cost(a, m) for a in t[2])


def formula_cost(f: tuple, m: CostModel) -> int:
    tag = f[0]
    if tag == "eq":
        return m.connective + term_cost(f[1], m) + term_cost(f[2], m)
    if tag == "not":
        return m.connective + formula_cost(f[1], m)
    if tag in ("and", "or"):
        return m.connective + sum(formula_cost(x, m) for x in f[1])
    if tag == "implies":
        return m.connective + formula_cost(f[1], m) + formula_cost(f[2], m)
    return m.quantifier + formula_cost(f[2], m)


# ---------------------------------------------------------------------------------------- anti-unification
def lgg(s: tuple, t: tuple, memo: dict | None = None) -> tuple:
    """Plotkin's least general generalization; variables always become holes (they are bound per statement)."""
    memo = {} if memo is None else memo
    if s[0] == "app" and t[0] == "app" and s[1] == t[1] and len(s[2]) == len(t[2]):
        return ("app", s[1], tuple(lgg(a, b, memo) for a, b in zip(s[2], t[2])))
    if s[0] == "const" and s == t:
        return s
    key = (s, t)
    if key not in memo:
        memo[key] = ("hole", len(memo))
    return memo[key]


def normalize(p: tuple) -> tuple:
    """Rename holes by first appearance (left to right): alpha-equivalent patterns become equal."""
    names: dict = {}

    def go(x):
        if x[0] == "hole":
            return ("hole", names.setdefault(x[1], len(names)))
        if x[0] in ("app", "def"):
            return (x[0], x[1], tuple(go(a) for a in x[2]))
        return x
    return go(p)


def holes(p: tuple) -> list[int]:
    out = []
    for x in subterms(p):
        if x[0] == "hole" and x[1] not in out:
            out.append(x[1])
    return out


def match(p: tuple, t: tuple, sub: dict | None = None) -> dict | None:
    sub = {} if sub is None else sub
    if p[0] == "hole":
        if p[1] in sub:
            return sub if sub[p[1]] == t else None
        sub[p[1]] = t
        return sub
    if p[0] in ("app", "def"):
        if t[0] != p[0] or t[1] != p[1] or len(t[2]) != len(p[2]):
            return None
        for a, b in zip(p[2], t[2]):
            if match(a, b, sub) is None:
                return None
        return sub
    return sub if p == t else None


def rewrite_term(t: tuple, name: str, body: tuple, occurrences: list | None = None) -> tuple:
    """Replace every occurrence of the body pattern, outermost first, by name(arguments)."""
    sub = match(body, t)
    if sub is not None and body[0] == "app":
        if occurrences is not None:
            occurrences.append((t, sub))
        args = tuple(rewrite_term(sub[h], name, body, occurrences) for h in holes(body))
        return ("def", name, args)
    if t[0] in ("app", "def"):
        return (t[0], t[1], tuple(rewrite_term(a, name, body, occurrences) for a in t[2]))
    return t


def rewrite(f: tuple, name: str, body: tuple, occurrences: list | None = None) -> tuple:
    tag = f[0]
    if tag == "eq":
        return ("eq", rewrite_term(f[1], name, body, occurrences), rewrite_term(f[2], name, body, occurrences))
    if tag == "not":
        return ("not", rewrite(f[1], name, body, occurrences))
    if tag in ("and", "or"):
        return (tag, tuple(rewrite(x, name, body, occurrences) for x in f[1]))
    if tag == "implies":
        return ("implies", rewrite(f[1], name, body, occurrences), rewrite(f[2], name, body, occurrences))
    return (tag, f[1], rewrite(f[2], name, body, occurrences))


def alpha_key(f: tuple) -> str:
    """A statement up to renaming of bound variables (first appearance, quantifier lists included)."""
    names: dict = {}

    def t(x):
        if x[0] == "var":
            return names.setdefault(x[1], f"v{len(names)}")
        if x[0] in ("const", "hole"):
            return f"{x[0]}:{x[1]}"
        return f"{x[0]}:{x[1]}(" + ",".join(t(a) for a in x[2]) + ")"

    def g(x):
        tag = x[0]
        if tag == "eq":
            return f"({t(x[1])}={t(x[2])})"
        if tag == "not":
            return "~" + g(x[1])
        if tag in ("and", "or"):
            return tag + "(" + ",".join(g(y) for y in x[1]) + ")"
        if tag == "implies":
            return "imp(" + g(x[1]) + "," + g(x[2]) + ")"
        bound = ",".join(names.setdefault(v, f"v{len(names)}") for v in x[1])
        return f"{tag}[{bound}]" + g(x[2])
    return g(f)


# ------------------------------------------------------------------------------------------------ candidates
@dataclass
class Candidate:
    body: tuple                                     # normalized pattern, holes 0 .. k-1
    family: list[int] = field(default_factory=list)  # statement indices
    instantiations: set = field(default_factory=set)
    strategy: str = "anti-unification of subterm pairs"

    @property
    def arity(self) -> int:
        return len(holes(self.body))


def generate(statements: list[tuple]) -> list[Candidate]:
    """Section 3: the lgg of every pair of distinct subterm occurrences (applications only), clustered by alpha-
    equivalence; kept if it occurs in at least 3 statements with at least 2 distinct instantiations of its holes."""
    occ = []                                        # (statement index, subterm)
    for i, f in enumerate(statements):
        for t in formula_terms(f):
            for s in subterms(t):
                if s[0] == "app":
                    occ.append((i, s))
    patterns = {}
    distinct = sorted(set(s for _, s in occ), key=repr)
    for a, b in itertools.combinations(distinct, 2):
        p = lgg(a, b)
        if p[0] == "app":
            patterns.setdefault(normalize(p), None)
    out = []
    for p in sorted(patterns, key=repr):
        c = Candidate(p)
        for i, f in enumerate(statements):
            hits: list = []
            rewrite(f, "_probe", p, hits)
            if hits:
                c.family.append(i)
                for _, sub in hits:
                    c.instantiations.add(tuple(sub[h] for h in holes(p)))
        if len(c.family) >= MIN_FAMILY and len(c.instantiations) >= MIN_INSTANTIATIONS:
            out.append(c)
    return out


def definition_cost(c: Candidate, m: CostModel) -> int:
    return term_cost(c.body, m) + m.declaration_base + c.arity


def delta_dl(c: Candidate, name: str, statements: list[tuple], m: CostModel) -> tuple[int, list[tuple], int]:
    """(ΔDL, rewritten statements, total cost of the occurrences replaced)."""
    total, replaced, out = definition_cost(c, m), 0, []
    for f in statements:
        hits: list = []
        g = rewrite(f, name, c.body, hits)
        out.append(g)
        if hits:
            total += formula_cost(g, m) - formula_cost(f, m)
            replaced += sum(term_cost(t, m) for t, _ in hits)
    return total, out, replaced


def gates(c: Candidate, name: str, statements: list[tuple], m: CostModel) -> dict:
    """G1 to G7 in order; the first failure stops (G4 runs before G6)."""
    report = {"body": c.body, "arity": c.arity, "depth": depth(c.body), "family": len(c.family)}
    if c.arity > MAX_ARITY or depth(c.body) > MAX_DEPTH:
        return {**report, "status": "G1"}
    if len(c.family) < MIN_FAMILY or len(c.instantiations) < MIN_INSTANTIATIONS:
        return {**report, "status": "G2"}
    distinct = {alpha_key(statements[i]) for i in c.family}
    if len(distinct) < MIN_FAMILY:
        return {**report, "status": "G3"}
    ddl, rewritten, replaced = delta_dl(c, name, statements, m)
    before = statistics.median(formula_depth(statements[i]) for i in c.family)
    after = statistics.median(formula_depth(rewritten[i]) for i in c.family)
    report.update(delta_dl=ddl, median_depth_before=before, median_depth_after=after,
                  definition_cost=definition_cost(c, m), replaced_cost=replaced)
    if not after < before:
        return {**report, "status": "G4"}
    if not term_cost(c.body, m) < replaced:
        return {**report, "status": "G5"}
    if not ddl <= -max(4, 0.15 * definition_cost(c, m)):
        return {**report, "status": "G6"}
    users = sum(1 for f, g in zip(statements, rewritten) if f != g)
    if users < 2:
        return {**report, "status": "G7"}
    return {**report, "status": "PROVISIONAL", "users": users}


# ------------------------------------------------------------------------------------- the ledger and a cycle
@dataclass
class Definition:
    name: str
    body: tuple
    strategy: str
    ledger: list[int] = field(default_factory=list)   # ΔDL per cycle
    status: str = "PROVISIONAL"

    @property
    def balance(self) -> int:
        return -sum(self.ledger)


def expand(f: tuple, defs: dict[str, tuple]) -> tuple:
    """Replace defined symbols by their bodies (definitions are conservative: meaning is unchanged)."""
    def t(x):
        if x[0] == "def":
            args = [t(a) for a in x[2]]
            body = defs[x[1]]

            def inst(y):
                if y[0] == "hole":
                    return args[y[1]]
                if y[0] in ("app", "def"):
                    return (y[0], y[1], tuple(inst(a) for a in y[2]))
                return y
            return inst(body)
        if x[0] == "app":
            return ("app", x[1], tuple(t(a) for a in x[2]))
        return x

    def g(x):
        tag = x[0]
        if tag == "eq":
            return ("eq", t(x[1]), t(x[2]))
        if tag == "not":
            return ("not", g(x[1]))
        if tag in ("and", "or"):
            return (tag, tuple(g(y) for y in x[1]))
        if tag == "implies":
            return ("implies", g(x[1]), g(x[2]))
        return (tag, x[1], g(x[2]))
    return g(f)


def run_cycle(statements: list[tuple], live: list[Definition], m: CostModel, cycle: int) -> dict:
    """One cycle: generate, gate, admit at most 5 new definitions (most negative ΔDL first, at most 40 live),
    rewrite the corpus with every live definition, record each one's ΔDL, retire the unused and the negative."""
    base = [expand(f, {d.name: d.body for d in live}) for f in statements]
    known = {d.body for d in live}
    reports, admitted = [], []
    for k, c in enumerate(generate(base)):
        if c.body in known:
            continue
        r = gates(c, f"D{cycle}_{k}", base, m)
        reports.append(r)
        if r["status"] == "PROVISIONAL":
            admitted.append((r["delta_dl"], k, c))
    room = max(0, MAX_LIVE - len([d for d in live if d.status != "RETIRED"]))
    new = [Definition(f"D{cycle}_{k}", c.body, c.strategy) for _, k, c in sorted(admitted, key=lambda x: x[:2])]
    new = new[:min(MAX_NEW_PER_CYCLE, room)]
    current = [d for d in live if d.status != "RETIRED"] + new
    corpus = base
    for d in current:                                # each definition's ΔDL against the corpus as it stands
        cand = Candidate(d.body)
        ddl, rewritten, _ = delta_dl(cand, d.name, corpus, m)
        used = any(f != g for f, g in zip(corpus, rewritten))
        d.ledger.append(ddl if used else 0)
        if not used or d.balance < 0:
            d.status = "RETIRED"
        else:
            corpus = rewritten
    return {"cycle": cycle, "model": m.name, "reports": reports, "admitted": [d.name for d in new],
            "live": [d for d in current if d.status != "RETIRED"], "corpus": corpus,
            "mean_cost_before": statistics.mean(formula_cost(f, m) for f in base) if base else 0,
            "mean_cost_after": statistics.mean(formula_cost(f, m) for f in corpus) if corpus else 0}


def audit_overlap(a: list[Definition], b: list[Definition]) -> dict:
    """Section 7: the surviving sets under the two frozen cost models must overlap at least 60% (Jaccard)."""
    x, y = {normalize(d.body) for d in a}, {normalize(d.body) for d in b}
    j = len(x & y) / len(x | y) if x | y else 1.0
    return {"jaccard": j, "suspect": j < AUDIT_OVERLAP}


# ------------------------------------------------------------------------------- redundancy on finite models
def finite_models(signature: list[tuple[str, int]], axioms: list[tuple], max_size: int, cap: int = 200_000):
    """Every structure of the signature up to max_size (brute force, at most cap per size) satisfying the axioms."""
    from holdout_tiers import holds
    out = []
    for n in range(1, max_size + 1):
        sizes = [n ** a for _, a in signature]
        if n ** sum(sizes) > cap:
            break
        for flat in itertools.product(range(n), repeat=sum(sizes)):
            s, pos = {}, 0
            for (name, _), k in zip(signature, sizes):
                s[name] = flat[pos:pos + k]
                pos += k
            if all(holds(f, s, n) for f in axioms):
                out.append((n, s))
    return out


def body_values(body: tuple, n: int, s: dict) -> tuple:
    from holdout_tiers import _value
    k = len(holes(body))

    def as_term(x, env):
        if x[0] == "hole":
            return ("var", f"h{x[1]}")
        if x[0] in ("app", "def"):
            return (x[0], x[1], tuple(as_term(a, env) for a in x[2]))
        return x
    t = as_term(body, None)
    return tuple(_value(t, s, n, {f"h{i}": v for i, v in enumerate(args)})
                 for args in itertools.product(range(n), repeat=k))


def possibly_equivalent(a: tuple, b: tuple, models) -> bool:
    """Flag for review (never merged automatically): two bodies of one arity that agree on every given model."""
    if len(holes(a)) != len(holes(b)):
        return False
    return all(body_values(a, n, s) == body_values(b, n, s) for n, s in models)


# ------------------------------------------------------------------------------------- acceptance and the kill
def consequences_holding(statements: list[tuple], defs: dict[str, tuple], models) -> int:
    from holdout_tiers import holds
    return sum(1 for f in statements if all(holds(expand(f, defs), s, n) for n, s in models))


def accept_cycle(heldout: list[tuple], before_defs: dict, after_defs: dict, models, m: CostModel) -> dict:
    """Section 8: on a held-out corpus the mean statement cost must fall and the finite-model consequence count must
    not fall; both, or the cycle is rejected."""
    def rewrite_all(stmts, defs):
        out = []
        for f in stmts:
            g = expand(f, defs)
            for name, body in defs.items():
                g = rewrite(g, name, body)
            out.append(g)
        return out
    b, a = rewrite_all(heldout, before_defs), rewrite_all(heldout, after_defs)
    cost_b = statistics.mean(formula_cost(f, m) for f in b)
    cost_a = statistics.mean(formula_cost(f, m) for f in a)
    cons_b = consequences_holding(b, before_defs, models)
    cons_a = consequences_holding(a, after_defs, models)
    return {"mean_cost_before": cost_b, "mean_cost_after": cost_a, "consequences_before": cons_b,
            "consequences_after": cons_a, "accepted": cost_a < cost_b and cons_a >= cons_b}


def kill(transfer_rates: list[float]) -> bool:
    """Section 9: transfer below 20% over three cycles."""
    return len(transfer_rates) >= KILL_CYCLES and all(r < KILL_TRANSFER for r in transfer_rates[-KILL_CYCLES:])


def statements_from_corpus(doc: dict) -> list[tuple]:
    return [parse_formula(s) for s in doc["statements"]]
