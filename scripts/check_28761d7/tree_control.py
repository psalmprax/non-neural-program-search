"""BankSim (study 17's protocol): is the new decision list better than a decision tree of the same size?
The commit compares it with a depth-3 tree only.  Same features, split and threshold rule as validate_banksim.py."""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, sys, warnings
sys.path.insert(0, SRC)
warnings.filterwarnings("ignore")
import numpy as np, pandas as pd
from sklearn.tree import DecisionTreeClassifier
import banksim as B, validate_banksim as VB

d = B.load()
y = d.fraud.values.astype(bool); per = d.period.values
TR, VA, TE = per == 0, per == 1, per == 2
fr = json.load(open(WORK + "/validate_banksim_fraud.json"))["fraud"]
lits = lambda lines: sum(l.count(" AND ") + 1 for l in lines)
print("study 17 rules:", len(fr["rules_study17"]["text"]), "rules,", lits(fr["rules_study17"]["text"]), "conditions, test F1", fr["metrics"]["rules_study17"]["f1"])
n_dl = lits(fr["decision_list"]["text"])
print("new decision list:", len(fr["decision_list"]["text"]), "rules,", n_dl, "conditions, test F1", fr["metrics"]["decision_list"]["f1"])
X0 = VB._tabular_df(d)
Xo = pd.get_dummies(X0, columns=["category", "merchant", "age", "gender"]).astype(float)
out = {"decision list": {"rules": len(fr["decision_list"]["text"]), "conditions": n_dl, "test_f1": fr["metrics"]["decision_list"]["f1"]}, "trees": []}
for kw in ({"max_depth": 3}, {"max_depth": 4}, {"max_depth": 5}, {"max_depth": 6}, {"max_leaf_nodes": 8}, {"max_leaf_nodes": 16},
           {"max_leaf_nodes": n_dl + 1}, {"max_leaf_nodes": 2 * n_dl}):
    t = DecisionTreeClassifier(random_state=0, **kw).fit(Xo[TR], y[TR])
    sc = t.predict_proba(Xo)[:, 1]
    thr = VB._best_threshold(sc[VA], y[VA])
    m = VB._metrics_of(sc >= thr, y, TE); mv = VB._metrics_of(sc >= thr, y, VA)
    row = {"tree": kw, "leaves": int(t.get_n_leaves()), "splits": int(t.get_n_leaves() - 1), "val_f1": mv["f1"], "test_p": m["precision"], "test_r": m["recall"], "test_f1": m["f1"]}
    out["trees"].append(row); print(row)
json.dump(out, open(WORK + "/tree_control.json", "w"), indent=1)
