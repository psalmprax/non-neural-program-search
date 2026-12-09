"""The two other test languages of the studies, behind the same plan:

- DeepCoder-style language (deepcoder.py, study 11): 38 functions, typed arguments, straight-line
  programs. The guide predicts which functions a program uses from its examples; best-first search
  enumerates programs in that order. Guides: boosted trees on generated features, DeepCoder's network,
  or their geometric mean.
- Many-operations language (manyops.py, studies 6-9): 24 to 223 operations, some possibly without
  training data. The guide scores operations by a description of what they do (tensor train or
  neural net with id dropout), multiplied by training-free matching; matching alone when there is no
  training data.

Ported from run11.py and run9.py; nnps.regress checks the results are identical to the studies'.
"""
import time

import numpy as np


# ------------------------------------------------------------------------------------------------ DeepCoder
class DeepCoderDomain:
    def __init__(self, plan, seed, n_train=30000, log=print, n_val=2000, test=None):
        """test: the tasks to solve (default: the studies' 300 tasks of the seed, base + 3)."""
        import deepcoder as DC
        self.DC, self.plan, self.seed, self.log = DC, plan, seed, log
        self.base = base = 200000 + 1000 * seed                # the studies' data for this seed
        self.train, self.val = DC.make_dataset(n_train, base + 1), DC.make_dataset(n_val, base + 2)
        self.test = DC.make_dataset(300, base + 3, (3, 4, 5)) if test is None else list(test)
        self.feat, self.nfeat, _ = DC.make_featurizer()
        self._features, self._line_boosters, self._guides, self._state_guides, self._traces = {}, None, {}, {}, None

    def _F(self, ts):
        return np.array([self.DC.task_features(t, self.feat, self.nfeat) for t in ts], dtype=np.float32)

    def _features_of(self, name):
        """Features of one of the domain's task sets ("train", "val", "test"), computed once."""
        if name not in self._features:
            self._features[name] = self._F(getattr(self, name))
        return self._features[name]

    def _Y(self, ts):
        return np.array([self.DC.presence(t) for t in ts], dtype=np.float32)

    def trees(self, Xtr, Ytr, Xva, Yva, Xte):
        import lightgbm as lgb
        DC, pr = self.DC, np.zeros((len(Xte), self.DC.NF))
        for f in range(DC.NF):
            dtr = lgb.Dataset(Xtr, Ytr[:, f], free_raw_data=False)
            dva = lgb.Dataset(Xva, Yva[:, f], reference=dtr)
            b = lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.3,
                               bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=self.seed),
                          dtr, num_boost_round=300, valid_sets=[dva], callbacks=[lgb.early_stopping(20, verbose=False)])
            pr[:, f] = b.predict(Xte, num_iteration=b.best_iteration)
        return pr

    VMAX, PADL = 64, 10

    def _encode(self, ts):
        """DeepCoder encoding: per example, 3 slots (input 1, input 2, output), each a type flag and 10 value tokens."""
        VMAX, PADL = self.VMAX, self.PADL
        E = np.zeros((len(ts), 5, 3, PADL + 1), dtype=np.int32)
        for i, t in enumerate(ts):
            for e in range(5):
                slots = [x for x in t["ins"][e]] + [None] * (2 - len(t["ins"][e])) + [t["outs"][e]]
                for s, v in enumerate(slots):
                    if v is None:
                        E[i, e, s, 0] = 0
                        E[i, e, s, 1:] = 2 * VMAX + 3
                        continue
                    vals = v if isinstance(v, list) else [v]
                    E[i, e, s, 0] = 1 if isinstance(v, list) else 2
                    tok = [min(max(a, -VMAX), VMAX) + VMAX for a in vals[:PADL]]
                    tok = [a + 1 for a in tok]
                    E[i, e, s, 1:] = tok + [0] * (PADL - len(tok))
        return E

    def nn(self, Ytr, Yva):
        import jax
        import jax.numpy as jnp
        DC, seed, PADL, VMAX = self.DC, self.seed, self.PADL, self.VMAX
        Etr, Eva, Ete = self._encode(self.train), self._encode(self.val), self._encode(self.test)
        V, D, H = 2 * VMAX + 4, 20, 256
        k = jax.random.split(jax.random.PRNGKey(seed), 6)
        Pm = {"emb": jax.random.normal(k[0], (V, D)) * 0.1, "typ": jax.random.normal(k[1], (3, D)) * 0.1,
              "W1": jax.random.normal(k[2], (3 * (PADL + 1) * D, H)) * (1 / (3 * (PADL + 1) * D)) ** 0.5, "b1": jnp.zeros(H),
              "W2": jax.random.normal(k[3], (H, H)) * (2 / H) ** 0.5, "b2": jnp.zeros(H),
              "W3": jax.random.normal(k[4], (H, H)) * (2 / H) ** 0.5, "b3": jnp.zeros(H),
              "W4": jax.random.normal(k[5], (H, DC.NF)) * (1 / H) ** 0.5, "b4": jnp.zeros(DC.NF)}

        def fwd(Pm, E):
            x = jnp.concatenate([Pm["typ"][E[..., :1]], Pm["emb"][E[..., 1:]]], axis=-2)
            x = x.reshape(E.shape[0], 5, -1)
            h = jax.nn.relu(x @ Pm["W1"] + Pm["b1"])
            h = jax.nn.relu(h @ Pm["W2"] + Pm["b2"])
            h = jax.nn.relu(h @ Pm["W3"] + Pm["b3"])
            return h.mean(1) @ Pm["W4"] + Pm["b4"]

        def loss(Pm, E, Yb):
            z = fwd(Pm, E)
            return jnp.mean(jnp.maximum(z, 0) - z * Yb + jnp.log1p(jnp.exp(-jnp.abs(z))))

        @jax.jit
        def step(Pm, m, v, t, E, Yb):
            l, g = jax.value_and_grad(loss)(Pm, E, Yb)
            m = jax.tree_util.tree_map(lambda a, b: 0.9 * a + 0.1 * b, m, g)
            v = jax.tree_util.tree_map(lambda a, b: 0.999 * a + 0.001 * b * b, v, g)
            Pm = jax.tree_util.tree_map(lambda p, a, b: p - 1e-3 * (a / (1 - 0.9 ** t)) / (jnp.sqrt(b / (1 - 0.999 ** t)) + 1e-8), Pm, m, v)
            return Pm, m, v
        ev = jax.jit(loss)
        m = jax.tree_util.tree_map(jnp.zeros_like, Pm)
        v = jax.tree_util.tree_map(jnp.zeros_like, Pm)
        rng = np.random.default_rng(seed)
        best, bad, bestP, t = 1e9, 0, Pm, 0
        for ep in range(60):
            perm = rng.permutation(len(self.train))
            for i in range(0, len(self.train) - 127, 128):
                t += 1
                Pm, m, v = step(Pm, m, v, float(t), jnp.asarray(Etr[perm[i:i + 128]]), jnp.asarray(Ytr[perm[i:i + 128]]))
            vl = float(np.mean([float(ev(Pm, jnp.asarray(Eva[i:i + 500]), jnp.asarray(Yva[i:i + 500]))) for i in range(0, len(self.val), 500)]))
            if vl < best - 1e-4:
                best, bad, bestP = vl, 0, Pm
            else:
                bad += 1
                if bad >= 4:
                    break
        z = np.concatenate([np.asarray(fwd(bestP, jnp.asarray(Ete[i:i + 100]))) for i in range(0, len(self.test), 100)])
        return 1 / (1 + np.exp(-z))

    def match(self, Xte, beta=0.03):
        """No training. Agreement between the task's (input slot, output) features and each function's behaviour
        description, rare agreements weighted more; the better-matching input slot counts (study 11)."""
        DC, nfeat = self.DC, self.nfeat
        R = DC.descriptions(self.feat)                         # NF x batteries x nfeat
        W = np.zeros(R.shape)
        for j in range(R.shape[2]):
            for b in range(R.shape[1]):
                vals, cnt = np.unique(R[:, b, j], return_counts=True)
                share = dict(zip(vals.tolist(), (cnt / DC.NF).tolist()))
                W[:, b, j] = [-np.log(share[x]) for x in R[:, b, j].tolist()]
        pr = np.zeros((len(self.test), DC.NF))
        for i, t in enumerate(self.test):
            sc = []
            for s in range(len(t["sig"])):
                x = Xte[i, s * nfeat:(s + 1) * nfeat]
                sc.append(((R == x[None, None, :]) * W).sum(2).mean(1))
            z = beta * np.max(sc, axis=0)
            z = np.exp(z - z.max())
            pr[i] = z / z.sum()
        return pr

    def line_trees(self, Xtr, Xva, Xte):
        """Study 16: P(function f at line k), one boosted-tree model per function on (task features, k), for
        k = 0 .. MAXT-1. Returns (test tasks, lines, functions)."""
        import lightgbm as lgb
        DC = self.DC

        def rows(ts, X):
            R, Yl = [], []
            for i, t in enumerate(ts):
                for k, (f, _) in enumerate(t["prog"]):
                    R.append(np.append(X[i], k))
                    y = np.zeros(DC.NF, dtype=np.float32)
                    y[f] = 1
                    Yl.append(y)
            return np.array(R, dtype=np.float32), np.array(Yl)
        key = (Xtr.shape, Xva.shape, hash(Xtr.tobytes()), hash(Xva.tobytes()))
        if self._line_boosters is None or self._line_boosters[0] != key:
            Rt, Yt = rows(self.train, Xtr)
            Rv, Yv = rows(self.val, Xva)
            boosters = []
            for f in range(DC.NF):
                dtr = lgb.Dataset(Rt, Yt[:, f], free_raw_data=False)
                dva = lgb.Dataset(Rv, Yv[:, f], reference=dtr)
                b = lgb.train(dict(objective="binary", learning_rate=0.1, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.3,
                                   bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=self.seed),
                              dtr, num_boost_round=300, valid_sets=[dva], callbacks=[lgb.early_stopping(20, verbose=False)])
                boosters.append(b)
            self._line_boosters = (key, boosters)             # kept: the state model's traces need the same guide
        Q = np.concatenate([np.hstack([Xte, np.full((len(Xte), 1), k, dtype=np.float32)]) for k in range(DC.MAXT)])
        out = np.zeros((DC.MAXT * len(Xte), DC.NF))
        for f, b in enumerate(self._line_boosters[1]):
            out[:, f] = b.predict(Q, num_iteration=b.best_iteration)
        return out.reshape(DC.MAXT, len(Xte), DC.NF).transpose(1, 0, 2)

    def guide(self):
        """Presence probabilities for every test task under the plan's guide (computed once per guide)."""
        g, dg = self.plan.guide, self.plan.depth_guides
        if (g, dg) not in self._guides:
            self._guides[(g, dg)] = self._guide(g, dg)
        return self._guides[(g, dg)]

    def _guide(self, g, dg):
        t0 = time.time()
        if g == "match":                                       # no training data: nothing is fitted
            return self.match(self._features_of("test"))
        Xtr, Ytr, Xva, Yva, Xte = (self._features_of("train"), self._Y(self.train), self._features_of("val"), self._Y(self.val),
                                   self._features_of("test"))
        if g not in ("trees", "trees&nn", "lines", "lines&nn"):
            raise ValueError(f"guide {g} is not available for the DeepCoder-style language")
        c6 = lambda p: np.clip(p, 1e-6, 1)
        if g in ("lines", "lines&nn"):                         # study 16: P(function at line k)
            pr = self.line_trees(Xtr, Xva, Xte)
            if g == "lines&nn":
                pr = np.sqrt(c6(pr) * c6(self.nn(Ytr, Yva))[:, None, :])
        else:
            ps = [self.trees(Xtr, Ytr, Xva, Yva, Xte) if x == "trees" else self.nn(Ytr, Yva) for x in g.split("&")]
            pr = ps[0] if len(ps) == 1 else np.exp(np.mean([np.log(c6(p)) for p in ps], 0))   # geometric mean
            if dg == "split&shared":                           # per-line guide x the presence guide
                pr = np.sqrt(c6(self.line_trees(Xtr, Xva, Xte)) * c6(pr)[:, None, :])
        self.log(f"guide {g} ready in {time.time()-t0:.0f}s")
        return pr

    def trace_tasks(self):
        """The tasks whose searches train the state model: plan.state_trace_tasks of each length 2 to 5, made from
        seeds base + 42 to base + 45 as in study 20 (so for the same seed and count they are study 20's)."""
        DC, n = self.DC, self.plan.state_trace_tasks
        return sum([DC.make_dataset(n, self.base + 40 + L, (L,)) for L in (2, 3, 4, 5)], [])

    def state_guide(self):
        """The state model the plan names, trained on the search's own traces, as a StateGuide; with what it cost.

        The traces come from the per-line guide with the engine of study 20 (states as sets, output type on the
        last line): every visited state that holds only variables of the reference program or of the program the
        search found is on a path, up to 100 others per task are not (distsearch.collect). "hand" fits boosted
        trees on study 20's relations; "generated" first selects 240 relations from a generic graded pool on the
        first 150 trace tasks of each length (study 22) and fits on those. Trained once per kind."""
        from .search import RelationStateGuide
        import distsearch as DS
        kind = self.plan.state_model
        if kind not in ("hand", "generated"):
            raise ValueError(f"the plan names no state model ({kind!r})")
        if kind in self._state_guides:
            return self._state_guides[kind]
        n, setting = self.plan.state_trace_tasks, (self.plan.state_trace_tasks, self.plan.state_trace_budget)
        # Both kinds learn from the same traces. Only "generated" needs the raw states and values, which are most of
        # the traces' memory, so "hand" collects without them (its rows, labels and features are the same either
        # way: DS.collect computes them before and apart from the raw part). Traces kept with raw states serve both.
        raw = kind == "generated"
        if self._traces is None or self._traces[0] != setting or (raw and "states" not in self._traces[2]):
            cpu0 = time.process_time()
            trace = self.trace_tasks()
            PL = self.line_trees(self._features_of("train"), self._features_of("val"), self._F(trace))
            cpu1 = time.process_time()
            R = DS.collect(trace, PL, self.plan.state_trace_budget, np.random.default_rng(1000 * self.seed), n_neg=100,
                           raw=raw, dedup="set", last_type=True)
            self._traces = (setting, trace, R, cpu1 - cpu0, time.process_time() - cpu1)
        _, trace, R, cpu_guide, cpu_traces = self._traces
        cpu2 = time.process_time()
        info = {"kind": kind, "trace_tasks": len(trace), "trace_budget": self.plan.state_trace_budget,
                "trace_solved": float(np.mean(R["solved"])), "rows": int(len(R["y"])), "on_path": int(R["y"].sum())}
        if kind == "generated":
            import genrel as G
            keep = (R["task"] % n) < min(150, n)              # the first 150 trace tasks of each length
            sub = {k: R[k][keep] for k in ("X", "y", "task", "depth", "src")}
            sub["states"] = [s for s, k in zip(R["states"], keep) if k]
            sub["values"] = R["values"]
            selection, sel_info = G.select_graded(trace, sub, kit=G.make_kit(G.CLAMP), K=240, seed=self.seed, side="target",
                                                  log=lambda m: None)
            relations = G.FastGradedRel(selection)
            X = DS.features_of(trace, R, relations)
            info.update(relations=len(selection), selection=[list(s) for s in selection],
                        selection_kinds=sel_info["kinds"], gain_covered=sel_info["gain_covered"])
        else:
            relations, X = DS.Target, R["X"]
            info.update(relations=int(DS.NREL))
        cpu3 = time.process_time()
        flat, fit_info, _ = DS.fit_state_model(X.astype(np.float64), R["y"].astype(int), R["task"], seed=self.seed)
        model = DS.StateModel(flat, w=self.plan.state_weight, form="lin", clip=8.0, rel=relations)
        info.update(fit_info)
        info["cpu_seconds"] = {"guide_for_traces": cpu_guide, "traces": cpu_traces, "relations": cpu3 - cpu2,
                               "fit": time.process_time() - cpu3}
        self.log(f"state model '{kind}': {info['rows']:,} rows from {len(trace)} trace tasks, {fit_info['trees']} trees, "
                 f"held-out AUC {fit_info['auc_held_out']:.3f}, {sum(info['cpu_seconds'].values()):.0f}s CPU")
        self._state_guides[kind] = (RelationStateGuide(model), info)
        return self._state_guides[kind]

    def search_one(self, i, budget, guide_probabilities=None):
        """Search test task i under the plan through nnps.search.LineSearchEngine; returns a SearchResult.

        The plan decides the engine settings and the state model; guide_probabilities, if given, replaces the plan's
        guide for this task (a uniform prior gives the blind search). Every program found is re-executed."""
        from .search import LineProblem, LineSearchEngine, SearchBudget, FOUND
        if not isinstance(budget, SearchBudget):
            budget = SearchBudget(max_evaluations=int(budget))
        pr = self.guide()[i] if guide_probabilities is None else guide_probabilities
        guide = self.state_guide()[0] if self.plan.state_model else None
        result = LineSearchEngine(**(self.plan.engine or {})).search(LineProblem(self.test[i], pr), guide, budget)
        if result.status == FOUND:
            assert self.DC.check(self.test[i], list(result.candidates[0]))     # re-execute every solution
        return result

    def run(self, budget=10000):
        """Solve every test task. budget: a number of candidates, or an nnps.search.SearchBudget.

        With no state model and a number of candidates this is the search of studies 11 to 16, unchanged. Otherwise
        every task goes through nnps.search.LineSearchEngine, which gives the same candidates for the same settings
        and also reports what each search spent and why it stopped."""
        from .search import SearchBudget, FOUND
        DC, pr, cands, progs = self.DC, self.guide(), [], []
        if not self.plan.state_model and not isinstance(budget, SearchBudget):
            for i, t in enumerate(self.test):
                c, p = DC.search(t, pr[i], budget) if pr.ndim == 2 else search_lines(t, pr[i], budget)
                if c is not None:
                    assert DC.check(t, p)                      # re-execute every solution
                cands.append(c)
                progs.append(None if p is None else [[DC.NAMES[f], list(a)] for f, a in p])
            c = np.array([x if x is not None else 10 ** 9 for x in cands])
            self.log(f"solved {np.mean(c <= budget):.3f} within {budget} candidates ({np.mean(c <= 1000):.3f} within 1,000)")
            return {"cands": cands, "progs": progs, "ref_len": [len(t["prog"]) for t in self.test]}
        if not isinstance(budget, SearchBudget):
            budget = SearchBudget(max_evaluations=int(budget))
        state_info = self.state_guide()[1] if self.plan.state_model else None
        searches = []
        for i, t in enumerate(self.test):
            r = self.search_one(i, budget)
            found = r.status == FOUND
            cands.append(r.evaluations if found else None)
            progs.append([[DC.NAMES[f], list(a)] for f, a in r.candidates[0]] if found else None)
            searches.append({"status": r.status, "stop_reason": r.stop_reason, "evaluations": r.evaluations,
                             "work": r.work, "guide_work": r.guide_work, "cpu_seconds": r.cpu_seconds})
        solved = np.mean([c is not None for c in cands])
        self.log(f"solved {solved:.3f} under {budget}")
        return {"cands": cands, "progs": progs, "ref_len": [len(t["prog"]) for t in self.test], "searches": searches,
                "state_model": state_info, "engine": dict(self.plan.engine)}


