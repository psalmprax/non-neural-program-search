"""The commit's superoptimizer benchmark, unchanged, on a machine that has Z3 (the committed file says z3_installed: false)."""
# Part of the check of commit 28761d7 (docs/check_28761d7.md). It ran against that commit; later commits change some of the
# interfaces it calls. Outputs: results/check_28761d7/ (set NNPS_CHECK_OUT to write elsewhere).
import os as _os
_HERE = _os.path.dirname(_os.path.abspath(__file__))
REPO = _os.path.normpath(_os.path.join(_HERE, "..", ".."))
SRC = _os.path.join(REPO, "src")
WORK = _os.environ.get("NNPS_CHECK_OUT", _os.path.join(REPO, "results", "check_28761d7"))
import sys, io, contextlib
sys.path.insert(0, SRC)
import peephole_superopt as PS
PS.HERE = WORK + "/x"            # main() writes to HERE/../results/peephole_superopt.json
with contextlib.redirect_stdout(io.StringIO()):
    PS.main()
