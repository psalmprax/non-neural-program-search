"""Regression tests: the integrated system must reproduce the studies' stored results exactly.

    python3 -m nnps.regress chain-trees chain-nn deepcoder manyops

  chain-trees  core plan on pool 10            = study 13's all-parts loop   (results10_loop_idiom_L7_10_d600.json)
  chain-nn     neural part allowed, pool 10    = study 15's trees & neural net loop (results10_loop_idiom_L7_10_gnn.json)
  deepcoder    trees and trees & nn, seed 3    = study 15's scale-test runs  (results11_3_hyb.json), and the
               default per-line guides (lines, lines & nn) = study 16 (results16_scale_3.json)
  manyops      tensor train x matching and neural net x matching, 200 operations, seed 3, a fifth unseen
                                               = study 9                     (results9_K200_3_cold.json)
Every program the system reports is also re-executed inside the system itself.
"""
import json, sys
from pathlib import Path

from . import Config, System

RES = Path(__file__).resolve().parents[2] / "results"


def same(name, got, want, keys):
    bad = [k for k in keys if got[k] != want[k]]
    print(f"{name}: {'IDENTICAL' if not bad else 'DIFFERENT in ' + ', '.join(bad)}", flush=True)
    return not bad


def main(which):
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
            got = System(Config(neural_allowed=neural, depth_guides="off")).solve_deepcoder(seed=3)
            ok &= same(f"DeepCoder-style, {arm}, seed 3", got, want[arm], ["cands", "progs"])
    if "deepcoder" in which or "deepcoder-lines" in which:
        want = json.load(open(RES / "results16_scale_3.json"))["results"]
        for neural, arm in ((False, "lines"), (True, "lines&nn")):
            got = System(Config(neural_allowed=neural)).solve_deepcoder(seed=3)
            ok &= same(f"DeepCoder-style, default {arm}, seed 3", got, want[arm], ["cands", "progs"])
    if "manyops" in which:
        want = json.load(open(RES / "results9_K200_3_cold.json"))["results"]
        for neural, arm in ((False, "prod(tt_drop,match,0.25)"), (True, "prod(nn_drop,match,0.25)")):
            got = System(Config(neural_allowed=neural)).solve_manyops(seed=3, K=200, cold=True)
            ok &= same(f"many operations, {arm}, seed 3 cold", got, want[arm], ["cands", "progs"])
    print("ALL IDENTICAL" if ok else "REGRESSION FAILED", flush=True)
    return ok


if __name__ == "__main__":
    raise SystemExit(0 if main(sys.argv[1:]) else 1)