def search_lines(task, PL, budget, eps=0.02):
    """deepcoder.search with a probability per function for each line: PL has shape (lines, functions);
    a candidate line's probability comes from the row of the line it would fill (study 16)."""
    import heapq, itertools
    import deepcoder as DC
    NF, MAXT = DC.NF, DC.MAXT
    ins, outs = task["ins"], task["outs"]
    n_ex = len(ins)
    P = (1 - eps) * np.asarray(PL, dtype=np.float64) / np.maximum(np.sum(PL, 1, keepdims=True), 1e-12) + eps / NF
    LP = -np.log(P)
    tick = itertools.count()
    heap, seen = [], set()

    def children(types, line):
        lp, ch = LP[min(line, len(LP) - 1)], []
        for f in range(NF):
            a = DC.arg_choices(types, f)
            if a:
                c = lp[f] + np.log(len(a))
                ch += [(c, f, args) for args in a]
        ch.sort(key=lambda x: x[0])
        return ch

    def push_first(cost, envs, types, prog):
        ch = children(types, len(prog))
        if ch:
            heapq.heappush(heap, (cost + ch[0][0], next(tick), cost, envs, types, prog, ch, 0))

    push_first(0.0, [list(x) for x in ins], list(task["sig"]), ())
    n = 0
    target = [repr(o) for o in outs]
    while heap and n < budget:
        _, _, pcost, envs, types, prog, ch, k = heapq.heappop(heap)
        if k + 1 < len(ch):
            heapq.heappush(heap, (pcost + ch[k + 1][0], next(tick), pcost, envs, types, prog, ch, k + 1))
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
            return n, nprog
        if len(nprog) >= MAXT:
            continue
        sig = repr(vals)
        if any(repr([envs[e][j] for e in range(n_ex)]) == sig for j in range(len(types))):
            continue
        key = (repr(sorted(repr([envs[e][j] for e in range(n_ex)]) for j in range(len(types)))), sig)
        if key in seen:
            continue
        seen.add(key)
        nenvs = [envs[e] + [vals[e]] for e in range(n_ex)]
        push_first(pcost + c, nenvs, types + [DC.FUNCS[f][2]], nprog)
    return None, None


