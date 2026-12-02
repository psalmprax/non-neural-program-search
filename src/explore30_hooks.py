"""After study 30 (exploratory, no pass mark): does searching on for a lighter fit after the scorer's fit (occam), and
If built from partial fits (unify), change how many programs are right? Development tasks (seed 100 scorer, 10 s) and,
post hoc, BUSTLE's 38 (seed 32 scorer, 30 s: compare with study 30's scorer run 1, which is the same search without
the hooks). The time of the second search counts in the budget.
python3 explore30_hooks.py -> results/explore30_hooks.json"""
import json
import os
import sys

import run30
from nnps.strings import synthesize_strings

RES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "results")


def main():
    out_f = os.path.join(RES, "explore30_hooks.json")
    out = json.load(open(out_f)) if os.path.exists(out_f) else {}
    for s, seed, T in (("dev", 100, 10.0), ("bustle", 32, 30.0)):
        for cfg, occam, unify in (("occam", True, False), ("occam+unify", True, True)):
            key = f"{s} {cfg}"
            if key in out:
                continue
            rows = []
            for i, t in enumerate(run30.load_set(s)):
                ex = list(zip(t["train_in"], t["train_out"]))
                r = synthesize_strings(ex, time_limit=T, scorer=f"{run30.CACHE}/scorer30_{seed}.txt", occam=occam, unify=unify)
                row = {"name": t.get("name", str(i)), "found": r is not None}
                if r:
                    row.update({"cpu": round(r["cpu"], 3), "weight": r["weight"], "how": r["how"], "program": r["text"],
                                "right": all(run30.ev(r["tree"], row_, filt=False) == o for row_, o in zip(t["test_in"], t["test_out"])),
                                "fits found": [(f["how"], f["weight"]) for f in r["fits_found"]]})
                rows.append(row)
                print(key, row["name"], row.get("how"), row.get("right"), flush=True)
            out[key] = rows
            json.dump(out, open(out_f, "w"), indent=1)
    for k, rows in out.items():
        print(k, "solved", sum(r["found"] for r in rows), "right", sum(bool(r.get("right")) for r in rows), "of", len(rows))


if __name__ == "__main__":
    sys.exit(main())
