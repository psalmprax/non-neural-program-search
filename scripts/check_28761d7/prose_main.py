"""Run the commit's own PROSE validation script unchanged, and note which held-out rows its click arms ask about
(row numbers under a hash of the task; no task text is written anywhere)."""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import hashlib, json, os, sys
sys.path.insert(0, SRC)
import slm_hybrid as SH
import validate_prose31 as VP

SIDE = WORK + "/prose_queried.json"
rec = json.load(open(SIDE)) if os.path.exists(SIDE) else {}
orig = SH.active_disambiguate

def spy(fits, train_in, train_out, unlabeled, query_fn, view_specs=None, max_clicks=2):
    ch, meta = orig(fits, train_in, train_out, unlabeled, query_fn, view_specs=view_specs, max_clicks=max_clicks)
    key = hashlib.sha256(json.dumps([train_in, train_out]).encode()).hexdigest()
    rec.setdefault(key, {})[str(max_clicks)] = list(meta["queried_rows"])
    json.dump(rec, open(SIDE + ".tmp", "w")); os.replace(SIDE + ".tmp", SIDE)
    return ch, meta

SH.active_disambiguate = spy
sys.argv = ["validate_prose31.py", "--dataset", "prose", "--only-heldout", "--top-k", "8", "--time-limit", "10.0", "--resume",
            "--out", WORK + "/validate_prose31_prose.json"]
VP.main()
