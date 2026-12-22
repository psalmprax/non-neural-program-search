"""The Phase 0 draw (docs/prereg_umsd_skeleton_miner_001.md): builds src/fixtures/umsd_skeleton_fixtures_001.json from

  ADP  the population, dynamics and reaction-network adapters fitted to noise-free data from systems drawn by the
       registered seeds from each adapter's own model class (coefficients rounded by Fraction.limit_denominator(100)),
       and the finite-model search on the candidate controls;
  ODB  ODEBench's equations file (sdascoli/odeformer at c9193012, MIT), read as data by a safe parser, never run;
  CAT  the written catalog, src/fixtures/umsd_skeleton_catalog_v1.json (with its planted triples and control bases);

and the negative controls (kind-shuffled and degree-shifted twins).

    PYTHONPATH=src python3 scripts/umsd_skeleton/draw_001.py <odebench strogatz_equations.py> [--dev]

--dev uses development seeds (99001 ...) and skips ODEBench; it never writes the registered file.
"""
import ast
import hashlib
import json
import os
import random
import sys
from fractions import Fraction
from itertools import combinations, combinations_with_replacement

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "src"))

from systems import (dim, ot_body, ph_body, poly_str, record, vf_body, vf_cdims)  # noqa: E402

ODEBENCH_SHA256 = "06bbb9dae2886a82f0a1d4b0cd062d063241bcfed56c01ef2a3a01d863bcf8b4"
ODEBENCH_COMMIT = "c9193012ad07a97186290b98d8290d1a177f4609"
CATALOG = os.path.join(ROOT, "src", "fixtures", "umsd_skeleton_catalog_v1.json")
OUT = os.path.join(ROOT, "src", "fixtures", "umsd_skeleton_fixtures_001.json")
SEEDS = {"population": 35101, "dynamics": 35201, "reaction_vf": 35301, "reaction_if": 35401, "reaction_ph": 35501}
DEV_SEEDS = {k: 99001 + 100 * i for i, k in enumerate(SEEDS)}
COMPOSITION = {"VF": {"ADP": 4, "ODB": 4, "CAT": 4}, "IF": {"ADP": 4, "ODB": 4, "CAT": 4},
               "PH": {"ADP": 6, "CAT": 6}, "OT": {"ADP": 6, "CAT": 6}}
DENOMINATOR = 100
NONE = dim()


def rational(x):
    return Fraction(float(x)).limit_denominator(DENOMINATOR)


def integrate(rhs, x0, times):
    from scipy.integrate import solve_ivp
    sol = solve_ivp(lambda t, y: rhs(y), (times[0], times[-1]), x0, t_eval=times, method="DOP853",
                    rtol=1e-12, atol=1e-12)
    if not sol.success or not np.all(np.isfinite(sol.y)) or np.max(np.abs(sol.y)) > 50:
        return None
    return sol.y.T


# ------------------------------------------------------------------------------------------- the three adapters
def _budget():
    import scientific_search as S
    return S.ScientificBudget(time_limit_seconds=60, max_candidates=200)


def _search(adapter, problem):
    import scientific_search as S
    return S.run_scientific_search(adapter, problem, budget=_budget(), proposal_space_complete=False)


def population_system(seed):
    """Generalized Lotka-Volterra, two species: N_i' = N_i (r_i + sum_j a_ij N_j), one cross interaction."""
    rng = random.Random(seed)
    r = [rng.choice([Fraction(1, 2), Fraction(3, 5), Fraction(1), Fraction(6, 5), Fraction(3, 2)]) for _ in range(2)]
    a = [[Fraction(0)] * 2 for _ in range(2)]
    for i in range(2):
        a[i][i] = -rng.choice([Fraction(1, 10), Fraction(1, 5), Fraction(1, 4), Fraction(1, 2)])
    t, s = rng.choice([(0, 1), (1, 0)])
    a[t][s] = rng.choice([Fraction(-1, 20), Fraction(-1, 10), Fraction(1, 20), Fraction(1, 10)])
    return r, a


