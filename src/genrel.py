"""Study 21: the state model's relations, generated from the language instead of written by hand.

Study 20's state model reads 42 relations between a variable and the target that were written by hand for the
DeepCoder-style language. Here the relations come from the feature generator of studies 4 and 11 (featsynth.py),
which knows nothing about any particular language:

  transforms   every function of the language that takes one list (30 of the 38), nothing chosen by hand;
               a number counts as a list of one element
  candidates   featsynth's pool "full": for a variable x and the target, compare T(x) with T(target), T(x) with the
               target (one step ahead), x with T(target) (one step back) and x with the target, through its fixed
               kit (six reducers; equal / prefix / suffix / subsequence / sub-multiset / subset; elementwise order),
               each pooled over the five examples; plus "T leaves x unchanged" and "T leaves the target unchanged"
  indicators   every value of every candidate as a yes/no column (1,789 candidates, 4,792 columns)
  state        for each selected column: does ANY variable of the state have it, and does the NEWEST variable
               have it (the same two views study 20 used), plus the two types (newest variable, target)
  selection    automatic, on training traces only: fit boosted trees on every column against "this state is on
               a path", keep the K columns with the largest gain

  make_kit, pool        the transforms and the candidate relations
  select                the selection on raw traces (distsearch.collect(..., raw=True))
  GenRel                the selected relations as a plug-in for distsearch (search, traces, state model)
  graded_pool, select_graded, GradedRel   the same construction with graded templates (see below)
  Union                 several relation sets side by side
"""
import time

import numpy as np

import deepcoder as DC
import distsearch as DS
import featsynth as FS

BINARY = ("LREL", "FIX")
VALUE_NAMES = {"REL": ["target smaller", "equal", "target larger", "mixed"], "CONST": ["zero", "constant", "varying"],
               "ELEM": ["target larger everywhere", "target smaller everywhere", "other", "lengths differ"]}


def as_list(v):
    return v if isinstance(v, list) else [v]


CLAMP = 10 ** 15


def make_kit(clamp=None):
    """Every function of the language with one list argument, as a transform list -> list. With `clamp` every
    resulting number is limited to +-clamp, so that the compiled relations of study 22 (64-bit integers) and
    Python (unbounded integers) see the same lists; only running products ever get that large."""
    idx = [i for i, (_, a, _, _) in enumerate(DC.FUNCS) if a == (DC.L_,)]

    def wrap(f):
        def g(x):
            y = f(x)
            y = [] if y is None else (y if isinstance(y, list) else [y])
            return y if clamp is None else [clamp if v > clamp else -clamp if v < -clamp else v for v in y]
        return g
    return FS.Kit([wrap(DC.FUNCS[i][3]) for i in idx], [DC.NAMES[i] for i in idx], ["x"])


def pool(kit, side="both"):
    """(candidate relations, yes/no columns as (candidate, value)). side="target": only candidates that transform
    the target or nothing, so that no function is ever run on a state's variable."""
    specs = FS.build_pool(kit, "full", "full")
    if side == "target":
        specs = [s for s in specs if (s[2] == 1 if s[0] == "FIX" else s[3] == FS.IDT)]
    cols = []
    for j, sp in enumerate(specs):
        cols += [(j, 1)] if sp[0] in BINARY else [(j, c) for c in range(FS.CARD[sp[0]])]
    return specs, cols


def describe(spec, value, kit):
    d = FS.describe(spec, kit)
    return d if spec[0] in BINARY else f"{d}: {VALUE_NAMES[spec[0]][value]}"


def mutual_info_binary(M, y):
    """Mutual information (nats) of every yes/no column of M with the yes/no label y."""
    n = float(len(y))
    n1 = float(y.sum())
    a = M[y == 1].sum(0).astype(np.float64)                    # column yes, label yes
    b = M[y == 0].sum(0).astype(np.float64)                    # column yes, label no
    out = np.zeros(M.shape[1])
    for cnt, row, col in ((a, n1, a + b), (b, n - n1, a + b), (n1 - a, n1, n - a - b), (n - n1 - b, n - n1, n - a - b)):
        ok = cnt > 0
        out[ok] += cnt[ok] / n * np.log(cnt[ok] * n / (row * col[ok]))
    return out


