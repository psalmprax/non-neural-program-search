"""Regression tests: the integrated system must reproduce the studies' stored results exactly.

    python3 -m nnps.regress chain-trees chain-nn deepcoder manyops

  chain-trees  core plan on pool 10            = study 13's all-parts loop   (results10_loop_idiom_L7_10_d600.json)
  chain-nn     neural part allowed, pool 10    = study 15's trees & neural net loop (results10_loop_idiom_L7_10_gnn.json)
  deepcoder    trees and trees & nn, seed 3    = study 15's scale-test runs  (results11_3_hyb.json), and the
               default per-line guides (lines, lines & nn) = study 16 (results16_scale_3.json)
  manyops      tensor train x matching and neural net x matching, 200 operations, seed 3, a fifth unseen
                                               = study 9                     (results9_K200_3_cold.json)
  seq          the sequence predictor on synthetic streams (stored in results18_regress.json, to 0.002 bits) and, where
               the caches of study 18 exist on this machine, its validation numbers on both streams
Requires the original source checkout with stored results; installed-wheel reproduction is not supported.
Every program the system reports is also re-executed inside the system itself. The DeepCoder-style checks name
state_model="off": the stored results were made without a state model, whatever the default becomes.
"""
import json, sys
from pathlib import Path

from . import Config, System
from ._archive import ArchiveUnavailable, require_archive, require_tasks

RES = Path(__file__).resolve().parents[2] / "results"


def same(name, got, want, keys):
    bad = [k for k in keys if got[k] != want[k]]
    print(f"{name}: {'IDENTICAL' if not bad else 'DIFFERENT in ' + ', '.join(bad)}", flush=True)
    return not bad


def main(which):
    which = tuple(which)
    require_tasks(__file__, which)
    ok = True
    if "chain-trees" in which:
        want = json.load(open(RES / "results10_loop_idiom_L7_10_d600.json"))["arms"]["ALLd"]
        got = System(Config()).self_improve(pool_seed=10)
        ok &= same(f"chain, core plan, pool 10: curve {got['curve']}", got, want, ["curve", "solved_round", "progs", "executions"])
    if "chain-nn" in which:
        want = json.load(open(RES / "results10_loop_idiom_L7_10_gnn.json"))["arms"]["ALLd"]
        got = System(Config(neural_allowed=True)).self_improve(pool_seed=10)
        ok &= same(f"chain, trees & neural net, pool 10: curve {got['curve']}", got, want, ["curve", "solved_round", "progs", "executions"])
    if "deepcoder" in which:
        want = json.load(open(RES / "results11_3_hyb.json"))["results"]
        for neural, arm in ((False, "trees"), (True, "trees&nn")):
            got = System(Config(neural_allowed=neural, depth_guides="off", state_model="off")).solve_deepcoder(seed=3)
            ok &= same(f"DeepCoder-style, {arm}, seed 3", got, want[arm], ["cands", "progs"])
    if "deepcoder" in which or "deepcoder-lines" in which:
        want = json.load(open(RES / "results16_scale_3.json"))["results"]
        for neural, arm in ((False, "lines"), (True, "lines&nn")):
            got = System(Config(neural_allowed=neural, state_model="off")).solve_deepcoder(seed=3)
            ok &= same(f"DeepCoder-style, default {arm}, seed 3", got, want[arm], ["cands", "progs"])
    if "manyops" in which:
        want = json.load(open(RES / "results9_K200_3_cold.json"))["results"]
        for neural, arm in ((False, "prod(tt_drop,match,0.25)"), (True, "prod(nn_drop,match,0.25)")):
            got = System(Config(neural_allowed=neural)).solve_manyops(seed=3, K=200, cold=True)
            ok &= same(f"many operations, {arm}, seed 3 cold", got, want[arm], ["cands", "progs"])
    if "seq" in which:
        ok &= seq_checks()
    print("ALL IDENTICAL" if ok else "REGRESSION FAILED", flush=True)
    return ok