def population_output(seed):
    from population_dynamics import GeneralizedLotkaVolterraAdapter
    r, a = population_system(seed)
    rf, af = np.array([float(v) for v in r]), np.array([[float(v) for v in row] for row in a])

    def rhs(n):
        return n * (rf + af @ n)

    gen = np.random.default_rng(seed)

    def sample(count):
        n = gen.uniform(0.25, 6.0, size=(count, 2))
        return n, np.array([rhs(row) for row in n])

    times = np.linspace(0.0, 1.2, 49)

    def traj(n0):
        y = integrate(rhs, np.array(n0, dtype=float), times)
        return None if y is None else {"t": times, "n0": y[0], "abundances": y}

    trs = [traj(gen.uniform(0.5, 4.0, 2)) for _ in range(4)]
    if any(t is None for t in trs):
        return None, "trajectory left the bounded region"
    n_tr, dn_tr = sample(200)
    n_ad, dn_ad = sample(100)
    na, dna = sample(120)
    nb, dnb = sample(120)
    problem = {"population_names": ["species1", "species2"], "n_train": n_tr, "dn_train": dn_tr,
               "n_adjudication": n_ad, "dn_adjudication": dn_ad,
               "stability_splits": [{"n": na, "dn": dna}, {"n": nb, "dn": dnb}],
               "trajectories_forward": trs[:2], "trajectories_replication": trs[2:],
               "interaction_candidates": [(0, 0), (0, 1), (1, 0), (1, 1)],
               "interaction_signs": {"0,0": "negative", "1,1": "negative"},
               "max_normalized_rmse": 1e-8, "forward_max_normalized_rmse": 1e-5,
               "replication_max_normalized_rmse": 1e-5, "max_coefficient_relative_drift": 1e-8}
    result = _search(GeneralizedLotkaVolterraAdapter(max_interactions=3), problem)
    if not result["validated_candidates"]:
        return None, "no validated candidate"
    p = result["validated_candidates"][0]["payload"]
    eqs = [dict() for _ in range(2)]
    for i, g in enumerate(p["growth_rates"]):
        m = [0, 0]
        m[i] = 1
        eqs[i][tuple(m)] = rational(g)
    for (tgt, src), c in zip(p["interactions"], p["interaction_coefficients"]):
        m = [0, 0]
        m[tgt] += 1
        m[src] += 1
        eqs[tgt][tuple(m)] = eqs[tgt].get(tuple(m), 0) + rational(c)
    return [{k: v for k, v in e.items() if v != 0} for e in eqs], None


MONOS2 = [(1, 0), (0, 1), (2, 0), (1, 1), (0, 2)]
COEFS = [Fraction(-2), Fraction(-3, 2), Fraction(-1), Fraction(-1, 2), Fraction(1, 2), Fraction(1), Fraction(3, 2),
         Fraction(2)]


def dynamics_system(seed):
    rng = random.Random(seed)
    return [{m: rng.choice(COEFS) for m in rng.sample(MONOS2, 2)} for _ in range(2)]


def _eval_poly(p, x):
    return sum(float(c) * np.prod([x[j] ** e for j, e in enumerate(m)]) for m, c in p.items())