def by_gain(M, y, g, n, K, seed=0, top_mi=0, binned=None):
    """The K of n candidates with the largest split gain in boosted trees fitted on all their columns (M holds two
    views of each candidate: columns j and n + j). 15% of the tasks stop the boosting. With top_mi > 0 only the
    top_mi distinct columns by mutual information with the label enter the trees (the rule of study 4)."""
    import lightgbm as lgb
    seen, keep = set(), []
    for j in range(M.shape[1]):                                # constant columns and repeats of an earlier column are left out
        col = M[:, j]
        if col.min() == col.max():
            continue
        h = hash(col.tobytes())
        if h not in seen:
            seen.add(h)
            keep.append(j)
    keep = np.array(keep)
    if top_mi:
        B = M if binned is None else binned
        mi = mutual_info_binary(B, y) if B.dtype == bool else sum(mutual_info_binary(B == lev, y) for lev in range(int(B.max()) + 1))
        seen, keep = set(), []
        for j in np.argsort(-mi, kind="stable"):               # identical columns: the first (simplest) candidate is kept
            if mi[j] <= 0 or len(keep) >= top_mi:
                break
            h = B[:, j].tobytes()
            if h not in seen:
                seen.add(h)
                keep.append(int(j))
        keep = np.array(keep)
    va = (g % 20) >= 17
    dtr = lgb.Dataset(M[~va][:, keep].astype(np.float32), y[~va])
    dva = lgb.Dataset(M[va][:, keep].astype(np.float32), y[va], reference=dtr)
    bst = lgb.train(dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.8, bagging_fraction=0.8,
                         bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=seed),
                    dtr, num_boost_round=600, valid_sets=[dva], callbacks=[lgb.early_stopping(30, verbose=False)])
    gain = np.zeros(n)
    for col, gn in zip(keep.tolist(), bst.feature_importance("gain")):
        gain[col % n] += gn                                    # a candidate's two views count for the same candidate
    top = [int(j) for j in np.argsort(-gain, kind="stable")[:K] if gain[j] > 0]
    return top, gain, int(len(keep)), int(bst.best_iteration)


def select(tasks, raw, kit=None, K=240, top_mi=0, seed=0, side="both", log=print):
    """Choose K yes/no columns on the rows of a raw trace (training tasks only). Returns (selection, info);
    the selection is a list of [candidate as a list, value] that GenRel accepts."""
    t0 = time.time()
    kit = kit or make_kit()
    specs, cols = pool(kit, side)
    cj, cv = np.array([j for j, _ in cols]), np.array([c for _, c in cols])
    F = FS.Featurizer(specs, kit)
    nI = len(cols)
    M = np.zeros((len(raw["states"]), 2 * nI), dtype=bool)
    cur, cache, tgt, inputs, nvals = -1, {}, None, None, 0
    for r, ((mine, new), i) in enumerate(zip(raw["states"], raw["task"].tolist())):
        if i != cur:
            t, cur, cache = tasks[i], i, {}
            tgt = [as_list(o) for o in t["outs"]]
            inputs = [[x[j] for x in t["ins"]] for j in range(len(t["sig"]))]
            for j, v in enumerate(inputs):
                cache[("in", j)] = np.array(F([[as_list(a) for a in v]], tgt)) [cj] == cv
        vm = raw["values"][i]
        for sg in mine:
            if sg not in cache:
                cache[sg] = np.array(F([[as_list(a) for a in vm[sg][0]]], tgt))[cj] == cv
                nvals += 1
        anyv = np.logical_or.reduce([cache[("in", j)] for j in range(len(inputs))] + [cache[sg] for sg in mine])
        M[r, :nI], M[r, nI:] = anyv, cache[new]
    y, gt = raw["y"].astype(int), raw["task"]
    t1 = time.time()
    top, gain, nkeep, rounds = by_gain(M, y, gt, nI, K, seed, top_mi)
    sel = [[list(specs[cols[j][0]]), int(cols[j][1])] for j in top]
    info = {"transforms": len(kit.fn), "candidates": len(specs), "columns": nI, "rows": int(len(y)), "on_path": int(y.sum()), "tasks": int(len(np.unique(gt))),
            "values_featurized": nvals, "pool_s": t1 - t0, "select_s": time.time() - t1, "columns_in_trees": nkeep, "trees": rounds, "selected": len(sel),
            "share_of_gain": [float(gain[j] / gain.sum()) for j in top[:20]], "gain_covered": float(gain[top].sum() / gain.sum()),
            "kinds": {k: sum(1 for s_, _ in sel if s_[0] == k) for k in ("REL", "CONST", "LREL", "ELEM", "FIX")},
            "n_one_sided": sum(1 for s_, _ in sel if s_[0] != "FIX" and s_[3] != s_[4]),
            "n_no_transform": sum(1 for s_, _ in sel if s_[0] != "FIX" and s_[3] == FS.IDT and s_[4] == FS.IDT),
            "top": [describe(tuple(s_), v, kit) for s_, v in sel[:20]]}
    log(f"selection: {info['rows']:,} rows of {info['tasks']} tasks, {nvals:,} values, pool {t1-t0:.0f}s, selection {time.time()-t1:.0f}s; "
        f"{len(sel)} of {nI} columns selected, holding {100*info['gain_covered']:.0f}% of the gain")
    return sel, info


