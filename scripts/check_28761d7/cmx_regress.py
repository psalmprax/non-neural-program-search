"""Does the changed context mixer (cmx.c, format version 2) still give the published BankSim numbers?  Same steps as
src/cmx_banksim.py, nothing written to the repository.  argv: <src dir>"""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import json, sys
sys.path.insert(0, sys.argv[1])
import numpy as np, cmx
z = np.load(_os.path.join(_os.environ.get("NNPS_CACHE18", "/home/claude/data/cache18"), "B.npz"))
S, P, C = z["S"], z["period"], z["customer"]
keep = S >= 0; S, P, C = S[keep], P[keep], C[keep]
order = np.argsort(C, kind="stable"); S, P, C = S[order], P[order], C[order]
starts = np.flatnonzero(np.r_[True, C[1:] != C[:-1]]); ends = np.r_[starts[1:], len(C)]
m = cmx.CMX(nbits=6, hbits=20, lbits=8, limit_g=255, limit_l=60, lr=6)
ents = {}
for a, b in zip(starts, ends):
    seg = S[a:b][P[a:b] == 0]; e = m.entity()
    if len(seg): _, e = m.score(e, seg, mode=7)
    ents[int(C[a])] = e
bits = {1: [], 2: []}
for a, b in zip(starts, ends):
    e = ents[int(C[a])]
    for per in (1, 2):
        seg = S[a:b][P[a:b] == per]
        if len(seg):
            c, e = m.score(e, seg, mode=4); bits[per].append(c)
print(json.dumps({"validation": float(np.concatenate(bits[1]).mean()), "test": float(np.concatenate(bits[2]).mean()),
                  "entity bytes": m.esize, "model bytes": len(m.to_bytes()), "fingerprint": int(m.fingerprint())}))
