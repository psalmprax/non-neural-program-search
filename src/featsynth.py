"""Automatic feature synthesis: no hand-written feature list.

The system already owns a vocabulary of list operations: the language it is trying to write programs
in. A candidate feature is a tiny program built from that vocabulary plus a fixed, domain-independent
kit. Nothing in this file names a property of any particular task.

    object o      : something the interpreter exposes at a search node (the current list; in the loop
                    language the emitted list, each variable's trace, the guard-selected elements, the input)
    transform T   : identity, or one short program of the language itself (generated, then de-duplicated
                    by behaviour; not chosen by hand)
    reducer r     : len, sum, min, max, first, last
    templates     : REL   sign of r(Tt(tgt)) - r(Tc(o)), pooled over the examples          (4 values)
                    CONST is that difference zero / the same in every example / varying     (3 values)
                    LREL  is Tt(tgt) equal to / a prefix / suffix / subsequence / sub-multiset / subset of Tc(o)
                    ELEM  elementwise order of Tt(tgt) vs Tc(o) when lengths agree          (4 values)
                    FIX   is T(x) == x, for x an object or the target

pool "sym"  : the same transform on both sides (or none): these DESCRIBE the pair.
pool "full" : also T on one side only: T(o) vs tgt is a one-step look-ahead.

Selection is automatic and uses training data only: rank candidates by mutual information with the
next token, keep the top `top_mi` distinct columns, fit boosted trees, keep the K with the largest
split gain.
"""
import random
import time
from collections import Counter

import numpy as np

IDT = -1
RED = ["len", "sum", "min", "max", "first", "last"]
LRELS = ["equal", "prefix", "suffix", "subsequence", "submultiset", "subset"]
CARD = {"REL": 4, "CONST": 3, "LREL": 2, "ELEM": 4, "FIX": 2, "VAL": 42}
# What is supplied by hand, at two sizes. "minimal" is: read a number off a list at a structural position
# (its length, its first element, its last element), compare two numbers, test two lists for equality.
# Sum, min and max are not supplied there: the language can compute them (last(cumsum(x)), first(sort(x)), ...).
PROFILES = {"full": {"red": (0, 1, 2, 3, 4, 5), "lrel": (0, 1, 2, 3, 4, 5), "elem": True},
            "full+val": {"red": (0, 1, 2, 3, 4, 5), "lrel": (0, 1, 2, 3, 4, 5), "elem": True, "val": True},
            "minimal": {"red": (0, 4, 5), "lrel": (0,), "elem": False}}


def _reduce(l):
    if l:
        return (len(l), sum(l), min(l), max(l), l[0], l[-1])
    return (0, 0, 0, 0, 0, 0)


def _lrel(k, c, t):
    if k == 0:
        return c == t
    if k == 1:
        return c[:len(t)] == t
    if k == 2:
        return len(t) <= len(c) and c[len(c) - len(t):] == t
    if k == 3:
        it = iter(c)
        return all(any(v == w for w in it) for v in t)
    if k == 4:
        return not (Counter(t) - Counter(c))
    return set(t) <= set(c)


class Kit:
    """Transforms generated from a language. `fn[i]` maps a list to a list; `names[i]` is its source."""

    def __init__(self, fns, names, obj_names):
        self.fn, self.names, self.obj_names = list(fns), list(names), list(obj_names)


def list_kit(depth=1, seed=0):
    """depth 1: the 24 primitives. depth 2: also every composition of two primitives that behaves
    differently from the identity, from every shorter transform and from every earlier composition."""
    from dsl import FUNCS, NAMES
    fns, names = list(FUNCS), list(NAMES)
    if depth >= 2:
        rng = random.Random(seed)
        battery = [[rng.randint(-9, 9) for _ in range(rng.randint(0, 9))] for _ in range(80)]
        sig = lambda f: tuple(tuple(f(b)) for b in battery)
        seen = {tuple(map(tuple, battery))} | {sig(f) for f in FUNCS}
        for i, f in enumerate(FUNCS):
            for j, g in enumerate(FUNCS):
                h = (lambda f, g: lambda x: g(f(x)))(f, g)
                sg = sig(h)
                if sg in seen or all(len(v) == 0 for v in sg):
                    continue
                seen.add(sg)
                fns.append(h)
                names.append(f"{NAMES[j]}.{NAMES[i]}")          # g after f
    return Kit(fns, names, ["cur"])