class GenRel:
    """The selected generated relations as a plug-in for distsearch: GenRel(selection)(outs, out_type) -> relations."""

    def __init__(self, selection, kit=None):
        self.kit = kit or make_kit()
        specs = []
        for sp, _ in selection:
            if tuple(sp) not in specs:
                specs.append(tuple(sp))
        self.F = FS.Featurizer(specs, self.kit)
        self.sel = [(specs.index(tuple(sp)), v) for sp, v in selection]
        self.nrel = len(self.sel) + 1
        self.n_x = len([T for T in self.F.need[0] if T != FS.IDT])        # functions run on a variable per new value

    def __call__(self, outs, out_type):
        return GenTarget(self, outs, out_type)


class GenTarget(DS.Relations):
    def __init__(self, cfg, outs, out_type):
        self.cfg, self.tgt = cfg, [as_list(o) for o in outs]
        self._setup(cfg.nrel, [float(out_type == DC.L_)])

    def vector(self, vals, vtype):
        codes = self.cfg.F([[as_list(v) for v in vals]], self.tgt)
        self.executions += self.cfg.n_x
        return [1.0 if codes[j] == v else 0.0 for j, v in self.cfg.sel] + [float(vtype == DC.L_)]


# ------------------------------------------------------------------------------------------ graded relations
# The generator above pools every relation over the examples as all-or-nothing, and a list is either a subset of
# another or it is not. The hand-written model of study 20 leans on graded quantities instead (how much of the
# target a variable covers; in how many examples a relation holds). The pool below is the same construction with
# graded templates. Like featsynth's kit it names no property of any language:
#   EQ r     share of the examples in which r(Tt(target)) = r(Tc(x)), r one of the six reducers
#   LT r     share of the examples in which r(Tt(target)) < r(Tc(x))
#   CONST r  the difference r(Tt(target)) - r(Tc(x)) is the same in every example (yes/no)
#   LREL k   share of the examples in which Tt(target) is equal to / a prefix / a suffix / a subsequence /
#            a sub-multiset / a subset of Tc(x)
#   COVT     share of the elements of Tt(target) that are found in Tc(x), counted with multiplicity
#   COVX     share of the elements of Tc(x) that are found in Tt(target)
#   LENR     length of Tt(target) over length of Tc(x), cut at 2 and halved
#   FIXX, FIXT  share of the examples in which T leaves x (the target) unchanged
from collections import Counter

GRADED = ("EQ", "LT", "CONST", "LREL", "COVT", "COVX", "LENR")


def graded_pool(kit, one_sided=True, cover=False, side="both"):
    nT, I = len(kit.fn), FS.IDT
    pairs = [(I, I)] + ([(T, T) for T in range(nT)] if side == "both" else [])
    if one_sided:
        pairs += ([(T, I) for T in range(nT)] if side == "both" else []) + [(I, T) for T in range(nT)]
    specs = []
    for tc, tt in pairs:
        for r in range(6):
            specs += [("EQ", r, tc, tt), ("LT", r, tc, tt), ("CONST", r, tc, tt)]
        specs += [("LREL", k, tc, tt) for k in range(6)]
        specs += [("LENR", 0, tc, tt)] + ([("COVT", 0, tc, tt), ("COVX", 0, tc, tt)] if cover else [])
    for T in range(nT):
        specs += ([("FIXX", 0, T, I)] if side == "both" else []) + [("FIXT", 0, I, T)]
    return specs


def describe_graded(spec, kit):
    kind, a, tc, tt = spec
    nm = lambda T, x: x if T == FS.IDT else f"{kit.names[T]}({x})"
    c, t = nm(tc, "x"), nm(tt, "tgt")
    if kind == "EQ":
        return f"{FS.RED[a]}({t}) = {FS.RED[a]}({c}), share of examples"
    if kind == "LT":
        return f"{FS.RED[a]}({t}) < {FS.RED[a]}({c}), share of examples"
    if kind == "CONST":
        return f"{FS.RED[a]}({t}) - {FS.RED[a]}({c}) the same in every example"
    if kind == "LREL":
        return f"{t} {FS.LRELS[a]} of {c}, share of examples"
    if kind == "COVT":
        return f"share of {t} found in {c}"
    if kind == "COVX":
        return f"share of {c} found in {t}"
    if kind == "LENR":
        return f"length of {t} over length of {c}"
    return f"{c} == x, share of examples" if kind == "FIXX" else f"{t} == tgt, share of examples"


