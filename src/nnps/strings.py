"""String programs from examples, in BUSTLE's language (study 30's engine, `sx.c`), with hooks for an outside
proposer (a language model, a rule set, a person):

    from nnps.strings import synthesize_strings
    ex = [(["ann.lee@globex.org"], "ann"), (["bo.diaz@initech.net"], "bo"), (["xavier.y@acme.com"], "xavier")]
    r = synthesize_strings(ex, time_limit=2.0)
    r["text"]                    # "Left(in1, Minus(Find('.', in1), 1))"
    r["run"](["jo.king@umbrella.io"])            # "jo"

The domain ("globex") is not found from three examples within 10 s: the program is heavy. Seeding a part of it,
("Find", [("lit", "@"), ("in", 0)]) at weight 1, gives a fit within 10 s, but it is an If built from partial fits
that is wrong on a new address ("umbrell" for "jo.king@umbrella.io"): the hooks make fits easier to reach, not
right. Check every fit on inputs of your own.

Hooks (all optional; with none set the search is study 30's plain search):
  op_weights      {operation: weight}: 1 is CrossBeam's weight, larger comes later, 0 leaves the operation out
  constants       [(value, weight)]: constants beside the ones BUSTLE's extractor finds (strings or integers)
  seeds           [(expression, weight)]: whole expressions proposed from outside, as trees of ("lit", value),
                  ("in", k) and (operation name, [arguments]); their values become leaves of that weight, so the
                  search can finish them or build on them
  scorer          a LightGBM model file of study 30's value scorer (None: no scorer)
  occam           after a fit found with the scorer, search on with the plain order for a lighter fit (study 30:
                  the scorer's heavier fits were often wrong on held-out examples)
  unify           if nothing fits, build If(c, a, b) from stored values that fit parts of the examples
  ranker          f(fits) -> the chosen fit; fits are dicts with "tree", "text", "weight", "how" (default: lightest)
  max_len         the small-value filter (BUSTLE: 100): strings shorter than this, integers within +-(max_len - 1)
  max_exec        a cap on executed operations, beside or instead of the time limit (time_limit=None): the same
                  result on every machine. With top_k > 1 the pool of fits depends on how far the search got, so a
                  time limit gives different pools on machines of different speed (docs/check_28761d7.md)
  unlabeled       rows of inputs without outputs (study 31 tried them in the search and dropped them)
  split, patience, use_views, view_weight   study 31's engine is split=True, patience=2, use_views=True,
                  full_column_views=False (the registered setting; True ranks date formats over all rows)
  top_k           collect the k lightest fits that differ on the rows given (fits_found); 1: stop at the first

A program that fits every example can still be wrong on other inputs; check it on inputs of your own.
"""
import os
import sys

_SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_E = {}


def _engine(scorer):
    import sx
    if scorer not in _E:
        E = sx.Engine()
        E.lib.sx_set_max_values(20_000_000)          # study 30's caps: a search that reaches one stops
        E.lib.sx_set_max_bytes(3_000_000_000)
        if scorer:
            import lightgbm as lgb
            E.set_model(lgb.Booster(model_file=scorer))
        _E[scorer] = E
    return _E[scorer]


def _op_index(name):
    import bustle
    if isinstance(name, int):
        return name
    for i, o in enumerate(bustle.OPS):
        if o[0] == name:
            return i
    raise ValueError(f"unknown operation {name!r}")


def _norm(tree):
    """("Concatenate", [...]) -> (op index, [...]); leaves kept"""
    if tree[0] in ("lit", "in"):
        return tree
    return (_op_index(tree[0]), [_norm(k) for k in tree[1]])


