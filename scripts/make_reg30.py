"""Builds docs/prereg_study30.json: settings, tests, forecasts and hashes, before any benchmark task is opened."""
import hashlib
import json
import os

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
CACHE = os.environ.get("NNPS_CACHE20", "/home/claude/data/cache20")
BENCH = os.environ.get("NNPS_BENCH30", "/home/claude/google-research/crossbeam/crossbeam/data")


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


T = [
    {"id": "P1", "primary": True, "set": "bustle", "what": "solved", "budget": 30.0, "forecast": "scored ahead",
     "development": "solved at 30 s (the development runs stopped at 10 s): +20.0 points, 95% interval +8.3 to +31.7, 60 tasks"},
    {"id": "P2", "primary": True, "set": "sygus", "what": "solved", "budget": 30.0, "forecast": "scored ahead", "development": "as P1"},
    {"id": "P3", "primary": True, "set": "bustle", "what": "right", "budget": 30.0, "forecast": "inconclusive",
     "development": "right at 30 s: +11.7 points, 95% interval 0.0 to +23.3"},
    {"id": "P4", "primary": True, "set": "sygus", "what": "right", "budget": 30.0, "forecast": "inconclusive", "development": "as P3"},
    {"id": "S1", "primary": False, "set": "bustle", "what": "solved", "budget": 1.0, "forecast": "scored ahead",
     "development": "solved at 1 s: +36.7 points, 95% interval +21.7 to +51.7"},
    {"id": "S2", "primary": False, "set": "sygus", "what": "solved", "budget": 1.0, "forecast": "scored ahead", "development": "as S1"},
    {"id": "S3", "primary": False, "set": "bustle", "what": "right", "budget": 3.0, "forecast": "inconclusive",
     "development": "right at 3 s: +10.0 points, 95% interval -1.7 to +21.7"},
    {"id": "S4", "primary": False, "set": "sygus", "what": "right", "budget": 3.0, "forecast": "inconclusive", "development": "as S3"},
]
files = ["src/sx.c", "src/sx.py", "src/bustle.py", "src/run30.py", "src/analyze_study30.py", "src/test_sx.py",
         "scripts/run_study30.sh", "scripts/train_study30.sh", "scripts/make_reg30.py", "docs/prereg_study30.md"]
reg = {
    "study": 30, "registered": "2026-12-02",
    "benchmark files (not opened before registration; only their key names were printed)": {
        "bustle": {"path": "crossbeam/data/new/new_benchmarks.json", "sha256": sha(f"{BENCH}/new/new_benchmarks.json")},
        "sygus": {"path": "crossbeam/data/sygus/sygus_benchmarks.json", "sha256": sha(f"{BENCH}/sygus/sygus_benchmarks.json")},
        "source": "github.com/google-research/crossbeam, commit c43cb52, Apache-2.0"},
    "training_seeds": [32, 33, 34],
    "settings": {"wpen": 1.0, "zref": -3.0, "pmax": 8, "t_max": 30.0, "maxb": 64, "max_values": 20000000,
                 "n_tasks": 6000, "nex_train": 4, "enum_exec": 300000, "wmin": 3, "wmax": 9, "cap": 600, "capneg": 200, "stride": 37,
                 "trace_exec": 300000, "n_trees": 64, "leaves": 16, "depth": 4},
    "arms": {"plain": "CrossBeam's baseline enumeration order on BUSTLE's 22 operations and constants; one run (its order is fixed)",
             "scored": "the same, with a new value placed at weight + min(8, round(-3 - z)) when positive, z from 64 boosted trees on 53 features; "
                       "three runs, scorers trained on synthetic tasks with seeds 32, 33, 34"},
    "measures": {"solved": "a program that fits every training example within the budget, confirmed in Python",
                 "right": "solved, and the program (run without the small-value filter, which is a device of the search) gives the expected "
                          "output on every test example; only tasks with test examples count",
                 "per task": "the scorer's mean over its three runs; the plain search's one run"},
    "rules": ["a program the C search returns that does not fit in Python counts as not solved, and is reported",
              "a task with an output that is not a string, an input that is not a string, no training examples, or a character beyond U+FFFF is skipped and reported",
              "a test on fewer than 10 tasks is not run",
              "a search that reaches 20 million stored values stops; it is reported",
              "every timed run is alone on the machine"],
    "budgets": [0.1, 0.31, 1.0, 3.0, 10.0, 30.0],
    "statistics": "paired bootstrap over tasks, 10,000 resamples, 95% interval and two-sided p; P1-P4 by Holm's correction over the four at 0.05; "
                  "S1-S4 by their interval; an exact McNemar test (scorer run 1 against plain) beside each",
    "tests": T,
    "development": {"tasks": "60 random programs of weight 8-14 on generated inputs that the plain search does not solve in 0.5 s (seed 400100)",
                    "zref choice": "most right at 1 s plus at 10 s: -3 (69), -1 (68), -2 (66)",
                    "results file": "results/analysis30_dev.json"},
    "scorers_sha256": {s: sha(f"{CACHE}/scorer30_{s}.txt") for s in (32, 33, 34)},
    "code_sha256": {f: sha(os.path.join(ROOT, f)) for f in files},
}
json.dump(reg, open(os.path.join(ROOT, "docs", "prereg_study30.json"), "w"), indent=1)
print(len(T), "tests;", reg["benchmark files (not opened before registration; only their key names were printed)"]["bustle"]["sha256"][:12])