def dynamics_output(seed):
    from dynamics_discovery import PolynomialDynamicsAdapter
    eqs_true = dynamics_system(seed)

    def rhs(x):
        return np.array([_eval_poly(p, x) for p in eqs_true])

    gen = np.random.default_rng(seed)

    def sample(count):
        x = gen.uniform(-1.0, 1.0, size=(count, 2))
        return x, np.array([rhs(row) for row in x])

    times = np.linspace(0.0, 1.0, 41)

    def traj(x0):
        y = integrate(rhs, np.array(x0, dtype=float), times)
        return None if y is None else {"t": times, "x0": y[0], "states": y}

    trs = [traj(gen.uniform(-0.8, 0.8, 2)) for _ in range(4)]
    if any(t is None for t in trs):
        return None, "trajectory left the bounded region"
    x_tr, dx_tr = sample(200)
    x_ad, dx_ad = sample(100)
    xa, dxa = sample(120)
    xb, dxb = sample(120)
    problem = {"x_train": x_tr, "dx_train": dx_tr, "x_adjudication": x_ad, "dx_adjudication": dx_ad,
               "stability_splits": [{"x": xa, "dx": dxa}, {"x": xb, "dx": dxb}],
               "trajectories_forward": trs[:2], "trajectories_replication": trs[2:], "state_names": ["u", "w"],
               "max_normalized_rmse": 1e-8, "forward_max_normalized_rmse": 2e-6,
               "replication_max_normalized_rmse": 2e-6, "max_coefficient_relative_drift": 1e-8}
    result = _search(PolynomialDynamicsAdapter(max_degree=2, max_terms=4), problem)
    if not result["validated_candidates"]:
        return None, "no validated candidate"
    p = result["validated_candidates"][0]["payload"]
    coef = p["coefficients"]
    eqs = [dict() for _ in range(2)]
    for i in range(2):
        if abs(coef[0][i]) > 0:
            eqs[i][(0, 0)] = rational(coef[0][i])
    for row, term in enumerate(p["terms"], start=1):
        m = [0, 0]
        for v in term:
            m[int(v)] += 1
        for i in range(2):
            c = rational(coef[row][i])
            if c != 0:
                eqs[i][tuple(m)] = eqs[i].get(tuple(m), 0) + c
    return [{k: v for k, v in e.items() if v != 0} for e in eqs], None


COMPOSITIONS = [(1, 0), (0, 1), (1, 1), (2, 0), (0, 2), (2, 1), (1, 2)]
RATES = [Fraction(1, 5), Fraction(1, 2), Fraction(7, 10), Fraction(1), Fraction(3, 2)]


def _balanced_library(comp):
    """Every element-balanced reaction with one or two reactant and product molecules."""
    k = len(comp)
    sides = [(i,) for i in range(k)] + list(combinations_with_replacement(range(k), 2))
    out = []
    for lhs in sides:
        for rhs in sides:
            if lhs == rhs:
                continue
            el = [sum(comp[i][e] for i in lhs) - sum(comp[i][e] for i in rhs) for e in range(2)]
            if el == [0, 0]:
                out.append((lhs, rhs))
    return out


def reaction_system(seed):
    rng = random.Random(seed)
    for _ in range(100):
        comp = rng.sample(COMPOSITIONS, 4)
        lib = _balanced_library(comp)
        if len(lib) >= 3:
            chosen = rng.sample(lib, 2)
            decoys = [r for r in lib if r not in chosen]
            decoys = rng.sample(decoys, min(2, len(decoys)))
            return comp, [(r, rng.choice(RATES)) for r in chosen], decoys
    raise RuntimeError("no balanced library")


def _reaction_dict(r, k):
    lhs, rhs = r
    reactants, products = {}, {}
    for i in lhs:
        reactants[f"S{i}"] = reactants.get(f"S{i}", 0) + 1
    for i in rhs:
        products[f"S{i}"] = products.get(f"S{i}", 0) + 1
    return {"reactants": reactants, "products": products}


