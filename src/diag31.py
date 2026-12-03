"""Study 31, after the test (no pass mark): outcome of the new engine at 10 s by feature label, and how split
programs fared. python3 diag31.py -> results/diag31.json"""
import collections
import json
import os

import prose31
from explore31 import answer_at

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main():
    T = {t["name"]: t for t in prose31.load()}
    E = {r["name"]: r for r in json.load(open(f"{RES}/study31/etl_prose.json"))["rows"]}
    out = {"outcome": collections.Counter(), "by feature": collections.defaultdict(collections.Counter), "split programs": collections.Counter()}
    for n, t in T.items():
        if not t["test_out"]:
            continue
        a = answer_at(E[n], 10)
        st = "right" if a and a["right"] else ("fits training, wrong on held-out" if a else "no fit")
        out["outcome"][st] += 1
        for f in t["features"] or ["(none)"]:
            out["by feature"][f][st] += 1
        if a and E[n].get("pieces"):
            out["split programs"]["right" if a["right"] else "wrong"] += 1
    json.dump(out, open(f"{RES}/diag31.json", "w"), indent=1)
    print(json.dumps(out, indent=1)[:600])


if __name__ == "__main__":
    main()
