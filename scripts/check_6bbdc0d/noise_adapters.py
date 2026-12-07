"""The dynamics, reaction-network, population and materials adapters away from exact data.

Usage: noise_adapters.py SRC OUT.json [--seeds N] [--adapter NAME ...] [--scenario TEXT ...]
                         [--rule-on-adjudication-only]

Every test these four adapters shipped with uses exact data. This script runs each adapter,
with its default thresholds, on N seeds (five unless told otherwise) of:

  planted   a model inside the adapter's family, with Gaussian noise of 0%, 1%, 3%, 5% and 10%
            (standard deviation as a share of the spread of the quantity it is added to:
            derivatives, trajectories, properties)
  null      a target that does not depend on the inputs
  other     data from a model outside the adapter's family, with 1% noise

and on a few scenarios that change one tolerance. For each run it records how many candidates
were proposed and validated, and sorts the validated ones into the planted support, supports
that contain the planted one plus extra terms, and anything else. For the runs without a
planted model every validated support is listed. A run that ends in an error is counted as an
error, not as "nothing validated". Candidates turned away by the rule that every term must help
are counted separately for the adjudication split and for the stability splits; code from
before that rule existed gives zero for both.

SRC is the source directory to import, so the same script measures any commit. --scenario keeps
the scenarios whose name contains the text.

--rule-on-adjudication-only is an ablation for code that has the term rule: it switches the rule
off on the stability splits (every scenario here has two of them) and leaves it on the
adjudication split, to show what one held-out split lets through. The output then says so.
"""
import sys, json, time, collections, argparse
import numpy as np
parser = argparse.ArgumentParser()
parser.add_argument("src"); parser.add_argument("out")
parser.add_argument("--seeds", type=int, default=5)
parser.add_argument("--adapter", action="append", default=[])
parser.add_argument("--scenario", action="append", default=[])
parser.add_argument("--rule-on-adjudication-only", action="store_true")
ARGS = parser.parse_args()
SRC, OUT, ONLY = ARGS.src, ARGS.out, set(ARGS.adapter)
sys.path.insert(0, SRC)
import scientific_search as S
from dynamics_discovery import PolynomialDynamicsAdapter
from reaction_network_discovery import MassActionReactionNetworkAdapter
from population_dynamics import GeneralizedLotkaVolterraAdapter
from materials_discovery import MaterialsStructurePropertyAdapter, _structure_features, _FEATURES

if ARGS.rule_on_adjudication_only:
    import dynamics_discovery, reaction_network_discovery, population_dynamics, materials_discovery
    for module in (dynamics_discovery, reaction_network_discovery, population_dynamics, materials_discovery):
        def adjudication_only(predict, model, reduced_models, splits, *, gain, _rule=module.term_support_on_splits):
            splits = list(splits)
            if len(splits) == 1:                     # the adjudication split: the rule as it is
                return _rule(predict, model, reduced_models, splits, gain=gain)
            return [], [[] for _ in splits]          # the stability splits: every term counted as helping
        module.term_support_on_splits = adjudication_only

SEEDS = range(ARGS.seeds)
BUDGET = S.ScientificBudget(time_limit_seconds=300, max_candidates=5000)
LEVELS = [("exact", 0.0), ("noise 1%", 0.01), ("noise 3%", 0.03), ("noise 5%", 0.05), ("noise 10%", 0.10)]


def rk4(f, x0, times, sub=20):
    """Reference solution: classical RK4 with `sub` substeps per reported interval."""
    out = [np.asarray(x0, dtype=float)]
    x = out[0].copy()
    for a, b in zip(times[:-1], times[1:]):
        h = (b - a) / sub
        for _ in range(sub):
            k1 = f(x); k2 = f(x + 0.5 * h * k1); k3 = f(x + 0.5 * h * k2); k4 = f(x + h * k3)
            x = x + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        out.append(x.copy())
    return np.asarray(out)


def noisy(rng, values, level):
    values = np.asarray(values, dtype=float)
    if level == 0:
        return values.copy()
    spread = np.std(values, axis=0, keepdims=True)
    return values + rng.normal(0.0, 1.0, size=values.shape) * level * spread


