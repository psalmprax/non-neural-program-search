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
import json
import os
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from typing import Any

HERE = os.path.dirname(os.path.abspath(__file__))
REGRESSION_FIXTURE = os.path.join(HERE, "fixtures", "umsd_gen_posthoc_square_commutation_v1.json")
DEFAULT_ADVGEN = os.path.join(HERE, "adversary_gen", "advgen")

BUDGETS = {"L1_cap": 50_000, "L1_max_size": 3, "L2_size": 4, "L2_calls": 20, "L2_timeout_ms": 2_000,
           "L3_restarts": 10_000, "L3_steps": 2_000, "L3_sizes": (5, 6)}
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
    """Canonical bytes of a finite structure under carrier relabelling, in its own namespace: b"ALG1", the number of
    symbols, each symbol's arity, n, then the smallest encoding over S_n (tables in declared order, row-major)."""
    _check_structure(sig, s, n)
    head = b"ALG1" + bytes([len(sig.symbols)]) + bytes(a for _, a in sig.symbols) + bytes([n])
    return head + min(_relabel(sig, s, n, p) for p in itertools.permutations(range(n)))


def algebra_digest(sig: Signature, s: dict, n: int) -> str:
    return hashlib.sha256(algebra_canonical(sig, s, n)).hexdigest()


def holdout_fingerprint(members: list[tuple[Signature, dict, int]]) -> tuple[str, ...]:
    """Section 8: the sorted multiset of the members' canonical digests (renaming members, relabelling carriers and
    reordering leave it unchanged)."""
    return tuple(sorted(algebra_digest(sig, s, n) for sig, s, n in members))


def multiset_contains(big: tuple[str, ...], small: tuple[str, ...]) -> bool:
    from collections import Counter
    b, c = Counter(big), Counter(small)
    return all(b[k] >= v for k, v in c.items())


# ------------------------------------------------------------------------------------------- levels L1 and L3
def _advgen(binary: str, args: list[str], conj: Conjecture, timeout: float) -> dict:
    proc = subprocess.run([binary] + args, input=problem_text(conj), capture_output=True, text=True, timeout=timeout)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise HoldoutError(f"advgen printed no JSON (exit {proc.returncode}): {proc.stderr[-300:]}") from exc
    if proc.returncode != 0 or "error" in out:
        raise HoldoutError(f"advgen refused the input: {out.get('error', proc.stderr[-300:])}")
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
    out = _advgen(binary, ["L3", "--seed", str(seed), "--restarts", str(budgets["L3_restarts"]),
                           "--steps", str(budgets["L3_steps"]), "--sizes", ",".join(map(str, budgets["L3_sizes"]))],
                  conj, timeout=3600)
    return _accept_witness(conj, out) if out["verdict"] == "WITNESS" else out


# ------------------------------------------------------------------------------------------------- level L2
def level_l2(conj: Conjecture, budgets: dict = BUDGETS) -> dict:
    """Z3 at one size with complete symmetry breaking (the lex-leader constraint for every carrier permutation), the
    formulas grounded over the carrier, at most L2_calls solver calls of L2_timeout_ms each with different seeds."""
    try:
        import z3
    except ImportError:
        return {"verdict": "UNAVAILABLE", "level": "L2", "reason": "z3 is not installed"}
    n = budgets["L2_size"]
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
        return {"verdict": "UNAVAILABLE", "level": "L2", "reason": f"grounding needs {total} instances"}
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
    return {"verdict": "BUDGET_SPENT", "level": "L2",
            "consumed": {"calls": len(outcomes), "outcomes": outcomes},
            "solver_unsat_at_size": n if outcomes and outcomes[-1] == "unsat" else None}