def reaction_output(seed):
    from reaction_network_discovery import MassActionReactionNetworkAdapter
    comp, true, decoys = reaction_system(seed)
    k = len(comp)

    def rhs(c):
        out = np.zeros(k)
        for (lhs, rr), rate in true:
            v = float(rate) * np.prod([c[i] for i in lhs])
            for i in lhs:
                out[i] -= v
            for i in rr:
                out[i] += v
        return out

    gen = np.random.default_rng(seed)

    def sample(count):
        c = gen.uniform(0.2, 2.0, size=(count, k))
        return c, np.array([rhs(row) for row in c])

    times = np.linspace(0.0, 2.0, 41)

    def traj(c0):
        y = integrate(rhs, np.array(c0, dtype=float), times)
        return None if y is None else {"t": times, "c0": y[0], "concentrations": y}

    trs = [traj(gen.uniform(0.3, 1.8, k)) for _ in range(4)]
    if any(t is None for t in trs):
        return None, "trajectory left the bounded region"
    c_tr, dc_tr = sample(160)
    c_ad, dc_ad = sample(80)
    ca, dca = sample(100)
    cb, dcb = sample(100)
    candidates = [_reaction_dict(r, k) for r, _ in true] + [_reaction_dict(r, k) for r in decoys]
    problem = {"species_names": [f"S{i}" for i in range(k)],
               "element_matrix": [[comp[i][e] for i in range(k)] for e in range(2)],
               "reaction_candidates": candidates, "c_train": c_tr, "dc_train": dc_tr,
               "c_adjudication": c_ad, "dc_adjudication": dc_ad,
               "stability_splits": [{"c": ca, "dc": dca}, {"c": cb, "dc": dcb}],
               "trajectories_forward": trs[:2], "trajectories_replication": trs[2:],
               "max_normalized_rmse": 1e-8, "forward_max_normalized_rmse": 2e-5,
               "replication_max_normalized_rmse": 2e-5, "max_rate_relative_drift": 1e-8,
               "conservation_tolerance": 1e-9}
    result = _search(MassActionReactionNetworkAdapter(max_reactions=3), problem)
    if not result["validated_candidates"]:
        return None, "no validated candidate"
    p = result["validated_candidates"][0]["payload"]
    eqs = [dict() for _ in range(k)]
    stoich = []
    for reaction, rate in zip(p["reactions"], p["rate_constants"]):
        m = tuple(int(v) for v in reaction["reactants"])
        st = [int(v) for v in reaction["stoichiometry"]]
        stoich.append(st)
        kr = rational(rate)
        for i, s in enumerate(st):
            if s:
                eqs[i][m] = eqs[i].get(m, 0) + kr * s
    return ([{a: b for a, b in e.items() if b != 0} for e in eqs], stoich), None


def left_null_space(stoich, k):
    """Exact basis of {w : w . s = 0 for every reaction s}, by reduced row echelon form."""
    rows = [[Fraction(v) for v in s] for s in stoich]
    piv, r = [], 0
    for c in range(k):
        p = next((i for i in range(r, len(rows)) if rows[i][c] != 0), None)
        if p is None:
            continue
        rows[r], rows[p] = rows[p], rows[r]
        rows[r] = [v / rows[r][c] for v in rows[r]]
        for i in range(len(rows)):
            if i != r and rows[i][c] != 0:
                f = rows[i][c]
                rows[i] = [a - f * b for a, b in zip(rows[i], rows[r])]
        piv.append(c)
        r += 1
    free = [c for c in range(k) if c not in piv]
    basis = []
    for f in free:
        w = [Fraction(0)] * k
        w[f] = Fraction(1)
        for i, c in enumerate(piv):
            w[c] = -rows[i][f]
        basis.append(w)
    return basis


def take(kind, label, seed0, n_want, fn, log, attempts=200):
    out, seed = [], seed0
    while len(out) < n_want and seed < seed0 + attempts:
        value, why = fn(seed)
        if value is None:
            log.append({"draw": label, "seed": seed, "skipped": why})
        else:
            out.append((seed, value))
        seed += 1
    if len(out) < n_want:
        raise RuntimeError(f"{label}: only {len(out)} of {n_want} within {attempts} seeds")
    return out


