"""Programming by example with the study 29 engine (`xe.c`): one call from examples to a program.

    from nnps import synthesize
    r = synthesize("st", [(["john.smith@acme.com"], "acme"), (["ann.lee@globex.org"], "globex")], time_limit=1.0)
    print(r["text"])            # the program, one line per step
    r["run"](["bo.diaz@initech.net"])  -> "initech"

Vocabularies: "il" (integer lists), "st" (strings), "bv" (32-bit numbers), each with its own functions
(`voc_<name>.FUNCS`). The scorer is study 28's for that vocabulary (`scorer="gen"`, the default; trained models are
needed in the cache folder) or none (`scorer=None`). If a search goes through every candidate without a fit, it
starts again keeping copies of values found with other lines (study 29). Returns the shortest program the search
finds within the budget that fits every example, or None; a program that fits may still be wrong on other inputs
(studies 26-29: 10-45% of fits), so check it on inputs of your own.
"""
import importlib
import os
import sys

_SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)

_ENGINES = {}


def _engine(voc, scorer, seed):
    import xe
    key = (voc, scorer, seed)
    if key not in _ENGINES:
        V = importlib.import_module("voc_" + voc)
        E = xe.Engine(V)
        E.set_lazy(True)
        A = None
        if scorer:
            import run29
            A = run29.Arms(E, voc, seed)
        _ENGINES[key] = (V, E, A)
    return _ENGINES[key]


def _type(x):
    return "I" if isinstance(x, int) and not isinstance(x, bool) else "L"


def synthesize(vocabulary, examples, max_lines=6, time_limit=1.0, scorer="gen", training_seed=32, order=1):
    """examples: [(inputs, output), ...] with at most two inputs; strings, lists of integers or integers.
    Returns {"program", "text", "lines", "cpu", "run"} or None."""
    import vocab
    if not examples:
        raise ValueError("no examples")
    if scorer not in (None, "gen"):
        raise ValueError("scorer: 'gen' or None")
    V, E, A = _engine(vocabulary, scorer, training_seed)
    ins = [list(i) for i, _ in examples]
    outs = [o for _, o in examples]
    sig = [_type(x) for x in ins[0]]
    if len(sig) > 2 or any([_type(x) for x in i] != sig for i in ins):
        raise ValueError("at most two inputs, of the same types in every example")
    task = {"sig": sig, "ins": ins, "outs": outs, "out_type": _type(outs[0])}
    if A is not None:
        A.scorer("gen")
    spent = 0.0
    for L in range(1, max_lines + 1):            # a search per line limit, shortest first
        left = time_limit - spent
        if left <= 0:
            break
        r = E.search(task, model=A is not None, zref=-3.0, maxl=L, time_limit=left, perm=vocab.order(V, order))
        if r.get("error"):
            raise RuntimeError(r["error"])
        if r["ran_out"] and left - r["cpu"] > 1e-3:
            E.set_dupl(2)
            r2 = E.search(task, model=A is not None, zref=-3.0, maxl=L, time_limit=left - r["cpu"], perm=vocab.order(V, order))
            E.set_dupl(0)
            r2["cpu"] += r["cpu"]
            r = r2
        spent += r["cpu"]
        if r["prog"] is not None and vocab.check(V, task, r["prog"]):
            prog = r["prog"]
            names = [f"x{i}" for i in range(len(sig))] + [f"y{k}" for k in range(len(prog))]
            text = "\n".join(f"{names[len(sig) + k]} = {V.FUNCS[f][0]}({', '.join(names[a] for a in args)})" for k, (f, args) in enumerate(prog))

            def run(inputs, prog=prog, sig=sig):
                env = vocab.run(V, prog, sig, list(inputs))
                return None if env is None else env[-1]
            return {"program": prog, "text": text, "lines": len(prog), "cpu": spent, "run": run}
    return None
