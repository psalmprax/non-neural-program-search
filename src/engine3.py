"""Engine changes proposed by the second outside review of study 20, as options on top of distsearch.search
(exploratory; not used by studies 20 and 21, whose engine is distsearch.search with dedup="set", last_type=True).

  live       no dead ends by construction. A created variable that no later line reads is "unused". Each further
             line reads at most two unused variables and adds one, so a state with more unused variables than
             (lines left + 1) can only be completed with dead lines; it is not expanded. On the last possible line
             only lines that read every unused variable are tried. A program with a dead line is the same program
             without it, which is shorter and stays reachable, so no solvable task becomes unsolvable in principle.
             Two derivations of the same set of values can leave different variables unused, so a state is the
             pair (set of values, set of unused values).
  root_pen   the root gets a state cost too (study 20 gives it 0, so every first line is tried before any second).
  commute    for ZIPWITH with +, *, min, max the argument order does not matter: only one order is tried.
  With all three off and no early exit the candidates are those of distsearch.search(dedup="set", last_type=True)
  (checked in test_engine3.py). The last line stops at the first example that does not give the target (same
  candidates, fewer function calls), and a result is compared with the target by value.

  fit_weighted   the state model of distsearch.fit_state_model with a weight per training row, for training sets
                 balanced by depth.
"""
import gc, heapq, itertools, time

import numpy as np

import deepcoder as DC
import distsearch as DS

COMMUTATIVE = {i for i, n in enumerate(DC.NAMES) if n in ("ZIPWITH(+)", "ZIPWITH(*)", "ZIPWITH(min)", "ZIPWITH(max)")}


def partner_rules(trials=30, seed=0):
    """Found by trying, not written by hand: pairs (f, g) of two-list functions of the language such that g undoes
    f, i.e. for y = f(a, b) one argument can be computed from y and the other one. Returned as
    (f, g, y_first, known, order): with `known` in {0: the first argument, 1: the second} at hand, the missing
    argument is g(y, known) if y_first else g(known, y), and the line that then gives y is f(known, missing) if
    order == 0 else f(missing, known). Checked on random lists of equal length."""
    import random
    rng = random.Random(seed)
    two = [i for i, (_, a, r, _) in enumerate(DC.FUNCS) if a == (DC.L_, DC.L_) and r == DC.L_]
    data = []
    for _ in range(trials):
        n = rng.randint(3, 8)
        data.append(([rng.randint(-9, 9) for _ in range(n)], [rng.randint(-9, 9) for _ in range(n)]))
    rules = []
    for f in two:
        ys = [DC.apply(f, [a, b]) for a, b in data]
        if any(y is None for y in ys):
            continue
        for g in two:
            for y_first in (True, False):
                for known in (0, 1):
                    ok = True
                    for (a, b), y in zip(data, ys):
                        k, missing = (a, b) if known == 0 else (b, a)
                        if DC.apply(g, [y, k] if y_first else [k, y]) != missing:
                            ok = False
                            break
                    if ok:
                        rules.append((f, g, y_first, known, 0 if known == 0 else 1))
    # two rules that compute the same missing argument from (target, new variable) and complete it to the same
    # line result are one rule at search time; keep the first
    kept, seen = [], set()
    for f, g, y_first, known, order in rules:
        sig = []
        for a, b in data:
            v = a                                              # the new variable plays `known`
            y = DC.apply(f, [v, b] if known == 0 else [b, v])
            miss = DC.apply(g, [y, v] if y_first else [v, y])
            sig.append((repr(y), repr(miss)))
        key = (f, repr(sig))
        if key not in seen:
            seen.add(key)
            kept.append((f, g, y_first, known, order))
    return kept


def search(task, PL, budget=10000, time_limit=None, model=None, eps=0.02, live=True, root_pen=0.0, commute=True, rel=None, trace=None, partner=None,
           fits=None, k=1, extra=0):
    """fits (a list; 30 November 2026, exploratory): do not stop at the first program that fits. Every fitting
    program is appended as (program, candidates so far, CPU so far); the search stops when k have been found or
    `extra` candidates after the first. The result describes the first one, as without `fits`."""
    was = gc.isenabled()
    gc.disable()
    try:
        return _search(task, PL, budget, time_limit, model, eps, live, root_pen, commute, model.rel if model is not None else (rel or DS.Target), trace, partner,
                       fits, k, extra)
    finally:
        if was:
            gc.enable()


