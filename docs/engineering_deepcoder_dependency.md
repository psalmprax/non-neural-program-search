# ENG-02/03/07 — installed native repair and DeepCoder study separation

14 December 2026. Baseline PR #41 head 807fcb1a151baca519cd62ab7157e6fc4964f3e7.
Engineering characterization run [49210715018](https://github.com/psalmprax/non-neural-program-search/actions/runs/49210715018),
job 151389536893, checkout merge revision 184430643d44414ff1b18e5e5be0fa6376798d5e.
Downloaded artifact 16717010194; locally recomputed SHA-256
564a2487c50f3a0616e9b968674f3dfb594d20bc532fcaaac781ad49b00d3534.

## Verified baseline

- Wheel and sdist build and wheel install passed. Both archives now contain
  all nine native files. Installed xe Engine(voc_bv) initialization passed;
  sx and cmx compilation/library load passed. nnps, scientia_x, umsd and
  qphase_n imports passed. Thus the original missing-xe.c defect is repaired
  in this bounded actual installation check.
- voc_dc failed with ModuleNotFoundError: No module named 'run24'.
  The previous informational workflow succeeded despite this smoke failure.
- 737 Python files, 6262 functions, zero parse errors, 91 function spans
  over 100 lines, 312 local decision counts over 20 and 197/2091 fully
  annotated public candidates. Classification and metrics retain the
  earlier definitions; not an authoritative public API inventory.
- Engineering #2, APEDP bridge #16, discovery #96, Lean #254, QPhase #542
  and geometry #209 passed. Core #674 was still running during preparation.

## Candidate repair and compatibility

Extract only Study 24 interpreter switching and sampling into packaged
deepcoder_benchmark.py, avoiding import of the historical study runners
from voc_dc. Keep shared SPECS, RANGES, bench/unbench/sample_inputs and
the original-state capture; run24 retains read access to BENCH/_ORIG and
delegates to the shared state owner. Do not copy the full run24/20/23
study chain into the wheel. The historic interpreter mutates global
DeepCoder state, including CAP and TAKE/DROP; this change intentionally
preserves that behavior and is not a concurrency repair. Direct
assignment to run24.BENCH or _ORIG is not a supported compatibility
contract; attribute reads and existing functions are preserved. No C
code or search ordering changed.

Added regression tests for isolated vocabulary import, boundary behavior,
repeated benchmark switch/restoration and 2000 deterministic draws
including final RNG-state parity; additional full-checkout test covers
both import orders and shared study state. Local rerun: two tests passed
in 2.24 s using the copied relevant DeepCoder interpreter definitions
(not the complete upstream module); full study import test deselected.
Seven engineering-tool tests passed in 2.397 s, including fail-closed
required smoke statuses. Full-checkout tests and real installed native
DeepCoder boundary checks remain pending at candidate creation.

Expanded installed smoke to construct xe.Engine(voc_dc), check negative
slices, strict ACCESS and cap boundaries in Python and C. Add
--require-smokes to make engineering CI fail if any required build,
installation or eight smokes fails or is absent; still upload evidence
on failure. This is a bounded installed smoke gate, not full release
validation. Actual sdist-to-wheel NNPS round trip, other supported
adapters, optional dependencies, portability, native thread safety,
public API and omitted import review remain open; no license change.

## Next

Collect the new exact-head CI and artifacts before proceeding. Inspect
remaining packaged-to-omitted edges (prior 16 static candidates; one
historical dependency replaced here, do not claim all are resolved).
Characterize persistent_fused.advance and other high-risk functions
before refactoring. ENG-01/02/03/07/08 remain open, as do UNI-01 and
RME1-06; no scientific or deployment gate closed by this repair.