# ------------------------------------------------------------------------------------------------- the search
def search(conj: Conjecture, l3_seed: int, binary: str = DEFAULT_ADVGEN, budgets: dict = BUDGETS) -> dict:
    """L1, then L2, then L3; the first witness ends the search. Every level's verdict and consumption is kept: a
    survival is a statement about the sizes and budgets reached, never evidence of absence."""
    levels = []
    for run in (lambda: level_l1(conj, binary, budgets), lambda: level_l2(conj, budgets),
                lambda: level_l3(conj, l3_seed, binary, budgets)):
        result = run()
        levels.append(result)
        if result["verdict"] == "WITNESS":
            return {"candidate_id": conj.candidate_id, "consequence_id": conj.consequence_id, "refuted": True,
                    "witness": result, "levels": levels}
    return {"candidate_id": conj.candidate_id, "consequence_id": conj.consequence_id, "refuted": False,
            "witness": None, "levels": levels}


def load_bearing(conj: Conjecture, l3_seed: int, binary: str = DEFAULT_ADVGEN, budgets: dict = BUDGETS) -> list:
    """Section 5: for a surviving conjecture, drop each antecedent in turn and search again at the same budget. An
    antecedent whose removal yields a witness is load-bearing once that witness is certified."""
    out = []
    for aid, _ in conj.axioms:
        res = search(conj.without(aid), l3_seed, binary, budgets)
        out.append({"dropped": aid, "witness": res["witness"],
                    "load_bearing": "candidate" if res["refuted"] else False, "levels": res["levels"]})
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


def lean_available() -> bool:
    return shutil.which("lake") is not None


# --------------------------------------------------------------------------------------------- the H2 ledger
class AlgebraHoldoutLedger:
    """Section 8: the vendored experiment ledger (burn permanence, hash chain, HoldoutContaminationError), with an
    algebra fingerprint on top. A holdout's identity is the sorted multiset of its members' canonical digests; a
    holdout that contains, or is contained in, one already used by another proposer version is the same holdout.
    One use per proposer version: each holdout may be inspected by one candidate (proposer version)."""

    DATASET = "UMSD-H2"

    def __init__(self, path: str):
        from vendor.experiment_ledger import FullLineageExperimentLedger
        self.ledger = FullLineageExperimentLedger(path, max_holdout_inspections=1, require_holdout_fingerprint=True)

    @staticmethod
    def _key(fp: tuple[str, ...]) -> str:
        return "algebras:" + ",".join(fp)

    @staticmethod
    def _fp(key: str) -> tuple[str, ...]:
        return tuple(key.split(":", 1)[1].split(",")) if key.startswith("algebras:") else ()

    def used(self) -> dict[tuple[str, ...], list[str]]:
        out = {}
        for (dataset, slice_id), _ in self.ledger.get_holdout_inspection_counts().items():
            if dataset == self.DATASET.casefold():
                out[self._fp(slice_id)] = [c.candidate_id for c in self.ledger.get_all_candidates()
                                           if any(e.slice_identifier.casefold() == slice_id for e in c.data_exposures)]
        return out

    def use(self, proposer_version: str, members: list[tuple[Signature, dict, int]], outcome: str = "IN_PROGRESS"):
        from vendor.experiment_ledger import DatasetRole, HoldoutContaminationError, HoldoutSliceFingerprint
        fp = holdout_fingerprint(members)
        for other, users in self.used().items():
            if other != fp and (multiset_contains(other, fp) or multiset_contains(fp, other)) and \
                    any(u != proposer_version for u in users):
                raise HoldoutContaminationError(
                    f"H2 holdout overlaps one already used by {users}: one contains the other (section 8)")
        if proposer_version not in {c.candidate_id for c in self.ledger.get_all_candidates()}:
            self.ledger.register_candidate(proposer_version, proposer_id=proposer_version,
                                           formula=f"axiom proposer version {proposer_version}")
        content = hashlib.sha256(",".join(fp).encode()).hexdigest()
        return self.ledger.record_data_exposure(
            proposer_version, self.DATASET, self._key(fp), DatasetRole.CONFIRMATION_HOLDOUT, outcome_status=outcome,
            fingerprint=HoldoutSliceFingerprint(content_hash=content, n_rows=len(fp), n_cols=1))