_STMT = ["a += x", "a -= x", "a = x", "a = x if x > a else a", "a = x if x < a else a", "a += 1", "a = -a", "a *= 2", "a += b", "a = b",
         "b = a", "b = x", "b += 1", "b += x", "b = -b",
         "out.append(x)", "out.append(a)", "out.append(b)", "out.append(a + x)", "out.append(x - a)", "out.append(x - b)"]
_COND = ["x > 0", "x % 2 == 0", "x > a", "x < a", "x != b", "a > b", "a % 2 == 0"]


def compile_body(body):
    """A loop body of the loop language as a compiled Python function list -> emitted list. Same semantics as
    reglang.run_body(body, xs)[0], with [] where run_body reports an overflow (checked in test_featsynth.py)."""
    import reglang as R
    lines, guard = ["def f(xs):", "    a = b = 0", "    out = []", "    for x in xs:"], None
    for t in body:
        if t >= R.G0:
            guard = _COND[t - R.G0]
        else:
            lines.append("        " + (f"if {guard}: " if guard else "") + _STMT[t])
            guard = None
    lines += [f"        if a > {R.CAP} or a < -{R.CAP} or b > {R.CAP} or b < -{R.CAP}: return []", "    return out"]
    ns = {}
    exec("\n".join(lines), ns)
    return ns["f"]


def loop_kit(max_len=2, seed=0, compiled=True):
    """Every grammatical loop body of at most `max_len` tokens that emits something, used as a list
    transformer; bodies that behave identically on a random battery are merged (first one kept)."""
    import itertools
    import reglang as R
    rng = random.Random(seed)
    battery = [[rng.randint(-9, 9) for _ in range(rng.randint(0, 8))] for _ in range(60)]

    def interp(body):
        def f(lst):
            r = R.run_body(body, lst)
            return [] if r is None else r[0]
        return f
    fns, names, bodies, seen = [], [], [], {tuple(map(tuple, battery))}        # identity is excluded
    for n in range(1, max_len + 1):
        for body in itertools.product(range(R.NT), repeat=n):
            if not R.grammatical(list(body)) or not any(t in R.EMITS for t in body):
                continue
            f = interp(body)
            sig = tuple(tuple(f(b)) for b in battery)
            if sig in seen or all(len(s) == 0 for s in sig):
                continue
            seen.add(sig)
            fns.append(compile_body(body) if compiled else f)
            bodies.append(body)
            names.append("{" + "; ".join(R.NAMES[t] for t in body) + "}")
    kit = Kit(fns, names, ["emitted", "trace_a", "trace_b", "guarded", "input"])
    kit.bodies = bodies
    return kit


def build_pool(kit, kind, profile="full"):
    nT, nO = len(kit.fn), len(kit.obj_names)
    P = PROFILES[profile]
    pairs = [(IDT, IDT)] + [(T, T) for T in range(nT)]
    if kind == "full":
        pairs += [(T, IDT) for T in range(nT)] + [(IDT, T) for T in range(nT)]
    specs = []
    for o in range(nO):
        for tc, tt in pairs:
            for r in P["red"]:
                specs += [("REL", r, o, tc, tt), ("CONST", r, o, tc, tt)]
                if P.get("val"):                      # VAL: the exact difference when it is the same in every example
                    specs.append(("VAL", r, o, tc, tt))
            specs += [("LREL", k, o, tc, tt) for k in P["lrel"]]
            if P["elem"]:
                specs.append(("ELEM", 0, o, tc, tt))
    for T in range(nT):
        specs += [("FIX", 0, o, T, IDT) for o in range(nO + 1)]      # o == nO means the target
    return specs


def describe(spec, kit):
    kind, a, o, tc, tt = spec
    nm = lambda T, x: x if T == IDT else f"{kit.names[T]}({x})"
    if kind == "FIX":
        x = "tgt" if o == len(kit.obj_names) else kit.obj_names[o]
        return f"{nm(tc, x)} == {x}"
    c, t = nm(tc, kit.obj_names[o]), nm(tt, "tgt")
    if kind == "REL":
        return f"{RED[a]}({t}) <=> {RED[a]}({c})"
    if kind == "VAL":
        return f"{RED[a]}({t}) - {RED[a]}({c}) exact value"
    if kind == "CONST":
        return f"{RED[a]}({t}) - {RED[a]}({c}) constant?"
    if kind == "LREL":
        return f"{t} {LRELS[a]} of {c}"
    return f"{t} elementwise vs {c}"