def seq_streams():
    """Deterministic synthetic streams: 'files' that reuse their own names (text), and composite tokens whose mix
    drifts with the position in the stream (tokens)."""
    import numpy as np
    rng = np.random.default_rng(18)
    words = ["alpha", "beta", "gamma", "delta", "count", "total", "index", "value", "result", "buffer", "node", "item"]

    def file():
        names = [str(rng.choice(words)) + "_" + str(rng.integers(0, 99)) for _ in range(6)]
        lines = []
        for _ in range(int(rng.integers(40, 90))):
            a, b, c = rng.choice(names, 3)
            lines.append(rng.choice([f"{a} = {b} + {c}", f"if {a} > {b}:", f"    return {c}", f"def get_{a}({b}):", f"    {a}.append({c})"]))
        return "\n".join(lines) + "\n"

    def tokens():
        n = int(rng.integers(60, 140))
        t = np.arange(n)
        hi = np.where(rng.random(n) < 0.85, 12, np.where(rng.random(n) < 0.2 + 0.5 * t / 140, 3, rng.integers(0, 15, n)))
        return (hi * 4 + rng.integers(0, 4, n)).astype(np.int32)
    return [file() for _ in range(60)], [file() for _ in range(12)], [tokens() for _ in range(400)], [tokens() for _ in range(80)]


def seq_checks(write=False):
    require_archive(__file__, () if write else ("results18_regress.json",))
    import os
    import numpy as np
    quiet = lambda m: None
    tr, te, ttr, tte = seq_streams()
    got = {}
    m = System(Config(), log=quiet).sequence_model("text").fit(tr)
    b = m.bits(te)
    got["text"] = float(b.sum() / sum(map(len, te)))
    for name, low in (("tokens", None), ("tokens+side", 2)):
        m = System(Config(), log=quiet).sequence_model("tokens", nbits=6, low_bits=low).fit(ttr)
        got[name] = float(m.bits(tte).sum() / sum(map(len, tte)))
    path = RES / "results18_regress.json"
    if write:
        json.dump(got, open(path, "w"), indent=1)
    want = json.load(open(path))
    ok = True
    for k in want:
        good = abs(got[k] - want[k]) < 0.002
        print(f"sequence predictor, synthetic {k}: {got[k]:.4f} bits per symbol (stored {want[k]:.4f}) {'IDENTICAL' if good else 'DIFFERENT'}", flush=True)
        ok &= good
    cache = os.environ.get("NNPS_CACHE18", "/home/claude/data/cache18")
    if os.path.isfile(os.path.join(cache, "A.npz")) and os.path.isfile(os.path.join(cache, "B.npz")):
        require_archive(__file__, ("results18_dev_A_s3.json", "results18_dev_B_s3.json",
                                   "results18_dev_B_x4.json"))
        import importlib.util
        spec = importlib.util.find_spec("run18")
        expected = RES.parent / "src" / "run18.py"
        if spec is None or spec.origin is None or Path(spec.origin).resolve() != expected.resolve():
            raise ArchiveUnavailable("Study 18 cached checks require run18 from the matching source checkout.")
        import run18 as R
        D = R.load("B")
        for name, cfg, stored in (("registered", R.CM_B, "s3"), ("with side contexts", R.CM_BX, "x4")):
            out, _, mm = R.cm_B(cfg, D, upto=1)
            mm.close()
            v = float(out[D["period"] == 1].mean() / R.LN2)
            rows = json.load(open(RES / f"results18_dev_B_{stored}.json"))["rows"]
            w = rows[0]["val_bits"] if stored == "s3" else [r for r in rows if r["name"] == "+ 9 side contexts + node weights + position numbers"][0]["val_bits"]
            print(f"study 18, payment tokens, {name}: validation {v:.4f} (stored {w:.4f}) {'IDENTICAL' if abs(v - w) < 1e-9 else 'DIFFERENT'}", flush=True)
            ok &= abs(v - w) < 1e-9
        D = R.load("A")
        out, _, _, mm = R.cm_A(R.CM_A, D)
        mm.close()
        v = float(out["val"][D["val"] >= 0].mean() / R.LN2)
        w = json.load(open(RES / "results18_dev_A_s3.json"))["rows"][0]["val_bits"]
        print(f"study 18, program text, registered setting: validation {v:.4f} (stored {w:.4f}) {'IDENTICAL' if abs(v - w) < 1e-9 else 'DIFFERENT'}", flush=True)
        ok &= abs(v - w) < 1e-9
    else:
        print("SKIPPED study 18 cached validation: A.npz/B.npz unavailable (python3 run18.py prep builds them)")
    return ok


if __name__ == "__main__":
    try:
        result = main(sys.argv[1:])
    except ArchiveUnavailable as exc:
        print(f"UNAVAILABLE: {exc}", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(0 if result else 1)