class GradedFeaturizer:
    """Computes graded specs for one value against one target; the target side is prepared once per task."""

    def __init__(self, specs, kit):
        self.specs, self.fn = [tuple(s) for s in specs], kit.fn
        self.tc = sorted({s[2] for s in self.specs})
        self.tt = sorted({s[3] for s in self.specs})
        cov = {"COVT", "COVX"}
        self.cc = sorted({s[2] for s in self.specs if s[0] in cov})
        self.ct = sorted({s[3] for s in self.specs if s[0] in cov})

    def side(self, lists, Ts, Cs):
        fn = self.fn
        tr = {T: (lists if T == FS.IDT else [fn[T](x) for x in lists]) for T in Ts}
        return tr, {T: [FS._reduce(l) for l in v] for T, v in tr.items()}, {T: [Counter(l) for l in tr[T]] for T in Cs}

    def target(self, tgt):
        return self.side(tgt, self.tt, self.ct)

    def __call__(self, x, tside):
        (tt, rt, ct), (tc, rc, cc) = tside, self.side(x, self.tc, self.cc)
        n = len(x)
        E = range(n)
        out = []
        for kind, a, Tc, Tt in self.specs:
            if kind == "EQ":
                A, B = rc[Tc], rt[Tt]
                out.append(sum(B[e][a] == A[e][a] for e in E) / n)
            elif kind == "LT":
                A, B = rc[Tc], rt[Tt]
                out.append(sum(B[e][a] < A[e][a] for e in E) / n)
            elif kind == "CONST":
                A, B = rc[Tc], rt[Tt]
                d0 = B[0][a] - A[0][a]
                out.append(1.0 if all(B[e][a] - A[e][a] == d0 for e in E) else 0.0)
            elif kind == "LREL":
                A, B = tc[Tc], tt[Tt]
                out.append(sum(FS._lrel(a, A[e], B[e]) for e in E) / n)
            elif kind == "COVT" or kind == "COVX":
                A, B, CA, CB = tc[Tc], tt[Tt], cc[Tc], ct[Tt]
                s = 0.0
                for e in E:
                    den = len(B[e]) if kind == "COVT" else len(A[e])
                    if den:
                        s += sum((CA[e] & CB[e]).values()) / den
                out.append(s / n)
            elif kind == "LENR":
                A, B = tc[Tc], tt[Tt]
                out.append(sum(min(len(B[e]) / len(A[e]), 2.0) for e in E if A[e]) / (2 * n))
            elif kind == "FIXX":
                A = tc[Tc]
                out.append(sum(A[e] == x[e] for e in E) / n)
            else:
                B = tt[Tt]
                out.append(sum(B[e] == tt[FS.IDT][e] for e in E) / n)
        return out


def select_graded(tasks, raw, kit=None, K=240, top_mi=0, seed=0, one_sided=True, cover=False, side="both", log=print):
    """Choose K graded relations on the rows of a raw trace (training tasks only): boosted trees on every relation
    (as "best over the variables" and as "newest variable"), keep the K relations with the largest gain."""
    t0 = time.time()
    kit = kit or make_kit()
    specs = graded_pool(kit, one_sided, cover, side)
    if not any(s[0] == "FIXT" for s in specs):
        raise ValueError("pool without target facts")
    F = GradedFeaturizer(specs, kit)
    nS = len(specs)
    M = np.zeros((len(raw["states"]), 2 * nS), dtype=np.float32)
    cur, cache, tside, inputs, nvals = -1, {}, None, None, 0
    for r, ((mine, new), i) in enumerate(zip(raw["states"], raw["task"].tolist())):
        if i != cur:
            t, cur, cache = tasks[i], i, {}
            tside = F.target([as_list(o) for o in t["outs"]])
            inputs = [[x[j] for x in t["ins"]] for j in range(len(t["sig"]))]
            for j, v in enumerate(inputs):
                cache[("in", j)] = np.array(F([as_list(a) for a in v], tside), dtype=np.float32)
        vm = raw["values"][i]
        for sg in mine:
            if sg not in cache:
                cache[sg] = np.array(F([as_list(a) for a in vm[sg][0]], tside), dtype=np.float32)
                nvals += 1
        M[r, :nS] = np.max([cache[("in", j)] for j in range(len(inputs))] + [cache[sg] for sg in mine], axis=0)
        M[r, nS:] = cache[new]
    y, gt = raw["y"].astype(int), raw["task"]
    t1 = time.time()
    top, gain, nkeep, rounds = by_gain(M, y, gt, nS, K, seed, top_mi, np.rint(M * 6).astype(np.int8) if top_mi else None)
    sel = [list(specs[j]) for j in top]
    info = {"transforms": len(kit.fn), "candidates": nS, "rows": int(len(y)), "on_path": int(y.sum()), "tasks": int(len(np.unique(gt))), "values_featurized": nvals,
            "pool_s": t1 - t0, "select_s": time.time() - t1, "columns_in_trees": nkeep, "trees": rounds, "selected": len(sel), "gain_covered": float(gain[top].sum() / gain.sum()),
            "kinds": {k: sum(1 for s_ in sel if s_[0] == k) for k in GRADED + ("FIXX", "FIXT")},
            "n_one_sided": sum(1 for s_ in sel if s_[0] not in ("FIXX", "FIXT") and s_[2] != s_[3]),
            "n_no_transform": sum(1 for s_ in sel if s_[2] == FS.IDT and s_[3] == FS.IDT),
            "share_of_gain": [float(gain[j] / gain.sum()) for j in top[:20]], "top": [describe_graded(tuple(s_), kit) for s_ in sel[:20]]}
    log(f"graded selection: {info['rows']:,} rows of {info['tasks']} tasks, {nvals:,} values, pool {t1-t0:.0f}s, selection {time.time()-t1:.0f}s; "
        f"{len(sel)} of {nS} relations selected, holding {100*info['gain_covered']:.0f}% of the gain")
    return sel, info