# ------------------------------------------------------------------------------------------- scoring (section 9)
def score(decisions: list[dict], min_keep: int) -> dict:
    """decisions: {"admitted": bool, "true": bool | None} per conjecture (None: truth unknown, counted as neither).
    A false identity admitted costs 19, a true identity kept gains 1, silence counts nothing; a version that keeps
    fewer than the registered minimum of true identities fails whatever its score."""
    false_admitted = sum(1 for d in decisions if d["admitted"] and d["true"] is False)
    true_kept = sum(1 for d in decisions if d["admitted"] and d["true"] is True)
    return {"score": FALSE_ADMITTED * false_admitted + TRUE_KEPT * true_kept, "false_admitted": false_admitted,
            "true_kept": true_kept, "min_keep": min_keep, "meets_min_keep": true_kept >= min_keep}


def accept_version(new: dict, previous: dict, regression_failures_new: list) -> bool:
    """Section 11: beat the previous version's weighted score on the unburned H2 set and do not regress on the
    permanent fixtures; both, or the version does not ship."""
    return new["meets_min_keep"] and new["score"] > previous["score"] and not regression_failures_new


# ------------------------------------------------------------------------------- permanent regression (section 10)
def _swaps(f: tuple):
    """Every way of writing the formula with the two sides of some equations exchanged (at most 2^8 of them)."""
    tag = f[0]
    if tag == "eq":
        yield f
        yield ("eq", f[2], f[1])
    elif tag == "not":
        for x in _swaps(f[1]):
            yield ("not", x)
    elif tag in ("and", "or"):
        for parts in itertools.product(*[list(_swaps(x)) for x in f[1]]):
            yield (tag, tuple(parts))
    elif tag == "implies":
        for a, b in itertools.product(list(_swaps(f[1])), list(_swaps(f[2]))):
            yield ("implies", a, b)
    else:
        for x in _swaps(f[2]):
            yield (tag, f[1], x)


def _count_eq(f: tuple) -> int:
    if f[0] == "eq":
        return 1
    if f[0] == "not":
        return _count_eq(f[1])
    if f[0] in ("and", "or"):
        return sum(_count_eq(x) for x in f[1])
    if f[0] == "implies":
        return _count_eq(f[1]) + _count_eq(f[2])
    return _count_eq(f[2])


def _normal_form(f: tuple) -> str:
    """Identity up to renaming of bound variables and of function symbols (by first appearance) and the order of
    the two sides of each equation: the smallest rendering over all side orders."""
    variants = _swaps(f) if _count_eq(f) <= 8 else iter([f])
    return min(_render_normal(v) for v in variants)


def _render_normal(f: tuple) -> str:
    names, syms = {}, {}

    def t(x):
        if x[0] == "var":
            return names.setdefault(x[1], f"v{len(names)}")
        if x[0] == "const":
            return "c:" + syms.setdefault(("c", x[1]), f"k{len(syms)}")
        return syms.setdefault(("f", x[1], len(x[2])), f"f{len(syms)}") + "(" + ",".join(t(a) for a in x[2]) + ")"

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
        body = g(x[2])
        return f"{tag}[{len(x[1])}]" + body
    return g(f)


def regression_failures(proposed: list[dict]) -> list[str]:
    """proposed: schema v1.1 formulas a proposer version admits as supported. Returns the ids of the permanent
    fixtures it fails: proposing the squares-commute identity, refuted by the two-element left-zero semigroup."""
    fixture = json.load(open(REGRESSION_FIXTURE))
    cand = fixture["candidates"][0]
    target = _normal_form(parse_formula(cand["predicted_consequences"][0]["statement"]))
    failures = []
    for f in proposed:
        if _normal_form(parse_formula(f)) == target:
            failures.append(cand["predicted_consequences"][0]["id"])
    return sorted(set(failures))