def _search(task, PL, budget, time_limit, model, eps, live, root_pen, commute, rel, trace, partner, fits=None, k_fits=1, extra_n=0):
    NF, MAXT = DC.NF, DC.MAXT
    t0 = time.process_time()
    ins, outs = task["ins"], task["outs"]
    n_ex = len(ins)
    P = (1 - eps) * np.asarray(PL, dtype=np.float64) / np.maximum(np.sum(PL, 1, keepdims=True), 1e-12) + eps / NF
    LP = -np.log(P)
    tick = itertools.count()
    heap, seen, memo, memo_last = [], set(), {}, {}
    T = rel(outs, task["out_type"]) if (model is not None or trace is not None) else None
    out_type = task["out_type"]
    n_in, hidden = len(task["sig"]), 0
    if partner and out_type != DC.L_:
        partner = None                                         # the rules are about functions that return a list

    def children(types, line):
        key = (tuple(types), min(line, len(LP) - 1))
        ch = memo.get(key)
        if ch is None:
            lp, ch = LP[key[1]], []
            only = out_type if line == MAXT - 1 else None
            for f in range(NF):
                if only is not None and DC.FUNCS[f][2] != only:
                    continue
                a = DC.arg_choices(types, f)
                if a and commute and f in COMMUTATIVE:
                    a = [x for x in a if x[0] <= x[1]]
                if a:
                    c = lp[f] + np.log(len(a))
                    ch += [(c, f, args) for args in a]
            ch.sort(key=lambda x: x[0])
            memo[key] = ch
        return ch

    def last_children(types, need):
        """The last possible line of a state whose unused variables sit at the indices `need`: only lines that read
        all of them."""
        key = (tuple(types), need)
        ch = memo_last.get(key)
        if ch is None:
            ch = memo_last[key] = [x for x in children(types, MAXT - 1) if need <= set(x[2])]
        return ch

    def push_first(cost, envs, types, prog, pen, extra):
        if live and len(prog) == MAXT - 1:
            sigs, unused = extra[2], extra[3]
            ch = last_children(types, frozenset(i for i, s in enumerate(sigs) if s in unused))
        else:
            ch = children(types, len(prog))
        if ch:
            heapq.heappush(heap, (cost + ch[0][0] + pen, next(tick), cost, envs, types, prog, ch, 0, pen, extra))

    sigs0 = tuple(repr([x[j] for x in ins]) for j in range(len(task["sig"])))
    root_best = T.root(ins, task["sig"]) if T is not None else None
    push_first(0.0, [list(x) for x in ins], list(task["sig"]), (), root_pen if model is not None else 0.0, (frozenset(sigs0), root_best, sigs0, frozenset()))
    n = 0
    while heap:
        if fits:
            if n >= fits[0][1] + extra_n:
                break
        elif n >= budget and (time_limit is None or time.process_time() - t0 >= time_limit):
            break
        _, _, pcost, envs, types, prog, ch, k, pen, extra = heapq.heappop(heap)
        if k + 1 < len(ch):
            heapq.heappush(heap, (pcost + ch[k + 1][0] + pen, next(tick), pcost, envs, types, prog, ch, k + 1, pen, extra))
        c, f, args = ch[k]
        n += 1
        fn, last = DC.FUNCS[f][3], len(prog) == MAXT - 1
        vals = []
        for e in range(n_ex):
            v = DC.apply(f, [envs[e][a] for a in args])
            if v is None or (last and v != outs[e]):
                break
            vals.append(v)
        if len(vals) < n_ex:
            continue
        nprog = prog + ((f, args),)
        if vals == outs:
            el = time.process_time() - t0
            if fits is None:
                return {"cands": n, "cpu": el, "prog": nprog, "n": n, "cpu_end": el, "hidden": hidden + (T.executions if T is not None else 0)}
            fits.append((nprog, n, el))
            if len(fits) >= k_fits:
                break
            continue
        if last:
            continue
        sig = repr(vals)
        vset, _, sigs, unused = extra
        if sig in vset:
            continue                                           # the new variable repeats an existing one
        nvset = vset | {sig}
        nun = (unused - {sigs[a] for a in args}) | {sig}
        if live:
            if len(nun) > (MAXT - len(nprog)) + 1:
                continue                                       # more unused variables than the lines left can read
            key = (nvset, nun)
        else:
            key = nvset
        if key in seen:
            continue
        seen.add(key)
        nenvs = [envs[e] + [vals[e]] for e in range(n_ex)]
        if partner and DC.FUNCS[f][2] == DC.L_:
            # does a variable of this state complete the new one to the target? (one function run per rule)
            hit = None
            for pf, pg, y_first, known, order in partner:
                hidden += 1
                miss = []
                for e in range(n_ex):
                    m = DC.apply(pg, [outs[e], vals[e]] if y_first else [vals[e], outs[e]])
                    if m is None:
                        break
                    miss.append(m)
                if len(miss) < n_ex:
                    continue
                ms = repr(miss)
                if ms in vset:
                    j, i = sigs.index(ms), len(types)
                    hit = (pf, (i, j) if order == 0 else (j, i))
                    break
            if hit is not None:
                n += 1                                         # the completing line is executed and counted like any candidate
                pf, pargs = hit
                res = [DC.apply(pf, [nenvs[e][a] for a in pargs]) for e in range(n_ex)]
                if res == outs:
                    el = time.process_time() - t0
                    return {"cands": n, "cpu": el, "prog": nprog + ((pf, pargs),), "n": n, "cpu_end": el, "hidden": hidden + (T.executions if T is not None else 0)}
        npen, best = 0.0, None
        if T is not None:
            best, x, z = T.child(extra[1], vals, DC.FUNCS[f][2], sig, model)
            if trace is not None:
                trace.append((np.array(x), frozenset(sigs[n_in:]) | {sig}, (sig, vals, DC.FUNCS[f][2])))
            if model is not None:
                npen = model.cost(z)
        push_first(pcost + c, nenvs, types + [DC.FUNCS[f][2]], nprog, npen, (nvset, best, sigs + (sig,), nun))
    if fits:
        p0, n0, c0 = fits[0]
        return {"cands": n0, "cpu": c0, "prog": p0, "n": n, "cpu_end": time.process_time() - t0, "hidden": hidden + (T.executions if T is not None else 0)}
    return {"cands": None, "cpu": None, "prog": None, "n": n, "cpu_end": time.process_time() - t0, "hidden": hidden + (T.executions if T is not None else 0)}