def adp_records(seeds, log):
    recs = []
    for seed, eqs in take("VF", "population", seeds["population"], 2, population_output, log):
        recs.append(record(f"ADP-VF-pop-{seed}", "VF", 2, vf_body(eqs), field="ecology", stratum="ADP",
                           source=f"population_dynamics adapter fitted to GLV seed {seed}", variables=["N1", "N2"],
                           dims=[NONE, NONE], cdims=vf_cdims(eqs, [NONE, NONE])))
    for seed, eqs in take("VF", "dynamics", seeds["dynamics"], 1, dynamics_output, log):
        recs.append(record(f"ADP-VF-dyn-{seed}", "VF", 2, vf_body(eqs), field="generic", stratum="ADP",
                           source=f"dynamics_discovery adapter fitted to polynomial field seed {seed}", variables=["u", "w"]))
    for seed, (eqs, _) in take("VF", "reaction", seeds["reaction_vf"], 1, reaction_output, log):
        k = len(eqs)
        conc = dim(N=1, L=-3)
        recs.append(record(f"ADP-VF-rxn-{seed}", "VF", k, vf_body(eqs), field="chemistry", stratum="ADP",
                           source=f"reaction_network_discovery adapter fitted to mass-action seed {seed}",
                           variables=[f"S{i}" for i in range(k)], dims=[conc] * k, cdims=vf_cdims(eqs, [conc] * k)))

    def with_laws(seed):
        value, why = reaction_output(seed)
        if value is None:
            return None, why
        eqs, stoich = value
        basis = left_null_space(stoich, len(eqs))
        return (None, "no conservation law") if not basis else ((eqs, basis), None)

    for seed, (eqs, basis) in take("IF", "reaction", seeds["reaction_if"], 4, with_laws, log):
        k = len(eqs)
        gens = [{tuple(1 if j == i else 0 for j in range(k)): w[i] for i in range(k) if w[i] != 0} for w in basis]
        recs.append(record(f"ADP-IF-rxn-{seed}", "IF", k, ";".join(poly_str(g) for g in gens), field="chemistry",
                           stratum="ADP", source=f"conservation laws of the reaction_network_discovery output, seed {seed}",
                           variables=[f"S{i}" for i in range(k)]))
    for seed, (eqs, basis) in take("PH", "reaction", seeds["reaction_ph"], 6, with_laws, log):
        k = len(eqs)
        rows = [(tuple(-1 if j == i else 0 for j in range(k)), 0) for i in range(k)]
        for w in basis:
            total = sum(w)                               # the compatibility class through c = (1, ..., 1)
            rows.append((tuple(w), total))
            rows.append((tuple(-v for v in w), -total))
        recs.append(record(f"ADP-PH-rxn-{seed}", "PH", k, ph_body(rows), field="chemistry", stratum="ADP",
                           source=f"stoichiometric compatibility class of the reaction_network_discovery output through (1, ..., 1), seed {seed}",
                           variables=[f"S{i}" for i in range(k)]))
    recs += finite_model_tables(log)
    return recs


def finite_model_tables(log, want=6):
    """The first model the finite-model search returns, per candidate control (file order) and size 2, then 3
    (up to 2,000,000 interpretations a run); exact duplicates skipped."""
    from umsd.finite_models import search_finite_models
    doc = json.load(open(os.path.join(ROOT, "src", "fixtures", "umsd_generative_candidates_v1.json")))
    out, seen = [], set()
    for size in (2, 3):
        for cand in doc["candidates"]:
            res = search_finite_models(cand, min_carrier_size=size, max_carrier_size=size,
                                       max_interpretations=2_000_000, max_formula_evaluations=200_000_000)
            w = res.model_witness
            if w is None:
                log.append({"draw": "OT", "candidate": cand["candidate_id"], "size": size, "skipped": res.status})
                continue
            binary = next(s for s in cand["signature"]["symbols"] if len(s.get("input_sorts", [])) == 2)
            interp = next(i for i in w.symbols if i.symbol_id == binary["id"])
            table = [[int(interp.values[a * size + b]) for b in range(size)] for a in range(size)]
            key = (size, tuple(map(tuple, table)))
            if key in seen:
                log.append({"draw": "OT", "candidate": cand["candidate_id"], "size": size, "skipped": "duplicate table"})
                continue
            seen.add(key)
            out.append(record(f"ADP-OT-{cand['candidate_id']}-{size}", "OT", size, ot_body(table),
                              field="finite-model search", stratum="ADP",
                              source=f"first finite model of {cand['candidate_id']} at size {size} (umsd.finite_models)"))
            if len(out) == want:
                return out
    raise RuntimeError(f"finite-model search gave only {len(out)} tables")


