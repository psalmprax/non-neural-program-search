"""Is the committed 12-line popcount provably equal to the 14-line original, given more time than the code's 15 s?"""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import sys, time
sys.path.insert(0, SRC)
import egraph_superopt as EG, peephole_superopt as PS
OP = EG.OP
p14 = PS.naive_h2_popcount()
names = "SHR1 AND55 SUB AND33 SHR2 AND33 ADD SHR4 ADD AND0F MUL01 SHR56".split()
args = [(0,), (1,), (0, 2), (3,), (3,), (5,), (4, 6), (7,), (7, 8), (9,), (10,), (11,)]
p12 = [(OP[n], a) for n, a in zip(names, args)]
import superopt, voc_b64 as V
for x in (0, 1, -1, 0x0102030405060708, 0x5555555555555555):
    assert superopt.run_prog(p12, (x,)) == bin(V.u(x)).count("1") == superopt.run_prog(p14, (x,))
for ms in (60000, 240000):
    t = time.perf_counter()
    r = EG.verify_equiv(p14, p12, 1, require_z3=True, z3_ms=ms)
    print(f"z3 limit {ms // 1000}s: method={r['method']} equiv={r['equiv']} proved={r['proved']} cex={r['cex']} in {time.perf_counter() - t:.1f}s", flush=True)
    if r["proved"]:
        break