def dead_lines(task, prog):
    """Lines of a program whose result no later line reads (the last line is the answer)."""
    n_in, used = len(task["sig"]), set()
    for _, a in prog:
        used |= set(a)
    return sum(1 for i in range(len(prog) - 1) if (n_in + i) not in used)


def strip_dead(task, prog):
    """The same program without the lines that do not feed the answer (repeated until none is left). A line can
    give the target before every created variable has been read; the lines it does not need are dropped, so that
    they cannot fail on other inputs. The result computes the same answer wherever the original computes one."""
    n_in, prog = len(task["sig"]), [(f, tuple(a)) for f, a in prog]
    while True:
        used = set()
        for _, a in prog:
            used |= set(a)
        dead = [i for i in range(len(prog) - 1) if (n_in + i) not in used]
        if not dead:
            return tuple(prog)
        d = dead[-1]
        prog = [(f, tuple(x - 1 if x > n_in + d else x for x in a)) for j, (f, a) in enumerate(prog) if j != d]


def fit_weighted(X, y, g, weight=None, seed=0):
    """distsearch.fit_state_model with a weight per row."""
    import lightgbm as lgb
    from sklearn.metrics import roc_auc_score
    va = (g % 20) >= 17
    tr = ~va
    w = np.ones(len(y)) if weight is None else weight
    dtr = lgb.Dataset(X[tr], y[tr], weight=w[tr])
    dva = lgb.Dataset(X[va], y[va], weight=w[va], reference=dtr)
    b = lgb.train(dict(objective="binary", learning_rate=0.05, num_leaves=31, min_data_in_leaf=20, feature_fraction=0.8, bagging_fraction=0.8,
                       bagging_freq=1, lambda_l2=1.0, verbose=-1, num_threads=1, seed=seed),
                  dtr, num_boost_round=600, valid_sets=[dva], callbacks=[lgb.early_stopping(30, verbose=False)])
    b2 = lgb.Booster(model_str=b.model_to_string(num_iteration=b.best_iteration))
    return DS.flatten(b2), {"trees": b2.num_trees(), "auc_held_out": float(roc_auc_score(y[va], b2.predict(X[va])))}


def depth_weights(y, depth, mode="balance"):
    """Weights that give every depth the same share of on-path weight: off-path rows of a depth are scaled so that
    on-path : off-path is the same at every depth (the ratio it has over all rows)."""
    w = np.ones(len(y))
    overall = (y == 0).sum() / max((y == 1).sum(), 1)
    for d in np.unique(depth):
        k = depth == d
        pos, neg = (y[k] == 1).sum(), (y[k] == 0).sum()
        if pos and neg:
            w[k & (y == 0)] = overall * pos / neg
    return w