# ------------------------------------------------------------------ dynamics
def lotka_volterra(x):
    x = np.atleast_2d(x)
    return np.column_stack([1.0 * x[:, 0] - 0.5 * x[:, 0] * x[:, 1], -0.8 * x[:, 1] + 0.3 * x[:, 0] * x[:, 1]])


def saturating_predation(x):
    """Rosenzweig-MacArthur: the predation term saturates, so it is not a polynomial."""
    x = np.atleast_2d(x)
    eaten = x[:, 0] * x[:, 1] / (1.0 + x[:, 0])
    return np.column_stack([x[:, 0] * (1.0 - x[:, 0] / 4.0) - eaten, -0.5 * x[:, 1] + 0.8 * eaten])


def dynamics_problem(seed, level, kind):
    rng = np.random.default_rng(1000 + seed)
    f = saturating_predation if kind == "other" else lotka_volterra

    def sample(n):
        x = rng.uniform(0.5, 3.0, size=(n, 2))
        dx = rng.normal(0, 1, size=(n, 2)) if kind == "null" else noisy(rng, f(x), level)
        return x, dx

    def trajectories(k):
        times = np.linspace(0.0, 2.0, 41)
        rows = []
        for _ in range(k):
            x0 = rng.uniform(0.7, 2.5, size=2)
            if kind == "null":
                states = np.tile(x0, (len(times), 1)) + rng.normal(0, 0.05, size=(len(times), 2))
            else:
                states = noisy(rng, rk4(lambda s: f(s)[0], x0, times), level)
            rows.append({"t": times, "x0": states[0], "states": states})
        return rows

    xt, dxt = sample(200); xa, dxa = sample(100); s1 = sample(120); s2 = sample(120)
    return {"x_train": xt, "dx_train": dxt, "x_adjudication": xa, "dx_adjudication": dxa,
            "stability_splits": [{"x": s1[0], "dx": s1[1]}, {"x": s2[0], "dx": s2[1]}],
            "trajectories_forward": trajectories(3), "trajectories_replication": trajectories(3),
            "state_names": ["prey", "predator"]}


def dynamics_support(payload):
    return frozenset("*".join(f"x{v}" for v in term) for term in payload["terms"])


# ------------------------------------------------------------------ reaction network
K1, K2 = 0.7, 0.4
LIBRARY = [{"reactants": {"A": 1}, "products": {"B": 1}}, {"reactants": {"B": 1}, "products": {"C": 1}},
           {"reactants": {"A": 1}, "products": {"C": 1}}, {"reactants": {"B": 1}, "products": {"A": 1}},
           {"reactants": {"C": 1}, "products": {"B": 1}}, {"reactants": {"A": 2}, "products": {"C": 1}}]


def chain(c):
    c = np.atleast_2d(c)
    r1, r2 = K1 * c[:, 0], K2 * c[:, 1]
    return np.column_stack([-r1, r1 - r2, r2])


def saturating_first_step(c):
    """A -> B at a Michaelis-Menten rate, which no mass-action reaction in the library has."""
    c = np.atleast_2d(c)
    r1, r2 = 1.0 * c[:, 0] / (0.5 + c[:, 0]), K2 * c[:, 1]
    return np.column_stack([-r1, r1 - r2, r2])


