"""Command line: python3 -m nnps <chain|deepcoder|manyops|plan> [options]

  python3 -m nnps plan chain                 show what the system would use, and why
  python3 -m nnps chain --pool 10            self-improvement loop on pool 10 of the chain language
  python3 -m nnps deepcoder --seed 3         DeepCoder-style language, seed 3
  python3 -m nnps manyops --seed 3 --K 200   200 operations, a fifth unseen in training
Options: --neural (allow the small neural net), --tt (trees & tensor train), --budget N, --out FILE
"""
import argparse, json

from . import Config, Situation, System

ap = argparse.ArgumentParser(prog="nnps")
ap.add_argument("what", choices=["chain", "deepcoder", "manyops", "plan"])
ap.add_argument("domain", nargs="?", default="chain")
ap.add_argument("--pool", type=int, default=10)
ap.add_argument("--seed", type=int, default=3)
ap.add_argument("--K", type=int, default=200)
ap.add_argument("--warm", action="store_true", help="many operations: every operation has training data")
ap.add_argument("--neural", action="store_true")
ap.add_argument("--tt", action="store_true")
ap.add_argument("--no-data", action="store_true")
ap.add_argument("--depth", default="auto", choices=["auto", "off", "split", "split&shared"], help="depth-specific guides (study 16)")
ap.add_argument("--budget", type=int)
ap.add_argument("--out")
a = ap.parse_args()
cfg = Config(neural_allowed=a.neural, non_neural_ensemble=a.tt, depth_guides=a.depth)
if a.budget and a.what == "chain":
    cfg.budget = a.budget
s = System(cfg)
if a.what == "plan":
    n_ops = {"chain": 24, "deepcoder": 38, "manyops": a.K}[a.domain]
    print(s.plan(Situation(a.domain, has_training_data=not a.no_data, unseen_ops=a.K // 5 if a.domain == "manyops" and not a.warm else 0,
                           n_ops=n_ops)).explain())
    raise SystemExit
if a.what == "chain":
    res = s.self_improve(pool_seed=a.pool, has_training_data=not a.no_data)
elif a.what == "deepcoder":
    res = s.solve_deepcoder(a.seed, budget=a.budget or 10000, has_training_data=not a.no_data)
else:
    res = s.solve_manyops(a.seed, a.K, cold=not a.warm, budget=a.budget or 1000, has_training_data=not a.no_data)
if a.out:
    json.dump(res, open(a.out, "w"))
