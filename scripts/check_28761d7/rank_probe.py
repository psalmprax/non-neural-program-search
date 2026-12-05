"""The failing ranker test (case 3): what does the ranker choose at different search budgets?"""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import sys
sys.path.insert(0, SRC)
import slm_hybrid as H
tr_in, tr_out = [["Christopher"], ["Elizabeth"], ["Alexander"]], ["Chr", "Eli", "Ale"]
unl = [["Victoria"], ["Benjamin"]]
for t in (0.05, 0.2, 0.5, 1.0, 2.0, 4.0):
    r, meta = H.synthesize_with_ast_ranker(tr_in, tr_out, unl, time_limit=t, top_k=8, use_views=False)
    outs = [r["run"](x) for x in unl]
    print(f"t={t:<4} cpu={r['cpu']:.2f} fits={meta['n_fits']} classes={meta['unique_behaviors']} -> {outs} {'OK ' if outs == ['Vic','Ben'] else 'WRONG'} | {r['text']}")
    if t == 2.0:
        print("   the pool at t=2.0, with the ranker's score for each:")
        for f in r["fits_found"]:
            o = H.eval_fit_rows(f, unl)
            print(f"     w={f['weight']:>2} score={H.flashfill_ast_score(f, tr_in, tr_out, unl):7.2f} {o} | {f['text']}")
