"""Why does the popcount kernel stop at 13 lines here?  Instrument verify_equiv to log every Z3 call."""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import sys, time
sys.path.insert(0, SRC)
import egraph_superopt as EG, peephole_superopt as PS, superopt, voc_b64 as V

log = []
orig = EG.verify_equiv
def spy(a, b, nin, require_z3=True, z3_ms=15000, n_rand=10000, seed=0):
    t = time.perf_counter()
    r = orig(a, b, nin, require_z3=require_z3, z3_ms=z3_ms, n_rand=n_rand, seed=seed)
    log.append((len(a), len(b), r["method"], r["equiv"], r["proved"], round(time.perf_counter() - t, 2)))
    return r
EG.verify_equiv = spy; PS.verify_equiv = spy

opt = PS.PeepholeSuperopt(partner=True)
for tpw in (0.6, 1.0, 3.0):
    log.clear()
    t0 = time.perf_counter()
    r = opt.optimize(PS.naive_h2_popcount(), nin=1, max_win=5, time_per_window=tpw, max_passes=4, seed=0, require_z3=True)
    print(f"time_per_window={tpw}: {r['orig_lines']} -> {r['opt_lines']} proved={r['proved']} method={r['verification_method']} in {time.perf_counter()-t0:.1f}s")
    print("  rewrites:", [(w['window'], w['before'], w['after'], w['method'], w['proved']) for w in r['rewrites']])
    print("  verify calls (len a, len b, method, equiv, proved, seconds):")
    for l in log: print("   ", l)
