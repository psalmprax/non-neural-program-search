"""Study 20: "distance, not direction" on the DeepCoder-style language (deepcoder.py).

The guides of studies 11-16 say which function is likely at which line; they never see what a line produced. Here
a second model looks at a search STATE (the variables of a partial program on all examples) next to the TARGET and
says how likely the state is to lie on a path to the target, from cheap relations between the two (same multiset,
prefix, constant difference, how many target elements one arithmetic step can reach, ...). The search stays
best-first; a state's children are ordered by

    cost of the lines so far + cost of the new line (the guide) + cost of the state (StateModel.cost)

so the guide gives the direction and the state model a sense of distance. Nothing is added to what a candidate
is (one executed line); the extra work is the relations of the new variable and one tree-ensemble evaluation.

  Target           everything about a task's outputs the relations need, computed once per task
  relations        relation vector of one variable to the target (mean over the examples)
  state features   best relation over the variables, the newest variable's relations, a few facts about the target
  search           best-first search with or without the state model; records candidates and CPU time
  traces           states the guided search visits on training tasks, labelled on-path or not
"""
import ctypes, gc, heapq, itertools, math, os, subprocess, time
import numpy as np
import deepcoder as DC

LAMS = [g for _, g in DC.LAM]
PREDS = [g for _, g in DC.PRED]
NLL, NLI, NIL, NII = 24, 12, 3, 3
OFF = {"LL": 0, "LI": NLL, "IL": NLL + NLI, "II": NLL + NLI + NIL}
NREL = NLL + NLI + NIL + NII
NFACTS = 5
NFEAT = 2 * NREL + NFACTS
REL, FEAT, FACTS = ctypes.c_double * NREL, ctypes.c_double * NFEAT, ctypes.c_double * NFACTS
NOMODEL = (None,) * 7 + (0,)