class Featurizer:
    """Computes feature specs for (objects, tgt). Work on the target and on `static` objects (ones that do
    not change during a task, e.g. the input) is cached per task."""

    def __init__(self, specs, kit, static=()):
        self.specs, self.kit = list(specs), kit
        self.cards = [CARD[s[0]] for s in specs]
        nO = len(kit.obj_names)
        self.nO, self.static = nO, set(static)
        need = [set() for _ in range(nO + 1)]            # transforms needed per side (last = target)
        red = [set() for _ in range(nO + 1)]
        for kind, a, o, tc, tt in specs:
            if kind == "FIX":
                need[o] |= {tc, IDT}
            else:
                need[o].add(tc)
                need[nO].add(tt)
                if kind in ("REL", "CONST", "VAL"):
                    red[o].add(tc)
                    red[nO].add(tt)
        self.need, self.red = [sorted(s) for s in need], [sorted(s) for s in red]
        self.n_transforms = sum(len([T for T in s if T != IDT]) for i, s in enumerate(self.need) if i not in self.static and i != nO)
        self._tgt = None
        self._cache = {}

    def _side(self, lists, i):
        fn = self.kit.fn
        tr = {T: (lists if T == IDT else [fn[T](x) for x in lists]) for T in self.need[i]}
        rd = {T: [_reduce(l) for l in tr[T]] for T in self.red[i]}
        return tr, rd

    def __call__(self, objs, tgt):
        nO = self.nO
        if self._tgt is not tgt:
            self._tgt = tgt
            self._cache = {nO: self._side(tgt, nO)}
            for i in self.static:
                self._cache[i] = self._side(objs[i], i)
        sides = [self._cache[i] if i in self._cache else self._side(objs[i], i) for i in range(nO)] + [self._cache[nO]]
        tt, rt = sides[nO]
        n = len(tgt)
        out = []
        for kind, a, o, Tc, Tt in self.specs:
            if kind == "VAL":
                A, B = sides[o][1][Tc], rt[Tt]
                d = {B[e][a] - A[e][a] for e in range(n)}
                v = d.pop() if len(d) == 1 else None
                out.append(v + 20 if v is not None and -20 <= v <= 20 else 41)
            elif kind == "REL" or kind == "CONST":
                A, B = sides[o][1][Tc], rt[Tt]
                d = [B[e][a] - A[e][a] for e in range(n)]
                if kind == "REL":
                    if all(x < 0 for x in d):
                        out.append(0)
                    elif all(x == 0 for x in d):
                        out.append(1)
                    elif all(x > 0 for x in d):
                        out.append(2)
                    else:
                        out.append(3)
                else:
                    out.append(0 if not any(d) else (1 if all(x == d[0] for x in d) else 2))
            elif kind == "LREL":
                A, B = sides[o][0][Tc], tt[Tt]
                out.append(int(all(_lrel(a, A[e], B[e]) for e in range(n))))
            elif kind == "ELEM":
                A, B = sides[o][0][Tc], tt[Tt]
                if all(len(A[e]) == len(B[e]) for e in range(n)):
                    gt = all(y > x for e in range(n) for x, y in zip(A[e], B[e]))
                    lt = all(y < x for e in range(n) for x, y in zip(A[e], B[e]))
                    out.append(0 if gt else (1 if lt else 2))
                else:
                    out.append(3)
            else:
                X = sides[o][0]
                out.append(int(X[Tc] == X[IDT]))
        return tuple(out)


def mutual_info(col, y, card, k):
    J = np.bincount(col * k + y, minlength=card * k).reshape(card, k).astype(float)
    J /= J.sum()
    px, py = J.sum(1, keepdims=True), J.sum(0, keepdims=True)
    nz = J > 0
    return float((J[nz] * np.log(J[nz] / (px @ py)[nz])).sum())