class GradedRel:
    """Selected graded relations as a plug-in for distsearch: GradedRel(selection)(outs, out_type) -> relations.
    Per value: the selected relations and its type. Facts about the target: its type and its mean length."""

    def __init__(self, selection, kit=None):
        self.kit = kit or make_kit()
        self.F = GradedFeaturizer(selection, self.kit)
        self.nrel = len(selection) + 1
        self.n_x = len([T for T in self.F.tc if T != FS.IDT])

    def __call__(self, outs, out_type):
        return GradedTarget(self, outs, out_type)


class GradedTarget(DS.Relations):
    def __init__(self, cfg, outs, out_type):
        tgt = [as_list(o) for o in outs]
        self.cfg, self.tside = cfg, cfg.F.target(tgt)
        self._setup(cfg.nrel, [float(out_type == DC.L_), sum(len(o) for o in tgt) / len(tgt)])

    def vector(self, vals, vtype):
        self.executions += self.cfg.n_x
        return self.cfg.F([as_list(v) for v in vals], self.tside) + [float(vtype == DC.L_)]


class Union:
    """Several relation sets side by side: Union(DS.Target, GradedRel(...))."""

    def __init__(self, *parts):
        self.parts = parts

    def __call__(self, outs, out_type):
        return UnionTarget([p(outs, out_type) for p in self.parts])


class UnionTarget(DS.Relations):
    def __init__(self, parts):
        self.parts = parts
        self._setup(sum(p.nrel for p in parts), sum([p.facts for p in parts], []))

    def vector(self, vals, vtype):
        out = sum([p.vector(vals, vtype) for p in self.parts], [])
        self.executions = sum(p.executions for p in self.parts)
        return out


# ---------------------------------------------------------------------------- compiled, target-only (study 22)
# Study 21 found that relations which transform only the target lose nothing against relations that also run
# functions on a state's variables, and that graded pooling closes the gap to the hand-written set. Relations of
# that kind need the transformed targets once per task and then only comparisons per value, which relkern.c does.
import ctypes, os, subprocess

_RK = None
KIND = {"EQ": 0, "LT": 1, "CONST": 2, "LREL": 3, "LENR": 4, "FIXT": 5}


def _rk():
    global _RK
    if _RK is None:
        here = os.path.dirname(os.path.abspath(__file__))
        src, so = os.path.join(here, "relkern.c"), os.path.join(here, "librelkern.so")
        if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(src):
            tmp = f"{so}.{os.getpid()}.tmp"
            subprocess.run(["gcc", "-O3", "-shared", "-fPIC", "-std=gnu11", "-o", tmp, src], check=True)
            os.replace(tmp, so)
        _RK = ctypes.CDLL(so)
        _RK.rk_reduce.restype = None
        _RK.rk_reduce.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        _RK.rk_vector.restype = None
        _RK.rk_vector.argtypes = [ctypes.c_int] + [ctypes.c_void_p] * 5 + [ctypes.c_int] + [ctypes.c_void_p] * 5
    return _RK


def _flat(lists):
    """Lists as one flat 64-bit array and its offsets."""
    vals, off = [], [0]
    for l in lists:
        vals += l
        off.append(len(vals))
    return (ctypes.c_int64 * max(len(vals), 1))(*vals), (ctypes.c_int32 * len(off))(*off)


class FastGradedRel:
    """Selected graded relations that transform only the target, computed by relkern.c:
    FastGradedRel(selection)(outs, out_type) -> relations. The selection must come from the target-only pool of a
    clamped kit (graded_pool(make_kit(CLAMP), side="target"))."""

    def __init__(self, selection, kit=None):
        self.kit = kit or make_kit(CLAMP)
        self.specs = [tuple(s) for s in selection]
        assert all(s[0] in KIND and s[2] == FS.IDT for s in self.specs), "target-only graded relations expected"
        self.tts = sorted({s[3] for s in self.specs} | {FS.IDT})
        n = len(self.specs)
        self.kind = (ctypes.c_int32 * n)(*[KIND[s[0]] for s in self.specs])
        self.a = (ctypes.c_int32 * n)(*[s[1] for s in self.specs])
        self.ti = (ctypes.c_int32 * n)(*[self.tts.index(s[3]) for s in self.specs])
        self.fixt = [(j, s[3]) for j, s in enumerate(self.specs) if s[0] == "FIXT"]
        self.n, self.nrel, self.lib = n, n + 1, _rk()

    def __call__(self, outs, out_type):
        return FastGradedTarget(self, outs, out_type)


