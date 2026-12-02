"""Study 30, after the test (no pass mark): which searches a cap stopped, what the scorer did on them, the fits that
are wrong on the test examples, and whether SyGuS's test examples differ from its training examples.
python3 diag30.py -> results/diag30.json"""
import collections
import json
import os

import bustle
import run30

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main():
    out = {}
    for s in ("bustle", "sygus"):
        tasks = run30.load_set(s)
        same = sum(1 for t in tasks if sorted(map(repr, zip(map(tuple, t["train_in"]), t["train_out"])))
                   == sorted(map(repr, zip(map(tuple, t["test_in"]), t["test_out"]))))
        P = {x["name"]: x for x in json.load(open(f"{RES}/results30_{s}_plain_1.json"))["rows"]}
        S = [{x["name"]: x for x in json.load(open(f"{RES}/results30_{s}_scored_{k}.json"))["rows"]} for k in (1, 2, 3)]
        caps = {"plain": dict(collections.Counter(str(x.get("value_cap_hit")) for x in P.values())),
                "scored": dict(collections.Counter(str(R[n].get("value_cap_hit")) for R in S for n in R))}
        capped = sorted((n for n, x in P.items() if x.get("value_cap_hit")), key=lambda n: P[n]["cpu_end"])
        out[s] = {
            "tasks whose test examples are exactly their training examples": same,
            "searches stopped by a cap (None: not stopped)": caps,
            "plain searches stopped by the memory or value cap": [
                {"task": n, "plain stopped at CPU s": round(P[n]["cpu_end"], 1),
                 "scorer runs that solved it, CPU s": [round(R[n]["cpu"], 1) if R[n]["found"] else None for R in S]} for n in capped],
            "solved by plain, missed by a scorer run": [
                {"task": n, "plain CPU s": round(P[n]["cpu"], 2), "scorer runs": [R[n]["found"] for R in S],
                 "scorer caps": [R[n].get("value_cap_hit") for R in S]} for n, x in P.items() if x["found"] and not all(R[n]["found"] for R in S)],
            "fits wrong on the test examples": {
                "plain": [{"task": n, "program": P[n]["program"]} for n, x in P.items() if x["found"] and not x["right"]],
                "scored": [{"task": n, "runs wrong": sum(1 for R in S if R[n]["found"] and not R[n]["right"]), "program (run 1)": S[0][n]["program"],
                            "plain": "right" if P[n]["right"] else ("wrong" if P[n]["found"] else "not solved"), "plain program": P[n]["program"]}
                           for n in P if any(R[n]["found"] and not R[n]["right"] for R in S)]},
        }
    json.dump(out, open(f"{RES}/diag30.json", "w"), indent=1)
    for s, d in out.items():
        print(s, d["tasks whose test examples are exactly their training examples"], d["searches stopped by a cap (None: not stopped)"],
              len(d["fits wrong on the test examples"]["plain"]), len(d["fits wrong on the test examples"]["scored"]))


if __name__ == "__main__":
    main()