def preimages(b):
    """Values that one of the ten MAP lambdas (or nothing) turns into b."""
    s = {b, b - 1, b + 1, -b, 2 * b, 2 * b + 1, 3 * b, 3 * b + 1, 3 * b + 2, 4 * b, 4 * b + 1, 4 * b + 2, 4 * b + 3}
    for k in (2, 3, 4):
        if b % k == 0:
            s.add(b // k)
    if b >= 0:
        r = int(round(b ** 0.5))
        if r * r == b:
            s.add(r); s.add(-r)
    return s


class Target:
    def __init__(self, outs, out_type):
        self.outs, self.is_list, self.n, self.cache = outs, out_type == DC.L_, len(outs), {}
        if self.is_list:
            self.sorted = [sorted(o) for o in outs]
            self.rev = [o[::-1] for o in outs]
            self.set = [set(o) for o in outs]
            self.pre = [[preimages(b) for b in o] for o in outs]
            self.preall = [set().union(*p) if p else set() for p in self.pre]
            self.allp = [[all(g(a) for a in o) for g in PREDS] for o in outs]
            self.facts = [1.0, float(np.mean([len(o) for o in outs])), float(np.mean([o == s for o, s in zip(outs, self.sorted)])),
                          float(np.mean([all(a >= 0 for a in o) for o in outs])), float(np.mean([all(a % 2 == 0 for a in o) for o in outs]))]
        else:
            self.pre = [preimages(o) for o in outs]
            self.facts = [0.0, 0.0, 0.0, float(np.mean([o >= 0 for o in outs])), float(np.mean([o % 2 == 0 for o in outs]))]
        self.cfacts, self.ev = FACTS(*self.facts), _lib().state_eval

    # ---- one variable against the target, one example each
    def ll(self, v, e):
        y = self.outs[e]
        lv, ly = len(v), len(y)
        if lv == 0:
            return [float(ly == 0), 0.0, 0.0, float(ly == 0), float(ly == 0), float(ly == 0), float(ly == 0), float(ly == 0), float(ly == 0),
                    float(ly == 0), float(ly == 0), 0.0, 0.0, 0.0, 0.0, 0.0, float(sum(y) == 0), 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        sv = set(v)
        same = lv == ly
        it = iter(v)
        subseq = all(any(a == b for b in it) for a in y)
        contig = ly <= lv and (ly == 0 or any(v[i:i + ly] == y for i in range(lv - ly + 1)))
        if same:
            d0 = y[0] - v[0]
            const = all(b - a == d0 for a, b in zip(v, y))
            mul = any(all(b == c * a for a, b in zip(v, y)) for c in (-1, 2, 3, 4))
            div = any(all(b == a // c for a, b in zip(v, y)) for c in (2, 3, 4))
        else:
            const = mul = div = False
        sy = self.set[e]
        pa = self.preall[e]
        ap, filt = self.allp[e], 0.0
        if ly and ly < lv and subseq:
            filt = float(any(ap[k] and not all(g(a) for a in v) for k, g in enumerate(PREDS)))
        return [float(same), float(ly < lv), min(ly / lv, 2.0) * 0.5, float(same and sorted(v) == self.sorted[e]), float(v == self.rev[e]),
                float(same and sorted(v) == y), float(v[:ly] == y), float(ly <= lv and v[lv - ly:] == y), float(contig), float(subseq),
                float(sy <= sv), len(sy & sv) / max(len(sy), 1), float(const), float(mul), float(div),
                sum(1 for p in self.pre[e] if not p.isdisjoint(sv)) / max(ly, 1),
                float(sum(v) == sum(y)), float(ly > 0 and max(v) == max(y)), float(ly > 0 and min(v) == min(y)),
                float(ly > 0 and v[0] == y[0]), float(ly > 0 and v[-1] == y[-1]), float(ly > 0 and y[-1] == sum(v)),
                sum(1 for a in v if a in pa) / lv, filt]

    def li(self, v, e):
        y = self.outs[e]
        if not v:
            return [0.0, float(y == 0), float(y == 0), 0.0, 0.0, 0.0, 0.0, float(y == 0), float(y == 0), float(y == 0), float(y == 0), 0.0]
        return [float(y in v), float(y == len(v)), float(y == sum(v)), float(y == max(v)), float(y == min(v)), float(y == v[0]), float(y == v[-1]),
                float(y == sum(a > 0 for a in v)), float(y == sum(a < 0 for a in v)), float(y == sum(a % 2 == 0 for a in v)),
                float(y == sum(a % 2 == 1 for a in v)), float(not self.pre[e].isdisjoint(v))]

    def il(self, n, e):
        y = self.outs[e]
        return [float(len(y) == n), float(n < len(y)), float(n in self.set[e])]

    def ii(self, n, e):
        y = self.outs[e]
        return [float(n == y), float(n in self.pre[e]), float(abs(n - y) <= 1)]

    def relations(self, vals, vtype, sig=None):
        """The relations of one variable (its value on every example) to the target, as a C array over all NREL
        slots with -1 in the slots that do not apply to its type. The same value turns up in many states of a
        search, so the arrays are kept per value (sig = repr(vals))."""
        sig = repr(vals) if sig is None else sig
        hit = self.cache.get(sig)
        if hit is None:
            kind = vtype + ("L" if self.is_list else "I")
            fn = {"LL": self.ll, "LI": self.li, "IL": self.il, "II": self.ii}[kind]
            rows = [fn(vals[e], e) for e in range(self.n)]
            full = [-1.0] * NREL
            o = OFF[kind]
            for j in range(len(rows[0])):
                full[o + j] = sum(r[j] for r in rows) / self.n
            hit = self.cache[sig] = REL(*full)
        return hit

    def root(self, ins, sig):
        """Best relation per slot over the inputs."""
        best = [-1.0] * NREL
        for j, t in enumerate(sig):
            best = [max(a, b) for a, b in zip(best, self.relations([x[j] for x in ins], t))]
        return REL(*best)

    def child(self, best, vals, vtype, sig=None, model=None):
        """After adding one variable to a state with best relations `best`:
        (the child's best relations, its feature vector, the model's raw score or 0); the first two are C arrays."""
        nb, x = REL(), FEAT()
        z = self.ev(*(model.args if model is not None else NOMODEL), best, self.relations(vals, vtype, sig), self.cfacts, NREL, NFACTS, nb, x)
        return nb, x, z


# ----------------------------------------------------------------------------------------- the tree ensemble in C
_SO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "libtreeval.so")
_LIB = None


def _lib():
    global _LIB
    if _LIB is None:
        src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "treeval.c")
        if not os.path.exists(_SO) or os.path.getmtime(_SO) < os.path.getmtime(src):
            tmp = f"{_SO}.{os.getpid()}.tmp"
            subprocess.run(["gcc", "-O3", "-shared", "-fPIC", "-o", tmp, src], check=True)
            os.replace(tmp, _SO)
        _LIB = ctypes.CDLL(_SO)
        _LIB.trees_raw.restype = ctypes.c_double
        _LIB.trees_raw.argtypes = [ctypes.c_void_p] * 7 + [ctypes.c_int, ctypes.c_void_p]
        _LIB.state_eval.restype = ctypes.c_double
        _LIB.state_eval.argtypes = [ctypes.c_void_p] * 7 + [ctypes.c_int] + [ctypes.c_void_p] * 3 + [ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p]
    return _LIB


def flatten(booster):
    """A LightGBM booster as flat arrays for treeval.c (numeric splits with <=, no missing values)."""
    feat, thr, left, right, leaf, node0, leaf0 = [], [], [], [], [], [0], [0]
    for tree in booster.dump_model()["tree_info"]:
        nodes, leaves = [], []

        def walk(nd):
            if "leaf_value" in nd:
                leaves.append(nd["leaf_value"])
                return -len(leaves)
            assert nd["decision_type"] == "<="
            i = len(nodes)
            nodes.append([nd["split_feature"], nd["threshold"], 0, 0])
            nodes[i][2], nodes[i][3] = walk(nd["left_child"]), walk(nd["right_child"])
            return i
        walk(tree["tree_structure"])
        feat += [n[0] for n in nodes]; thr += [n[1] for n in nodes]; left += [n[2] for n in nodes]; right += [n[3] for n in nodes]
        leaf += leaves
        node0.append(len(feat)); leaf0.append(len(leaf))
    A = lambda x, t: np.ascontiguousarray(np.array(x, dtype=t))
    return {"feat": A(feat or [0], np.int32), "thr": A(thr or [0.0], np.float64), "left": A(left or [0], np.int32), "right": A(right or [0], np.int32),
            "leaf": A(leaf, np.float64), "node0": A(node0, np.int32), "leaf0": A(leaf0, np.int32), "n": len(node0) - 1}


class StateModel:
    """The tree ensemble with the cost it adds to a state's children: with z the logit that the state is on a path,
    form "lin":  w * (clip - z), z limited to [-clip, clip]      (0 for a state that is surely on a path)
    form "logp": w * -log(sigmoid(z - bias)), at most w * clip   (the code length of "on a path")"""

    def __init__(self, flat, w=1.0, form="lin", clip=8.0, bias=0.0):
        self.f, self.w, self.form, self.clip, self.bias = flat, w, form, clip, bias
        self.fn = _lib().trees_raw
        self.args = tuple(flat[k].ctypes.data for k in ("feat", "thr", "left", "right", "leaf", "node0", "leaf0")) + (flat["n"],)

    def logit(self, x):
        """x: a C-contiguous float64 vector of NFEAT values."""
        x = np.ascontiguousarray(x, dtype=np.float64)
        return self.fn(*self.args, x.ctypes.data)

    def cost(self, z):
        """The cost a state with raw score z adds to its children."""
        if self.form == "lin":
            return self.w * (self.clip - min(max(z, -self.clip), self.clip))
        z -= self.bias
        return self.w * min(math.log1p(math.exp(-z)) if z > -30 else -z, self.clip)


# ----------------------------------------------------------------------------------------------------- the search
def search(task, PL, budget=10000, time_limit=None, model=None, eps=0.02, trace=None, dedup="pair", last_type=False, accumulate=False):
    """Best-first search over straight-line programs (nnps.domains.search_lines, study 16) with an optional state
    model. PL: probability per function for each line. Stops when solved, or when `budget` candidates have been
    executed and (if given) `time_limit` seconds of CPU time have passed.

    With the defaults and model=None the candidates are those of search_lines exactly; three things only make it
    faster, for every arm alike: the ordered list of a state's possible lines depends on the types of its
    variables and the line number only, so it is built once per type sequence; each state carries the set of
    its variables instead of rebuilding it for every candidate; Python's cyclic garbage collector is off while
    searching (the search creates no cycles).

    Two changes to the engine itself (they change which candidates are executed):
      dedup="set"     a state is the SET of its variables: the same lines in another order reach the same state and
                      are expanded once. ("pair", as in studies 11-16: (variables before, new variable), which
                      tells the orders apart.)
      last_type=True  the last line a program may have can only be the answer, so only functions that return the
                      output's type are tried there.
    accumulate=True adds a state's model cost to the cost of everything below it (the product of all the states'
    scores along the path) instead of to its own children only.
    trace: a list that receives (features, variables of the state) for every state that enters the queue.
    Returns {"cands", "cpu", "prog", "n", "cpu_end"}: candidates and CPU time at the solution (None if unsolved)."""
    was = gc.isenabled()
    gc.disable()
    try:
        return _search(task, PL, budget, time_limit, model, eps, trace, dedup == "set", last_type, accumulate)
    finally:
        if was:
            gc.enable()


def _search(task, PL, budget, time_limit, model, eps, trace, by_set, last_type, accumulate):
    NF, MAXT = DC.NF, DC.MAXT
    t0 = time.process_time()
    ins, outs = task["ins"], task["outs"]
    n_ex = len(ins)
    P = (1 - eps) * np.asarray(PL, dtype=np.float64) / np.maximum(np.sum(PL, 1, keepdims=True), 1e-12) + eps / NF
    LP = -np.log(P)
    tick = itertools.count()
    heap, seen, memo = [], set(), {}
    use = model is not None or trace is not None
    T = Target(outs, task["out_type"]) if use else None
    out_type = task["out_type"]

    def children(types, line):
        key = (tuple(types), min(line, len(LP) - 1))
        ch = memo.get(key)
        if ch is None:
            lp, ch = LP[key[1]], []
            only = out_type if (last_type and line == MAXT - 1) else None
            for f in range(NF):
                if only is not None and DC.FUNCS[f][2] != only:
                    continue
                a = DC.arg_choices(types, f)
                if a:
                    c = lp[f] + np.log(len(a))
                    ch += [(c, f, args) for args in a]
            ch.sort(key=lambda x: x[0])
            memo[key] = ch
        return ch

    def push_first(cost, envs, types, prog, pen, extra):
        ch = children(types, len(prog))
        if ch:
            heapq.heappush(heap, (cost + ch[0][0] + pen, next(tick), cost, envs, types, prog, ch, 0, pen, extra))

    root_best = T.root(ins, task["sig"]) if use else None
    vset0 = frozenset(repr([x[j] for x in ins]) for j in range(len(task["sig"])))
    push_first(0.0, [list(x) for x in ins], list(task["sig"]), (), 0.0, (vset0, root_best, frozenset()))
    n = 0
    target = [repr(o) for o in outs]
    while heap:
        if n >= budget and (time_limit is None or time.process_time() - t0 >= time_limit):
            break
        _, _, pcost, envs, types, prog, ch, k, pen, extra = heapq.heappop(heap)
        if k + 1 < len(ch):
            heapq.heappush(heap, (pcost + ch[k + 1][0] + pen, next(tick), pcost, envs, types, prog, ch, k + 1, pen, extra))
        c, f, args = ch[k]
        n += 1
        vals = []
        for e in range(n_ex):
            v = DC.apply(f, [envs[e][a] for a in args])
            if v is None:
                break
            vals.append(v)
        if len(vals) < n_ex:
            continue
        nprog = prog + ((f, args),)
        if [repr(v) for v in vals] == target:
            el = time.process_time() - t0
            return {"cands": n, "cpu": el, "prog": nprog, "n": n, "cpu_end": el}
        if len(nprog) >= MAXT:
            continue
        sig = repr(vals)
        vset = extra[0]
        if sig in vset:
            continue                                           # the new variable repeats an existing one
        nvset = vset | {sig}
        key = nvset if by_set else (vset, sig)
        if key in seen:
            continue
        seen.add(key)
        nenvs = [envs[e] + [vals[e]] for e in range(n_ex)]
        npen, best, mine = 0.0, None, None
        if use:
            best, x, z = T.child(extra[1], vals, DC.FUNCS[f][2], sig, model)
            if trace is not None:
                mine = extra[2] | {sig}
                trace.append((np.array(x), mine))
            if model is not None:
                npen = model.cost(z)
        push_first(pcost + c + (pen if accumulate else 0.0), nenvs, types + [DC.FUNCS[f][2]], nprog, npen, (nvset, best, mine))
    return {"cands": None, "cpu": None, "prog": None, "n": n, "cpu_end": time.process_time() - t0}


def program_states(task, prog):
    """Feature vectors and variable sets of the prefixes of a program (1 .. len-1 lines), and all its variables."""
    T = Target(task["outs"], task["out_type"])
    envs, types = [list(x) for x in task["ins"]], list(task["sig"])
    best, mine, out = T.root(task["ins"], task["sig"]), frozenset(), []
    for i, (f, args) in enumerate(prog):
        vals = [DC.apply(f, [envs[e][a] for a in args]) for e in range(len(envs))]
        best, x, _ = T.child(best, vals, DC.FUNCS[f][2])
        mine = mine | {repr(vals)}
        if i < len(prog) - 1:
            out.append((np.array(x), mine))
        for e in range(len(envs)):
            envs[e].append(vals[e])
        types.append(DC.FUNCS[f][2])
    return out, mine


def collect(tasks, PLs, budget, rng, n_neg=30, lenient=False, **kw):
    """Training rows for the state model from the search's own traces. For every task: the prefixes of the reference
    program and of the program the search found, and every visited state that only holds variables of one of
    those programs, are on-path (label 1); up to n_neg other visited states are off-path (label 0). With
    lenient=True a visited state also counts as on-path when the reference lines it still lacks fit into the
    lines that remain. kw goes to search (a state model and its weight, for traces under the guided search).
    Returns a dict of arrays: X, y, task (index), depth (lines of the state), src (0 reference prefix, 1 prefix
    of the found program, 2 visited on-path, 3 visited off-path), plus per task: solved, cands."""
    X, y, g, dep, src, solved, cands = [], [], [], [], [], [], []
    for i, t in enumerate(tasks):
        refst, ref = program_states(t, t["prog"])
        tr = []
        r = search(t, PLs[i], budget=budget, trace=tr, **kw)
        solved.append(r["prog"] is not None); cands.append(r["n"])
        pos, ok = {}, [ref]
        for x, mine in refst:
            pos.setdefault(mine, (x, 0))
        if r["prog"] is not None:
            p2, v2 = program_states(t, list(r["prog"]))
            ok.append(v2)
            for x, mine in p2:
                pos.setdefault(mine, (x, 1))
        neg = []
        for x, mine in tr:
            good = any(mine <= s for s in ok)
            if not good and lenient:
                good = len(ref - mine) <= DC.MAXT - len(mine)
            if good:
                pos.setdefault(mine, (x, 2))
            else:
                neg.append((x, len(mine)))
        if len(neg) > n_neg:
            neg = [neg[j] for j in rng.choice(len(neg), n_neg, replace=False)]
        for mine, (x, s) in pos.items():
            X.append(x); y.append(1); g.append(i); dep.append(len(mine)); src.append(s)
        for x, d in neg:
            X.append(x); y.append(0); g.append(i); dep.append(d); src.append(3)
    return {"X": np.array(X, dtype=np.float32), "y": np.array(y, dtype=np.int8), "task": np.array(g, dtype=np.int32), "depth": np.array(dep, dtype=np.int8),
            "src": np.array(src, dtype=np.int8), "solved": np.array(solved), "cands": np.array(cands)}


def fit_state_model(X, y, g, seed=0):
    """Boosted trees, on-path against off-path; 15% of the tasks (by task number) stop the boosting."""
    import lightgbm as lgb
    va = (g % 20) >= 17
    tr = ~va
    dtr = lgb.Dataset(X[tr], y[tr], free_raw_data=False)
    dva = lgb.Dataset(X[va], y[va], reference=dtr)
    b = lgb.train(dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.8, bagging_fraction=0.8,
                       bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=seed),
                  dtr, num_boost_round=600, valid_sets=[dva], callbacks=[lgb.early_stopping(30, verbose=False)])
    b2 = lgb.Booster(model_str=b.model_to_string(num_iteration=b.best_iteration))
    p = b2.predict(X[va])
    from sklearn.metrics import roc_auc_score
    return flatten(b2), {"trees": b2.num_trees(), "auc_held_out": float(roc_auc_score(y[va], p)), "rows": int(len(y)), "positives": int(y.sum())}, b2