class FastGradedTarget(DS.Relations):
    def __init__(self, cfg, outs, out_type):
        tgt = [as_list(o) for o in outs]
        self.cfg, self.n_ex = cfg, len(tgt)
        tr = {T: (tgt if T == FS.IDT else [cfg.kit.fn[T](x) for x in tgt]) for T in cfg.tts}
        self.tvals, self.toff = _flat([l for T in cfg.tts for l in tr[T]])
        self.tred = (ctypes.c_int64 * (6 * len(cfg.tts) * self.n_ex))()
        cfg.lib.rk_reduce(self.tvals, self.toff, len(cfg.tts) * self.n_ex, self.tred)
        self.given = (ctypes.c_double * max(cfg.n, 1))()
        for j, T in cfg.fixt:
            self.given[j] = sum(tr[T][e] == tgt[e] for e in range(self.n_ex)) / self.n_ex
        self._setup(cfg.nrel, [float(out_type == DC.L_), sum(len(o) for o in tgt) / len(tgt)])

    def relations(self, vals, vtype, sig=None):
        sig = repr(vals) if sig is None else sig
        hit = self.cache.get(sig)
        if hit is None:
            cfg = self.cfg
            x, xoff = _flat([v if isinstance(v, list) else [v] for v in vals])
            hit = self.REL()
            cfg.lib.rk_vector(self.n_ex, x, xoff, self.tvals, self.toff, self.tred, cfg.n, cfg.kind, cfg.a, cfg.ti, self.given, hit)
            hit[cfg.n] = float(vtype == DC.L_)
            self.cache[sig] = hit
        return hit


# ------------------------------------------------------------------ the same relations with a slot per variable type
# An outside audit of study 22's code pointed out that treating a number as a list of one element lets one integer
# in a state pin "best over the variables" at its maximum for some relations (the ratio of lengths, for one), which
# hides what the lists say. The hand-written relations of study 20 keep separate slots per type. So does this class.
class FastTypedRel:
    """Target-only graded relations with separate slots for list variables and for number variables (-1 in the
    slots of the other type). sel_lists, sel_numbers: the relations kept for each type (no "FIXT"). Facts about the
    target: its type, its mean length, and for every transform T the share of examples in which T leaves it
    unchanged."""

    def __init__(self, sel_lists, sel_numbers, kit=None):
        self.kit = kit or make_kit(CLAMP)
        self.specs = {DC.L_: [tuple(s) for s in sel_lists], DC.I_: [tuple(s) for s in sel_numbers]}
        allspecs = self.specs[DC.L_] + self.specs[DC.I_]
        assert all(s[0] in KIND and s[0] != "FIXT" and s[2] == FS.IDT for s in allspecs)
        self.tts = sorted({s[3] for s in allspecs} | {FS.IDT})
        self.arr = {}
        for ty, sp in self.specs.items():
            n = len(sp)
            self.arr[ty] = (n, (ctypes.c_int32 * max(n, 1))(*[KIND[s[0]] for s in sp]), (ctypes.c_int32 * max(n, 1))(*[s[1] for s in sp]),
                            (ctypes.c_int32 * max(n, 1))(*[self.tts.index(s[3]) for s in sp]))
        self.nL, self.nI = len(self.specs[DC.L_]), len(self.specs[DC.I_])
        self.nrel, self.lib = self.nL + self.nI, _rk()
        self.minus = (ctypes.c_double * max(self.nrel, 1))(*([-1.0] * max(self.nrel, 1)))
        self.dummy = (ctypes.c_double * max(self.nrel, 1))()

    def __call__(self, outs, out_type):
        return FastTypedTarget(self, outs, out_type)