def reaction_problem(seed, level, kind, tolerance=None):
    rng = np.random.default_rng(2000 + seed)
    f = saturating_first_step if kind == "other" else chain

    def sample(n):
        c = rng.uniform(0.1, 2.0, size=(n, 3))
        dc = rng.normal(0, 0.3, size=(n, 3)) if kind == "null" else noisy(rng, f(c), level)
        return c, dc

    def trajectories(k):
        times = np.linspace(0.0, 2.0, 41)
        rows = []
        for _ in range(k):
            c0 = rng.uniform(0.3, 2.0, size=3)
            if kind == "null":
                conc = np.tile(c0, (len(times), 1)) + rng.normal(0, 0.02, size=(len(times), 3))
            else:
                conc = noisy(rng, rk4(lambda s: f(s)[0], c0, times), level)
            conc = np.maximum(conc, 0.0)
            rows.append({"t": times, "c0": conc[0], "concentrations": conc})
        return rows

    ct, dct = sample(200); ca, dca = sample(100); s1 = sample(120); s2 = sample(120)
    library = [r for r in LIBRARY if not (kind == "missing" and r == LIBRARY[1])]
    problem = {"species_names": ["A", "B", "C"], "element_matrix": [[1, 1, 1]], "reaction_candidates": library,
               "c_train": ct, "dc_train": dct, "c_adjudication": ca, "dc_adjudication": dca,
               "stability_splits": [{"c": s1[0], "dc": s1[1]}, {"c": s2[0], "dc": s2[1]}],
               "trajectories_forward": trajectories(3), "trajectories_replication": trajectories(3)}
    if tolerance is not None:
        problem["conservation_tolerance"] = tolerance
    return problem


def reaction_support(payload):
    def side(counts):
        return "+".join(("" if n == 1 else str(n)) + "ABC"[i] for i, n in enumerate(counts) if n)
    return frozenset(f"{side(r['reactants'])}->{side(r['products'])}" for r in payload["reactions"])


# ------------------------------------------------------------------ population
GROWTH = np.array([1.0, 0.6])
INTERACTION = np.array([[-0.2, -0.05], [0.0, -0.1]])


def competition(n):
    n = np.atleast_2d(n)
    return n * (GROWTH[None, :] + n @ INTERACTION.T)


def allee(n):
    """The first population declines when rare: per-head growth is a parabola, not a line."""
    n = np.atleast_2d(n)
    first = 0.5 * (n[:, 0] / 1.5 - 1.0) * (1.0 - n[:, 0] / 5.0) - 0.05 * n[:, 1]
    return n * np.column_stack([first, 0.6 - 0.1 * n[:, 1]])


def population_problem(seed, level, kind, absent=0, tolerance=None):
    rng = np.random.default_rng(3000 + seed)
    f = allee if kind == "other" else competition

    def sample(k):
        n = rng.uniform(0.25, 6.0, size=(k, 2))
        dn = rng.normal(0, 1, size=(k, 2)) if kind == "null" else noisy(rng, f(n), level)
        return n, dn

    def trajectories(k):
        times = np.linspace(0.0, 1.2, 49)
        rows = []
        for _ in range(k):
            n0 = rng.uniform(0.5, 5.0, size=2)
            if kind == "null":
                ab = np.tile(n0, (len(times), 1)) + rng.normal(0, 0.05, size=(len(times), 2))
            else:
                ab = noisy(rng, rk4(lambda s: f(s)[0], n0, times), level)
            ab = np.maximum(ab, 0.0)
            rows.append({"t": times, "n0": ab[0], "abundances": ab})
        return rows

    nt, dnt = sample(200); na, dna = sample(100); s1 = sample(120); s2 = sample(120)
    problem = {"population_names": ["first", "second"], "n_train": nt, "dn_train": dnt,
               "n_adjudication": na, "dn_adjudication": dna,
               "stability_splits": [{"n": s1[0], "dn": s1[1]}, {"n": s2[0], "dn": s2[1]}],
               "trajectories_forward": trajectories(3), "trajectories_replication": trajectories(3),
               "interaction_candidates": [(0, 0), (0, 1), (1, 0), (1, 1)]}
    if absent:          # samples in which the first population is absent, its measured rate of change noisy
        for key in ("train", "adjudication"):
            n = np.column_stack([np.zeros(absent), rng.uniform(0.25, 6.0, size=absent)])
            dn = f(n) + level * np.std(problem[f"dn_{key}"], axis=0, keepdims=True) * rng.normal(size=n.shape)
            problem[f"n_{key}"] = np.vstack([problem[f"n_{key}"], n])
            problem[f"dn_{key}"] = np.vstack([problem[f"dn_{key}"], dn])
    if tolerance is not None:
        problem["boundary_tolerance"] = tolerance
    return problem


