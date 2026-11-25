"""Blind-search baseline (with duplicate-state pruning) on the third study's list-language test sets."""
import paths  # results are read from and written to ../results
import json, sys
from dsl import make_dataset, MAXLEN
import lab
seed = int(sys.argv[1])
test = make_dataset(300, "uniform", 2000 + 10 * seed + 3)
P = lab.Proto("exec0")
res = [lab.lab_search(lab.Blind(), P, t, 1000)[0] for t in test]
json.dump({"cands": res, "ref_len": [len(t["prog"]) for t in test]}, open(f"results3_blind_L{MAXLEN}_{seed}.json", "w"))
print(f"blind L{MAXLEN} seed {seed}: {sum(c is not None for c in res)}/300")