class FastTypedTarget(DS.Relations):
    def __init__(self, cfg, outs, out_type):
        tgt = [as_list(o) for o in outs]
        self.cfg, self.n_ex = cfg, len(tgt)
        allT = [[f(x) for x in tgt] for f in cfg.kit.fn]
        tr = {T: (tgt if T == FS.IDT else allT[T]) for T in cfg.tts}
        self.tvals, self.toff = _flat([l for T in cfg.tts for l in tr[T]])
        self.tred = (ctypes.c_int64 * (6 * len(cfg.tts) * self.n_ex))()
        cfg.lib.rk_reduce(self.tvals, self.toff, len(cfg.tts) * self.n_ex, self.tred)
        fix = [sum(l[e] == tgt[e] for e in range(self.n_ex)) / self.n_ex for l in allT]
        self._setup(cfg.nrel, [float(out_type == DC.L_), sum(len(o) for o in tgt) / len(tgt)] + fix)

    def relations(self, vals, vtype, sig=None):
        sig = repr(vals) if sig is None else sig
        hit = self.cache.get(sig)
        if hit is None:
            cfg = self.cfg
            x, xoff = _flat([v if isinstance(v, list) else [v] for v in vals])
            hit = self.REL()
            ctypes.memmove(hit, cfg.minus, 8 * cfg.nrel)
            n, kind, a, ti = cfg.arr[vtype]
            if n:
                out = hit if vtype == DC.L_ else ctypes.byref(hit, 8 * cfg.nL)
                cfg.lib.rk_vector(self.n_ex, x, xoff, self.tvals, self.toff, self.tred, n, kind, a, ti, cfg.dummy, out)
            self.cache[sig] = hit
        return hit


# ------------------------------------------------------------------------------------- relations of two variables
# The state model of studies 20-22 compares one variable at a time with the target. When the target is the sum of
# two computed lists, neither looks like the target. These relations compare a PAIR of variables with the target,
# from the six reducers of each variable alone: no list is read again and no function of the language is run.
# Templates, for each scalar operation op of the language's two-list functions (+, -, *, min, max):
#   op(r(a), r(b)) == r(target)                for each of the six reducers r     (e.g. first(a) + first(b) = first(y))
#   op(first(a), length(b)) == length(target)  (a number and a list: TAKE and DROP change lengths this way)
#   how many of the six reducers satisfy op(r(a), r(b)) == r(target) in every example, over six
# each as the share of the examples in which it holds, for the better order of (a, b). A state gets the best value
# over all its pairs and the best over the pairs that contain its newest variable.
PAIR_OPS = ["+", "-", "*", "min", "max"]
PAIR_TEMPLATES = [(o, r, r, r) for o in range(5) for r in range(6)] + [(o, 4, 0, 0) for o in range(5)] + [(o, -1, -1, -1) for o in range(5)]


def _check_pair_ops():
    """The five operations of relkern.c are the scalar operations of the language's two-list functions: checked by
    running those functions on one-element lists."""
    import random
    rng = random.Random(0)
    names = [n for n, _ in DC.BIN]
    assert names == PAIR_OPS, names
    ref = [lambda a, b: a + b, lambda a, b: a - b, lambda a, b: a * b, min, max]
    for o, n in enumerate(names):
        f = DC.FUNCS[DC.NAMES.index(f"ZIPWITH({n})")][3]
        for _ in range(50):
            a, b = rng.randint(-20, 20), rng.randint(-20, 20)
            assert f([a], [b]) == [ref[o](a, b)]


REDUCERS = ["length", "sum", "minimum", "maximum", "first", "last"]


def pair_pool():
    """Every template (operation, reducer of one variable, reducer of the other, reducer of the target): the five
    scalar operations of the language's two-list functions x 6 x 6 x 6 reducers, without the mirror images for the
    operations whose argument order does not matter (both orders of a pair of variables are tried anyway), plus
    the five "how many of the six reducers fit in every example" templates: 725."""
    P = []
    for o, name in enumerate(PAIR_OPS):
        for r1 in range(6):
            for r2 in range(6):
                if name != "-" and r1 > r2:
                    continue
                P += [(o, r1, r2, r3) for r3 in range(6)]
    return P + [(o, -1, -1, -1) for o in range(5)]


def describe_pair(t):
    o, r1, r2, r3 = t
    if r1 < 0:
        return f"share of the six reducers r with r(a) {PAIR_OPS[o]} r(b) = r(target) in every example"
    op = PAIR_OPS[o]
    lhs = f"{op}({REDUCERS[r1]}(a), {REDUCERS[r2]}(b))" if op in ("min", "max") else f"{REDUCERS[r1]}(a) {op} {REDUCERS[r2]}(b)"
    return f"{lhs} = {REDUCERS[r3]}(target), share of examples"


class PairRel:
    """Relations of single variables (`base`: DS.Target, a FastTypedRel, ...) plus relations of pairs of variables:
    PairRel(base)(outs, out_type) -> relations for distsearch / engine3. `templates`: the pair relations (default:
    the 40 chosen by hand, PAIR_TEMPLATES; run23.py pairselect chooses 40 of pair_pool() by gain instead)."""

    def __init__(self, base, templates=None):
        _check_pair_ops()
        self.base, self.lib = base, _rk()
        self.lib.rk_pairs.restype = None
        self.lib.rk_pairs.argtypes = [ctypes.c_int, ctypes.c_int] + [ctypes.c_void_p] * 3 + [ctypes.c_int] + [ctypes.c_void_p] * 7
        self.templates = [tuple(int(v) for v in t) for t in (PAIR_TEMPLATES if templates is None else templates)]
        n = len(self.templates)
        self.np = n
        self.tpl = tuple((ctypes.c_int32 * n)(*[t[i] for t in self.templates]) for i in range(4))

    def __call__(self, outs, out_type):
        return PairTarget(self, outs, out_type)