# --------------------------------------------------------------------------------------------------- ODEBench
FIELDS = [("epidemiology", ["infect", "epidem", "disease", "sir ", "seir", "sis "]),
          ("ecology", ["population", "predator", "prey", "species", "lotka", "competition", "harvest", "budworm",
                       "fish", "logistic"]),
          ("chemistry", ["chemical", "reaction", "enzyme", "autocatal", "brusselator", "oregonator", "glycolysis",
                         "michaelis", "catalys"]),
          ("electronics", ["circuit", "capacitor", "resistor", "rc-", "rlc"]),
          ("neuroscience", ["neuron", "fitzhugh", "nagumo", "hodgkin", "morris", "firing", "binocular"]),
          ("physics", ["pendulum", "oscillat", "spring", "duffing", "van der pol", "particle", "velocity", "friction",
                       "lorenz", "laser", "magnet", "fluid", "convection", "rossler", "rössler", "landau", "bead",
                       "falling", "charge", "dipole", "maxwell", "bloch", "gravit", "orbit", "glider"]),
          ("social", ["language", "economic", "market", "love", "romeo", "social", "opinion", "game"])]


def field_of(description):
    d = (description or "").lower()
    for name, words in FIELDS:
        if any(w in d for w in words):
            return name
    return "other"


class NotPolynomial(Exception):
    pass