# ------------------------------------------------------------------------------------------- many operations
class ManyOpsDomain:
    def __init__(self, plan, seed, K=200, cold=True, n_train=20000, log=print):
        import random
        import manyops as M
        self.M, self.plan, self.seed, self.K, self.log = M, plan, seed, K, log
        self.lang = M.Lang(K)
        base = 100000 + 1000 * seed + K + (500 if cold else 0)  # the studies' data (studies 6 and 9)
        if cold:
            held = sorted(random.Random(base).sample(range(K), K // 5))
            self.trained = [k for k in range(K) if k not in set(held)]
            self.train = M.make_dataset(self.lang, n_train, base + 1, allowed=self.trained)
            self.val = M.make_dataset(self.lang, 2000, base + 2, allowed=self.trained)
            self.test = M.make_dataset(self.lang, 300, base + 3, need=held)
        else:
            held, self.trained = [], list(range(K))
            self.train, self.val, self.test = (M.make_dataset(self.lang, n_train, base + 1), M.make_dataset(self.lang, 2000, base + 2),
                                               M.make_dataset(self.lang, 300, base + 3))
        self.unseen = len(held)

    def guide(self):
        import manylearn as ML
        M, K, seed, g = self.M, self.K, self.seed, self.plan.guide
        match = ML.Match(self.lang, len(M.SIT_CARD), beta=0.5)
        if g == "match":
            return match
        D, Dc = M.descriptors(self.lang)
        X, y = M.dataset(self.lang, self.train)
        Xv, yv = M.dataset(self.lang, self.val)
        cards = M.row_cards(self.lang)
        t0 = time.time()
        if g == "tt_drop*match":
            m = ML.TwoTower(K, self.trained, cards, D, Dc, encoder="tt", op_inputs="desc", seed=seed, r=32, norm=0, init=0.01,
                            lr=1e-3, iddrop=0.3).fit(X, y, Xv, yv)
        elif g == "nn_drop*match":
            m = ML.TwoTower(K, self.trained, cards, D, Dc, encoder="mlp", op_inputs="desc", seed=seed, iddrop=0.3).fit(X, y, Xv, yv)
        else:
            raise ValueError(f"guide {g} is not available for the many-operations language")
        self.log(f"guide {g} trained in {time.time()-t0:.0f}s")
        return ML.Mix(m, match, 0.25, "prod")

    def run(self, budget=1000):
        M, lang, g = self.M, self.lang, self.guide()
        cache, cands, progs = {}, [], []
        for t in self.test:
            c, p = M.search(lang, g, t, budget, cache=cache)
            if c is not None:
                assert len(p) <= M.MAXLEN and [lang.run(list(p), a) for a in t["ins"]] == t["outs"]   # re-execute
            cands.append(c)
            progs.append(None if p is None else [lang.names[s] for s in p])
        c = np.array([x if x is not None else 10 ** 9 for x in cands])
        self.log(f"solved {np.mean(c <= budget):.3f} within {budget} candidates")
        return {"cands": cands, "progs": progs, "ref_len": [len(t["prog"]) for t in self.test]}
