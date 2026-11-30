"""Command line: python3 -m nnps <chain|deepcoder|manyops|plan|seq> [options]

  python3 -m nnps plan chain                 show what the system would use, and why
  python3 -m nnps chain --pool 10            self-improvement loop on pool 10 of the chain language
  python3 -m nnps deepcoder --seed 3         DeepCoder-style language, seed 3
  python3 -m nnps manyops --seed 3 --K 200   200 operations, a fifth unseen in training
  python3 -m nnps seq --train DIR --test DIR learn the text files of one folder, predict those of another (study 18)
Options: --neural (allow the small neural net), --tt (trees & tensor train), --budget N, --out FILE
"""
import argparse, json

from . import Config, Situation, System

ap = argparse.ArgumentParser(prog="nnps")
ap.add_argument("what", choices=["chain", "deepcoder", "manyops", "plan", "seq"])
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
ap.add_argument("--train", help="seq: a text file or a folder of text files to learn from")
ap.add_argument("--test", help="seq: a text file or a folder of text files to predict")
ap.add_argument("--ext", default=".py", help="seq: file ending inside folders")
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
if a.what == "seq":
    if not (a.train and a.test):
        ap.error("seq needs --train and --test")
    import glob, os
    import numpy as np
    read = lambda p: [open(f, "rb").read() for f in (sorted(glob.glob(os.path.join(p, "**", "*" + a.ext), recursive=True)) if os.path.isdir(p) else [p])]
    tr, te = [b for b in read(a.train) if b], [b for b in read(a.test) if b]
    model = s.sequence_model("text").fit(tr)
    bits = model.bits(te)
    n = sum(map(len, te))
    res = {"train_bytes": sum(map(len, tr)), "test_bytes": n, "bits_per_character": float(bits.sum() / n),
           "right_character_given_90_percent": float((bits[bits > 0] < -np.log2(0.9)).mean())}
    print(res)
elif a.what == "chain":
    res = s.self_improve(pool_seed=a.pool, has_training_data=not a.no_data)
elif a.what == "deepcoder":
    res = s.solve_deepcoder(a.seed, budget=a.budget or 10000, has_training_data=not a.no_data)
else:
    res = s.solve_manyops(a.seed, a.K, cold=not a.warm, budget=a.budget or 1000, has_training_data=not a.no_data)
if a.out:
    json.dump(res, open(a.out, "w"))