def population_support(payload):
    return frozenset(f"{source}on{target}" for target, source in payload["interactions"])


# ------------------------------------------------------------------ materials
PAIRS = [("Si", "O"), ("Na", "Cl"), ("Mg", "O"), ("Al", "O"), ("Ti", "O"), ("Fe", "O"), ("Cu", "O"), ("Ca", "O"),
         ("Zn", "S"), ("C", "Si"), ("K", "Cl"), ("Zr", "O"), ("Ni", "O"), ("Ag", "I"), ("Ba", "O")]


def structures(rng, count):
    rows = []
    for index in range(count):
        left, right = PAIRS[index % len(PAIRS)]
        scale = float(rng.uniform(3.2, 6.8))
        lattice = np.diag([scale, scale * rng.uniform(0.9, 1.1), scale * rng.uniform(0.9, 1.1)])
        rows.append({"species": [left, right], "fractional_positions": [[0.0, 0.0, 0.0], [0.5, 0.5, 0.5]],
                     "lattice": lattice, "neighbor_cutoff_angstrom": 3.8})
    return rows


def materials_problem(seed, level, kind):
    rng = np.random.default_rng(4000 + seed)

    def split(count):
        rows = structures(rng, count)
        values = np.vstack([_structure_features(row) for row in rows])
        z = values[:, _FEATURES.index("mean_atomic_number")]
        if kind == "null":
            target = 3.0 + rng.normal(0, 0.5, size=count)
        elif kind == "other":                       # curved in the descriptor; the family is linear
            target = noisy(rng, 1.5 + 0.002 * z ** 2, level)
        else:
            target = noisy(rng, 1.5 + 0.08 * z, level)
        return rows, target

    train, adj, sa, sb, fwd, rep = split(60), split(30), split(30), split(30), split(30), split(30)
    return {"target_unit": "eV", "samples_train": train[0], "properties_train": train[1],
            "samples_adjudication": adj[0], "properties_adjudication": adj[1],
            "stability_splits": [{"structures": sa[0], "properties": sa[1]}, {"structures": sb[0], "properties": sb[1]}],
            "samples_forward": fwd[0], "properties_forward": fwd[1],
            "samples_replication": rep[0], "properties_replication": rep[1]}


def materials_support(payload):
    return frozenset(payload["features"])


CASES = {
    "dynamics": (lambda: PolynomialDynamicsAdapter(max_degree=2, max_terms=4), dynamics_problem, dynamics_support,
                 frozenset({"x0", "x1", "x0*x1"}), [("other: saturating predation, noise 1%", 0.01, "other", {})]),
    "reaction_network": (lambda: MassActionReactionNetworkAdapter(max_reactions=3), reaction_problem, reaction_support,
                         frozenset({"A->B", "B->C"}),
                         [("other: Michaelis-Menten first step, noise 1%, conservation tolerance 0.05", 0.01, "other", {"tolerance": 0.05}),
                          ("other: true second step missing from the library, noise 1%, conservation tolerance 0.05", 0.01, "missing", {"tolerance": 0.05}),
                          ("planted, noise 1%, conservation tolerance 0.05", 0.01, "planted", {"tolerance": 0.05}),
                          ("planted, noise 3%, conservation tolerance 0.2", 0.03, "planted", {"tolerance": 0.2}),
                          ("null, conservation tolerance 2.0", 0.0, "null", {"tolerance": 2.0})]),
    "population": (lambda: GeneralizedLotkaVolterraAdapter(max_interactions=4), population_problem, population_support,
                   frozenset({"0on0", "1on0", "1on1"}),
                   [("other: Allee effect, noise 1%", 0.01, "other", {}),
                    ("planted, noise 1%, 20 samples with the first population absent", 0.01, "planted", {"absent": 20}),
                    ("planted, noise 1%, 20 samples with the first population absent, boundary tolerance 0.05",
                     0.01, "planted", {"absent": 20, "tolerance": 0.05})]),
    "materials": (lambda: MaterialsStructurePropertyAdapter(max_terms=2), materials_problem, materials_support,
                  frozenset({"mean_atomic_number"}), [("other: property curved in the descriptor, noise 1%", 0.01, "other", {})]),
}

