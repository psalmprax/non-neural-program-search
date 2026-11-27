"""Study 17, exploratory (after the pre-registered test R1): how F1 grows with the number of rules."""
import os, json
os.environ.setdefault("TN_MAXLEN", "7")
import numpy as np
import banksim as B
d = B.load(); y = d.fraud.values.astype(bool); per = d.period.values
TR, VA, TE = per == 0, per == 1, per == 2
P, names = B.predicates(d)
rules, checked = B.learn_rules(P[:, TR], y[TR], max_rules=10, budget=5000)
out = []
for k in range(1, 11):
    pred = B.apply_rules(P, rules[:k])
    f = lambda m: B.f1(int((pred & y & m).sum()), int((pred & ~y & m).sum()), int((~pred & y & m).sum()))
    out.append({"rules": k, "val_f1": f(VA), "test_f1": f(TE), "rule": " AND ".join(names[j] for j in rules[k - 1])})
    print(f"{k:2d} rules: validation F1 {f(VA):.3f}  test F1 {f(TE):.3f}   + IF {out[-1]['rule']}", flush=True)
json.dump(out, open("../results/results17_rules_explore.json", "w"), indent=1)