def synthesize_strings(examples, time_limit=2.0, op_weights=None, constants=None, seeds=None, scorer=None, occam=True,
                       unify=True, ranker=None, max_len=100, zref=-3.0, wpen=1.0, pmax=8, maxb=64,
                       unlabeled=None, split=False, patience=0, use_views=False, full_column_views=True,
                       view_weight=2, top_k=1, cons_pen=0, piece_pen=0, max_exec=0):
    import bustle
    import run30
    import sx
    import views as views_mod
    if not examples:
        raise ValueError("no examples")
    if time_limit is None and not max_exec:
        raise ValueError("a search needs a time limit or an execution cap (max_exec)")
    t_lim = 0.0 if time_limit is None else float(time_limit)     # 0.0: no time limit for the engine
    ins = [list(i) for i, _ in examples]
    outs = [o for _, o in examples]
    if not all(isinstance(o, str) for o in outs) or not all(isinstance(x, str) for i in ins for x in i):
        raise ValueError("inputs and outputs are strings")
    unl_raw = [list(u) for u in (unlabeled or [])]
    if unl_raw and len(ins) + len(unl_raw) > 32:
        unl_raw = sx.Engine.select_unlabeled(unl_raw, 32 - len(ins))
    E = _engine(scorer)
    E.set_max_len(max_len)
    E.set_op_weights({k: v for k, v in (op_weights or {}).items()} or None)
    E.set_split(bool(split))
    E.set_patience(int(patience))
    nin_orig = len(ins[0])
    names = [f"in{k + 1}" for k in range(nin_orig)]
    base = bustle.constants(ins, outs)
    view_specs = []
    if use_views:
        vcols, vnames, view_specs = views_mod.views_with_specs(ins + unl_raw, len(ins), outs, full_column=full_column_views)
        all_rows = [row + [col[i] for col in vcols] for i, row in enumerate(ins + unl_raw)]
        ins_work, unl_work = all_rows[:len(ins)], all_rows[len(ins):]
        names += vnames
    else:
        ins_work, unl_work = [list(r) for r in ins], [list(r) for r in unl_raw]
    extra = [(v, w) for v, w in (constants or []) if v not in base]
    seed_trees, seed_vals = [], []
    all_work = ins_work + unl_work
    for tree, w in (seeds or []):
        tr = _norm(tree)
        vals = [run30.ev(tr, row, filt=False) for row in all_work]
        if any(v is None for v in vals) or len({bustle.typ(v) for v in vals}) != 1:
            continue                                     # a seed that fails on an example is dropped
        seed_trees.append(tr)
        seed_vals.append((vals, w))
    consts = base + [v for v, _ in extra]
    nin_work = len(ins_work[0])
    # a seed has a value per example, like an input: it goes in as one more input column, with its own weight
    rows_all = [row + [vals[e] for vals, _ in seed_vals] for e, row in enumerate(all_work)]
    rows_tr, rows_unl = rows_all[:len(ins_work)], rows_all[len(ins_work):]
    leafw = ([1] * len(base) + [int(w) for _, w in extra] + [1] * nin_orig
             + [int(view_weight)] * len(view_specs) + [int(w) for _, w in seed_vals])
    fits = []
    spent, execs = 0.0, 0
    try:
        E.set_leaf_weights(leafw)
        r = E.search(rows_tr, outs, consts, time_limit=t_lim, max_exec=int(max_exec), model=bool(scorer), wpen=wpen, zref=zref,
                     pmax=pmax, maxb=maxb, unlabeled=rows_unl or None, cons_pen=cons_pen, piece_pen=piece_pen,
                     top_k=int(top_k) if int(top_k) > 1 else None)
        spent = r["cpu"]
        execs = r["exec"]
        nleaf = len(consts)

        def tree_of(prog):
            def walk(p):
                if p[0] == "const":
                    return ("lit", consts[p[1]])
                if p[0] == "in":
                    return p if p[1] < nin_work else seed_trees[p[1] - nin_work]
                return (p[0], [walk(k) for k in p[1]])
            return walk(prog)
        if int(top_k) > 1 and r.get("fits"):
            for rf in r["fits"]:
                how = "split" if rf["pieces"] > 0 else ("scored search" if scorer else "search")
                fits.append({"tree": tree_of(rf["prog"]), "weight": rf["weight"], "pieces": rf["pieces"], "how": how})
        elif r["found"]:
            how = "split" if r.get("pieces", 0) > 0 else ("scored search" if scorer else "search")
            fits.append({"tree": tree_of(r["prog"]), "weight": r["weight"], "pieces": r.get("pieces", 0), "how": how})
            left = float("inf") if time_limit is None else time_limit - spent
            if scorer and occam and r["weight"] > 2 and left > 1e-3 and (not max_exec or execs < max_exec):
                r2 = E.search(rows_tr, outs, consts, time_limit=0.0 if time_limit is None else left,
                              max_exec=int(max_exec) - execs if max_exec else 0, model=False, maxb=min(maxb, r["weight"]),
                              unlabeled=rows_unl or None, cons_pen=cons_pen, piece_pen=piece_pen)
                spent += r2["cpu"]
                execs += r2["exec"]
                if r2["found"]:
                    fits.append({"tree": tree_of(r2["prog"]), "weight": r2["weight"], "pieces": r2.get("pieces", 0),
                                 "how": "lighter fit, plain search"})
        elif unify:
            u = E.unify()
            if u:
                w, c, a, b = u
                parts = [tree_of(E.program(i, None, nleaf)) for i in (c, a, b)]
                fits.append({"tree": (_op_index("If"), parts), "weight": w, "pieces": 0, "how": "If from partial fits"})
    finally:
        E.set_leaf_weights(None)
        E.set_op_weights(None)
        E.set_max_len(100)
        E.set_split(False)
        E.set_patience(0)
        E.set_topk(1)
        E.lib.sx_set_unlabeled(0, 0, 0)
    for f in fits:
        f["text"] = run30.show(f["tree"], names)
        f["fits"] = all(run30.ev(f["tree"], row, filt=False) == o for row, o in zip(ins_work, outs))
    fits = [f for f in fits if f["fits"]]
    if not fits:
        return None
    best = ranker(fits) if ranker else min(fits, key=lambda f: (f["weight"], len(f["text"])))

    def run(inputs, tree=best["tree"], specs=view_specs):
        row = list(inputs)
        if specs:
            row = views_mod.apply_view_specs([row], specs)[0]
        return run30.ev(tree, row, filt=False)
    return {**best, "fits_found": fits, "cpu": spent, "exec": execs, "run": run, "view_specs": view_specs, "names": names}