out = {}
for name, (make_adapter, make_problem, support_of, planted, extra) in CASES.items():
    if ONLY and name not in ONLY:
        continue
    scenarios = [(f"planted, {label}", level, "planted", {}) for label, level in LEVELS]
    scenarios += [("null", 0.0, "null", {})] + extra
    if ARGS.scenario:
        scenarios = [row for row in scenarios if any(text in row[0] for text in ARGS.scenario)]
    rows = []
    for label, level, kind, options in scenarios:
        started = time.time()
        has_planted = kind == "planted"
        per_seed = []
        for seed in SEEDS:
            result = S.run_scientific_search(make_adapter(), make_problem(seed, level, kind, **options), budget=BUDGET)
            supports = [support_of(c["payload"]) for c in result["validated_candidates"]]
            stops = collections.Counter()
            term_rule = collections.Counter()
            for row in result["assessments"]:
                if row.get("status") != "validated":
                    stage = row["stages"][-1] if row.get("stages") else {}
                    stops[f"{row.get('status')}@{stage.get('stage', '-')}"] += 1
                    evidence = str(stage.get("evidence", ""))
                    term_rule["adjudication"] += "can be removed without losing held-out accuracy" in evidence
                    term_rule["stability"] += "does not help on an independent split" in evidence
            per_seed.append({
                "seed": seed, "decision": result["decision"], "proposed": result["proposed"],
                "error": result.get("error"),
                "adapter_errors": sum(row.get("status") == "adapter-error" for row in result["assessments"]),
                "validated": len(supports),
                "planted": sum(s == planted for s in supports) if has_planted else None,
                "planted_plus_extra_terms": sum(s > planted for s in supports) if has_planted else None,
                "other": sum(not s >= planted for s in supports) if has_planted else None,
                "validated_supports": sorted(" , ".join(sorted(s)) for s in supports), "stopped_at": dict(stops),
                "turned_away_by_the_term_rule_at_adjudication": term_rule["adjudication"],
                "turned_away_by_the_term_rule_at_stability": term_rule["stability"]})
        row = {"scenario": label, "runs": len(per_seed),
               "runs_ending_in_an_error": sum(r["error"] is not None for r in per_seed),
               "candidates_ending_in_an_adapter_error": sum(r["adapter_errors"] for r in per_seed),
               "proposed_per_run": [r["proposed"] for r in per_seed],
               "validated_per_run": [r["validated"] for r in per_seed],
               "runs_with_anything_validated": sum(r["validated"] > 0 for r in per_seed),
               "decisions": dict(collections.Counter(r["decision"] for r in per_seed)),
               "turned_away_by_the_term_rule_at_adjudication":
                   sum(r["turned_away_by_the_term_rule_at_adjudication"] for r in per_seed),
               "turned_away_by_the_term_rule_at_stability":
                   sum(r["turned_away_by_the_term_rule_at_stability"] for r in per_seed),
               "seconds": round(time.time() - started, 1), "per_seed": per_seed}
        if has_planted:
            row.update({"runs_with_planted_validated": sum(r["planted"] > 0 for r in per_seed),
                        "runs_with_only_planted_validated": sum(r["planted"] == 1 and r["validated"] == 1 for r in per_seed),
                        "validated_planted_plus_extra_terms": sum(r["planted_plus_extra_terms"] for r in per_seed),
                        "validated_other": sum(r["other"] for r in per_seed)})
        rows.append(row)
        print(name, json.dumps({k: v for k, v in row.items() if k != "per_seed"}), flush=True)
        if not has_planted or row.get("validated_other"):
            listed = collections.Counter(s for r in per_seed for s in r["validated_supports"]
                                         if not has_planted or not frozenset(s.split(" , ")) >= planted)
            print("   validated supports:", dict(listed), flush=True)
    out[name] = rows
if ARGS.rule_on_adjudication_only:
    out["ablation"] = "term rule switched off on the stability splits, left on the adjudication split"
json.dump(out, open(OUT, "w"), indent=1)