def select(tasks, kit, kind, make_proto, n_classes, hist_cols, static=(), K=120, top_mi=300, seed=0, profile="full"):
    """Returns (selected specs, log). `make_proto(featurizer)` builds the protocol used everywhere else."""
    import lightgbm as lgb
    t0 = time.time()
    specs = build_pool(kit, kind, profile)
    F = Featurizer(specs, kit, static)
    proto = make_proto(F)
    X, y = proto.dataset(tasks)
    nf = len(specs)
    t_pool = time.time() - t0
    mi = np.array([mutual_info(X[:, j], y, F.cards[j], n_classes) if X[:, j].min() != X[:, j].max() else 0.0 for j in range(nf)])
    seen, keep = set(), []
    for j in np.argsort(-mi, kind="stable"):         # ties (identical columns) -> the simplest candidate first
        if mi[j] <= 0 or len(keep) >= top_mi:
            break
        h = X[:, j].tobytes()
        if h in seen:
            continue                                   # identical column to one already kept
        seen.add(h)
        keep.append(int(j))
    cols = keep + list(range(nf, nf + hist_cols))
    cut = int(0.85 * len(y))
    dtr = lgb.Dataset(X[:cut][:, cols], y[:cut], categorical_feature=list(range(len(cols))), free_raw_data=False)
    dva = lgb.Dataset(X[cut:][:, cols], y[cut:], categorical_feature=list(range(len(cols))), reference=dtr)
    bst = lgb.train(dict(objective="multiclass", num_class=n_classes, learning_rate=0.1, num_leaves=31, min_data_in_leaf=5,
                         feature_fraction=0.5, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, cat_smooth=5,
                         min_data_per_group=5, verbose=-1, num_threads=1, seed=seed),
                    dtr, num_boost_round=200, valid_sets=[dva], callbacks=[lgb.early_stopping(20, verbose=False)])
    gain = bst.feature_importance("gain")[:len(keep)]
    top = [keep[i] for i in np.argsort(-gain)[:K] if gain[i] > 0]
    log = {"transforms": len(kit.fn), "pool": nf, "rows": int(len(y)), "pool_s": t_pool, "select_s": time.time() - t0 - t_pool,
           "kept_by_mi": len(keep), "selected": len(top), "top": [describe(specs[j], kit) for j in top[:12]]}
    return [specs[j] for j in top], log


def select_added(tasks, kit, base_specs, cand_specs, make_proto, n_classes, hist_cols, static=(), K_add=40, top_mi=300, seed=0):
    """Stage-wise selection: keep `base_specs` untouched and add at most `K_add` of `cand_specs`.
    Candidates are ranked by mutual information with the next token; the best `top_mi` distinct ones (distinct
    from each other and from every base column) enter boosted trees together with the base features, and the
    `K_add` candidates with the largest split gain are kept. Returns (base + added, log)."""
    import lightgbm as lgb
    t0 = time.time()
    specs = list(base_specs) + list(cand_specs)
    nb, nf = len(base_specs), len(base_specs) + len(cand_specs)
    F = Featurizer(specs, kit, static)
    X, y = make_proto(F).dataset(tasks)
    t_pool = time.time() - t0
    seen = {X[:, j].tobytes() for j in range(nb)}
    mi = np.array([mutual_info(X[:, j], y, F.cards[j], n_classes) if X[:, j].min() != X[:, j].max() else 0.0 for j in range(nb, nf)])
    keep = []
    for j in np.argsort(-mi, kind="stable"):
        if mi[j] <= 0 or len(keep) >= top_mi:
            break
        h = X[:, nb + j].tobytes()
        if h in seen:
            continue
        seen.add(h)
        keep.append(nb + int(j))
    added = []
    if keep:
        cols = list(range(nb)) + keep + list(range(nf, nf + hist_cols))
        cut = int(0.85 * len(y))
        dtr = lgb.Dataset(X[:cut][:, cols], y[:cut], categorical_feature=list(range(len(cols))), free_raw_data=False)
        dva = lgb.Dataset(X[cut:][:, cols], y[cut:], categorical_feature=list(range(len(cols))), reference=dtr)
        bst = lgb.train(dict(objective="multiclass", num_class=n_classes, learning_rate=0.1, num_leaves=31, min_data_in_leaf=5,
                             feature_fraction=0.5, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, cat_smooth=5,
                             min_data_per_group=5, verbose=-1, num_threads=1, seed=seed),
                        dtr, num_boost_round=200, valid_sets=[dva], callbacks=[lgb.early_stopping(20, verbose=False)])
        gain = bst.feature_importance("gain")[nb:nb + len(keep)]
        added = [keep[i] for i in np.argsort(-gain)[:K_add] if gain[i] > 0]
    log = {"candidates": len(cand_specs), "rows": int(len(y)), "pool_s": t_pool, "select_s": time.time() - t0 - t_pool,
           "kept_by_mi": len(keep), "added": len(added), "top_added": [describe(specs[j], kit) for j in added[:12]]}
    return list(base_specs) + [specs[j] for j in added], log