class PairTarget:
    def __init__(self, cfg, outs, out_type):
        self.cfg, self.b = cfg, cfg.base(outs, out_type)
        tgt = [as_list(o) for o in outs]
        self.n_ex, self.np = len(tgt), cfg.np
        tv, to = _flat(tgt)
        self.tr = (ctypes.c_int64 * (6 * self.n_ex))()
        cfg.lib.rk_reduce(tv, to, self.n_ex, self.tr)
        self.nrel, self.nfacts = self.b.nrel, 2 * self.np + self.b.nfacts
        self.facts = None                                      # per state: pair blocks, then the base facts
        self.FEAT, self.PF = ctypes.c_double * (2 * self.nrel + self.nfacts), ctypes.c_double * self.nfacts
        self.RED = ctypes.c_int64 * (6 * self.n_ex)
        self.reds, self.ev = {}, DS._lib().state_eval

    @property
    def executions(self):
        return self.b.executions

    def red(self, vals, sig=None):
        sig = repr(vals) if sig is None else sig
        r = self.reds.get(sig)
        if r is None:
            x, xoff = _flat([v if isinstance(v, list) else [v] for v in vals])
            r = self.reds[sig] = self.RED()
            self.cfg.lib.rk_reduce(x, xoff, self.n_ex, r)
        return r

    def _pairs(self, k, olds, new, pbest, best_out, last_out):
        self.cfg.lib.rk_pairs(self.n_ex, k, olds, new, self.tr, self.np, *self.cfg.tpl, pbest, best_out, last_out)

    def root(self, ins, sig):
        best = self.b.root(ins, sig)
        k, w = len(sig), 6 * self.n_ex
        buf = (ctypes.c_int64 * (w * k))()
        pf = self.PF()                                         # the root's pair-best lives at the start of this array
        tmp = (ctypes.c_double * self.np)()
        for j, _ in enumerate(sig):
            r = self.red([x[j] for x in ins])
            if j:
                self._pairs(j, buf, r, pf, pf, tmp)
            ctypes.memmove(ctypes.byref(buf, 8 * w * j), r, 8 * w)
        return (best, buf, k, pf)

    def child(self, st, vals, vtype, sig=None, model=None):
        best, buf, k, pbest = st
        sig = repr(vals) if sig is None else sig
        r, w, b = self.red(vals, sig), 6 * self.n_ex, self.b
        pf = self.PF()
        self._pairs(k, buf, r, pbest, pf, ctypes.byref(pf, 8 * self.np))
        ctypes.memmove(ctypes.byref(pf, 16 * self.np), b.cfacts, 8 * b.nfacts)
        nb, x = b.REL(), self.FEAT()
        z = self.ev(*(model.args if model is not None else DS.NOMODEL), best, b.relations(vals, vtype, sig), pf, self.nrel, self.nfacts, nb, x)
        nbuf = (ctypes.c_int64 * (w * (k + 1)))()
        ctypes.memmove(nbuf, buf, 8 * w * k)
        ctypes.memmove(ctypes.byref(nbuf, 8 * w * k), r, 8 * w)
        return (nb, nbuf, k + 1, pf), x, z

    def state(self, variables, newest):
        """The same features from all variables of a state at once (for the rows of a raw trace)."""
        b = self.b
        best = np.max([np.array(b.relations(v, t)) for v, t in variables], axis=0)
        reds = [self.red(v) for v, _ in variables]
        new = self.red(newest[0])
        w = 6 * self.n_ex
        pbest, plast, tmp_b, tmp_l = np.zeros(self.np), np.zeros(self.np), (ctypes.c_double * self.np)(), (ctypes.c_double * self.np)()
        for i in range(1, len(reds)):
            buf = (ctypes.c_int64 * (w * i))()
            for j in range(i):
                ctypes.memmove(ctypes.byref(buf, 8 * w * j), reds[j], 8 * w)
            self._pairs(i, buf, reds[i], None, tmp_b, tmp_l)
            pbest = np.maximum(pbest, np.array(tmp_l))
        others = list(reds)
        for i in range(len(others) - 1, -1, -1):               # the newest variable itself, once (its value may repeat an input)
            if others[i] is new:
                del others[i]
                break
        if others:
            buf = (ctypes.c_int64 * (w * len(others)))()
            for j, r in enumerate(others):
                ctypes.memmove(ctypes.byref(buf, 8 * w * j), r, 8 * w)
            self._pairs(len(others), buf, new, None, tmp_b, tmp_l)
            plast = np.array(tmp_l)
        return np.concatenate([best, np.array(b.relations(*newest)), pbest, plast, b.facts])