def _exact_number(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return Fraction(repr(node.value)) if isinstance(node.value, float) else Fraction(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        v = _exact_number(node.operand)
        return -v if isinstance(node.op, ast.USub) else v
    raise ValueError("not a number")


def load_odebench(path):
    """The equations list, read without running anything: ast.parse, then literal values only."""
    src = open(path, encoding="utf-8").read()
    tree = ast.parse(src)
    target = next(n.value for n in tree.body if isinstance(n, ast.Assign)
                  and any(isinstance(t, ast.Name) and t.id == "equations" for t in n.targets))
    entries = []
    for node in target.elts:
        entry = {}
        for k, v in zip(node.keys, node.values):
            key = ast.literal_eval(k)
            try:
                entry[key] = ast.literal_eval(v)
            except ValueError:
                entry[key] = None                         # a value that is not a plain literal is left out
        if isinstance(entry.get("consts"), list):
            consts = []
            for vnode in next(v for k, v in zip(node.keys, node.values) if ast.literal_eval(k) == "consts").elts:
                try:
                    consts.append([_exact_number(e) for e in vnode.elts])
                except (ValueError, AttributeError):
                    consts.append(None)
            entry["consts_exact"] = consts
        entries.append(entry)
    return entries


def to_polynomial(expr, n, consts):
    """A right-hand side as {exponents: Fraction}; NotPolynomial for anything else (a function, x/x, x**y)."""
    def walk(node):
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant):
            return {(0,) * n: _exact_number(node)}
        if isinstance(node, ast.Name):
            if node.id.startswith("x_") and node.id[2:].isdigit() and int(node.id[2:]) < n:
                m = [0] * n
                m[int(node.id[2:])] = 1
                return {tuple(m): Fraction(1)}
            if node.id.startswith("c_") and node.id[2:].isdigit() and int(node.id[2:]) < len(consts):
                return {(0,) * n: consts[int(node.id[2:])]}
            raise NotPolynomial(node.id)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            p = walk(node.operand)
            return {m: -c for m, c in p.items()} if isinstance(node.op, ast.USub) else p
        if isinstance(node, ast.BinOp):
            a = walk(node.left)
            if isinstance(node.op, (ast.Pow, ast.BitXor)):   # ODEBench writes some powers as ^ (amendment 1)
                b = walk(node.right)
                if list(b) != [(0,) * n] or b[(0,) * n].denominator != 1 or b[(0,) * n] < 0:
                    raise NotPolynomial("power")
                out = {(0,) * n: Fraction(1)}
                for _ in range(int(b[(0,) * n])):
                    out = mul(out, a)
                return out
            b = walk(node.right)
            if isinstance(node.op, ast.Add):
                return add(a, b)
            if isinstance(node.op, ast.Sub):
                return add(a, {m: -c for m, c in b.items()})
            if isinstance(node.op, ast.Mult):
                return mul(a, b)
            if isinstance(node.op, ast.Div):
                if list(b) != [(0,) * n] or b[(0,) * n] == 0:
                    raise NotPolynomial("division by a non-constant")
                return {m: c / b[(0,) * n] for m, c in a.items()}
        raise NotPolynomial(type(node).__name__)

    def add(a, b):
        out = dict(a)
        for m, c in b.items():
            out[m] = out.get(m, 0) + c
        return {m: c for m, c in out.items() if c != 0}

    def mul(a, b):
        out = {}
        for m1, c1 in a.items():
            for m2, c2 in b.items():
                m = tuple(x + y for x, y in zip(m1, m2))
                out[m] = out.get(m, 0) + c1 * c2
        return {m: c for m, c in out.items() if c != 0}

    return walk(ast.parse(expr.strip(), mode="eval"))


def odebench_records(path, log):
    got = hashlib.sha256(open(path, "rb").read()).hexdigest()
    if got != ODEBENCH_SHA256:
        raise SystemExit(f"ODEBench file SHA-256 {got} is not the registered {ODEBENCH_SHA256}")
    from umsd.invariants import PolynomialVectorField, discover_polynomial_invariants
    polys = []
    for e in sorted(load_odebench(path), key=lambda e: e.get("id", 10 ** 9)):
        n, consts = e.get("dim"), (e.get("consts_exact") or [None])[0]
        if not isinstance(n, int) or n < 1 or n > 8 or consts is None or not isinstance(e.get("eq"), str):
            log.append({"draw": "ODB", "id": e.get("id"), "skipped": "dimension or constants unreadable"})
            continue
        parts = e["eq"].split("|")
        try:
            eqs = [to_polynomial(p, n, consts) for p in parts]
        except (NotPolynomial, SyntaxError, ValueError) as exc:
            log.append({"draw": "ODB", "id": e["id"], "skipped": f"not polynomial ({exc})"})
            continue
        if len(eqs) != n:
            log.append({"draw": "ODB", "id": e["id"], "skipped": "equation count differs from dim"})
            continue
        polys.append((e, eqs))
    recs = []
    for e, eqs in polys[:COMPOSITION["VF"]["ODB"]]:
        recs.append(record(f"ODB-VF-{e['id']}", "VF", e["dim"], vf_body(eqs), field=field_of(e.get("eq_description")),
                           stratum="ODB", source=f"ODEBench id {e['id']} ({e.get('source')}; sdascoli/odeformer {ODEBENCH_COMMIT[:8]})",
                           variables=[f"x_{i}" for i in range(e["dim"])]))
    fams = []
    for e, eqs in polys:
        field_ = PolynomialVectorField(tuple(f"x{i}" for i in range(e["dim"])), tuple(eqs))
        res = discover_polynomial_invariants(field_, max_degree=2)
        if res.candidates:
            gens = [dict(inv.terms) for inv in res.candidates]
            fams.append(record(f"ODB-IF-{e['id']}", "IF", e["dim"], ";".join(poly_str(g) for g in gens),
                               field=field_of(e.get("eq_description")), stratum="ODB",
                               source=f"degree <= 2 polynomial first integrals (umsd.invariants) of ODEBench id {e['id']}",
                               variables=[f"x_{i}" for i in range(e["dim"])]))
        if len(fams) == COMPOSITION["IF"]["ODB"]:
            break
    return recs, fams


# -------------------------------------------------------------------------------------------- controls
def kind_shuffled(rec):
    """The same equations and coefficient dimensions with the two variables' dimensions swapped."""
    twin = json.loads(json.dumps(rec))
    twin["id"] = rec["id"] + "-shuffled"
    twin["stratum"] = "CONTROL-SHUFFLED"
    twin["dims"] = list(reversed(rec["dims"]))
    twin["twin_of"] = rec["id"]
    return twin


def degree_shifted(rec):
    """The first term of equation 0 (monomial order) with the exponent of its lowest variable raised by one."""
    from systems import parse_poly
    n = rec["n"]
    eqs = [parse_poly(part.split(":", 1)[1], n) for part in rec["body"].split(";")]
    from systems import mono_str
    first = sorted(eqs[0], key=lambda m: mono_str(m).encode())[0]
    c = eqs[0].pop(first)
    m = list(first)
    j = next((i for i, e in enumerate(m) if e), 0)
    m[j] += 1
    eqs[0][tuple(m)] = eqs[0].get(tuple(m), 0) + c
    twin = json.loads(json.dumps(rec))
    twin.update(id=rec["id"] + "-shifted", stratum="CONTROL-SHIFTED", body=vf_body(eqs), twin_of=rec["id"],
                cdims=None, dims=None, results={})
    return twin


def main():
    dev = "--dev" in sys.argv
    seeds = DEV_SEEDS if dev else SEEDS
    log = []
    catalog = json.load(open(CATALOG))
    cat = catalog["records"]
    recs = adp_records(seeds, log)
    if not dev:
        odb_vf, odb_if = odebench_records(sys.argv[1], log)
        recs += odb_vf + odb_if
        short = COMPOSITION["IF"]["ODB"] - len(odb_if)
        fallback = [r for r in cat if r["stratum"] == "CAT-FALLBACK"][:short]
        for r in fallback:
            log.append({"draw": "IF", "fallback": r["id"], "reason": "ODEBench supplied fewer than 4 families"})
        recs += [dict(r, stratum="CAT") for r in fallback]
    recs += [r for r in cat if r["stratum"] == "CAT"]
    planted = [r for r in cat if r["stratum"] == "PLANTED"]
    bases = [r for r in cat if r["stratum"] == "CONTROL-BASE"]
    shuffled = [kind_shuffled(r) for r in bases]
    shift_from = [r for r in recs if r["kind"] == "VF" and r["stratum"] == "CAT"] + \
                 [r for r in planted if r["id"] in ("PL-SIR-1", "PL-SN-1")] + bases[:4]
    shifted = [degree_shifted(r) for r in shift_from]
    doc = {"fixtures": "UMSD-SKELETON-FIXTURES-001", "registration": "docs/prereg_umsd_skeleton_miner_001.md",
           "development_seeds": dev, "seeds": seeds, "odebench": {"commit": ODEBENCH_COMMIT, "sha256": ODEBENCH_SHA256},
           "catalog_sha256": hashlib.sha256(open(CATALOG, "rb").read()).hexdigest(),
           "drawn": recs, "planted": planted, "control_bases": bases, "kind_shuffled": shuffled,
           "degree_shifted": shifted, "log": log}
    text = json.dumps(doc, indent=1, default=str) + "\n"
    if dev:
        print(json.dumps({"drawn": len(recs), "by": sorted({(r["stratum"], r["kind"]) for r in recs}), "log": log},
                         default=str)[:3000])
        return
    with open(OUT, "w") as f:
        f.write(text)
    print(len(recs), "drawn fixtures ->", os.path.relpath(OUT), "SHA-256", hashlib.sha256(text.encode()).hexdigest())


if __name__ == "__main__":
    main()
