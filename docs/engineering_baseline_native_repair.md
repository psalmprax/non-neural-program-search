# ENG-01/02 — measured baseline and native packaging repair candidate

Baseline PR head ddd0fc7d2d3df4261766df2ff7261fc37660d42c; CI run
[49208531709](https://github.com/psalmprax/non-neural-program-search/actions/runs/49208531709),
job 151382522997, checked-out merge revision e2363b32abad5cc5b8a0160f07193203e33ebb1e.
Retrieved artifact 16715706272, SHA-256 verified locally:
253ed84963eb5fb2f2c9e8660df9c36a07dd4cb0eb818cae9b89bf43bbb01506.
Both reports identify the same revision. All seven PR workflows passed;
this includes an informational engineering workflow, not successful native
packaging. Six audit tests passed in CI (0.092 s).

## Measured static inventory

| Metric | Baseline |
|---|---:|
| Parsed Python files (src/scripts/tests) | 736 |
| Parse errors | 0 |
| Library-candidate / study-candidate / test files | 363 / 155 / 218 |
| Functions | 6260 |
| Function spans over 100 lines | 91 |
| Local AST decision counts over 20 | 312 |
| Public-candidate functions | 2091 |
| Fully annotated public candidates (literal parameters plus return) | 197 (9.42%) |
| Static local dependency edges | 1635 |
| Candidate library-to-study/test import occurrences | 36 |
| Module name collisions | 0 |
| Native C/header files | 15 |

Definitions are those in [engineering characterization](engineering_characterization.md);
these are not the earlier review's cyclomatic-complexity or annotation
metrics. Filenames are heuristic. In particular explore*, audit*, bench*,
diag* and several development scripts were classified as library candidates.
Do not interpret all 36 edges as production violations.

Top two functions: scientia_x/persistent_fused.py:41 advance (170 lines,
134 decisions, no parameter/return annotations) and continuation.py:43
advance (144 lines, 134 decisions). The next are qec_x_advanced.py:579
decode_css_bp_osd (200 lines, 87 decisions), qec_x_temporal.py:1009
decode_temporal_detector_bp_osd (174 lines, 83 decisions), and
scientia_x/reasoning_graph.py:222 audit (124 lines, 83 decisions).

A local NetworkX strongly connected component calculation on the
artifact's static edges found four nontrivial components, each two files:
scientia_x/api.py + rdte.py; computational_dag.py + reasoning_graph.py;
continuation.py + retention_plan.py; umsd/constraint_preservation.py +
polyhedral_equivalence.py. Static cycles do not establish eager import
failure; inspect lazy imports and contracts before restructuring.

Comparing the setuptools package/module list to static local edges
revealed 16 edges from packaged Python files to omitted local modules
(230 packaged files under the inventory's classification):

- deepcoder.py -> featsynth.py
- nnps/chain.py -> dsl.py, featsynth.py, manylearn.py, manyops.py, seqmodels.py
- nnps/domains.py -> distsearch.py, genrel.py, manylearn.py, manyops.py
- nnps/regress.py -> run18.py
- nnps/sequence.py -> ctxmix.py, gru_char.py, tokctx.py
- nnps/strings.py -> views.py
- voc_dc.py -> run24.py

These are static candidates, not 16 independently confirmed runtime failures.
voc_dc's eager import of run24 is confirmed in source; others include
conditional, optional and historical reproduction paths. Do not copy all
study code or silently remove public entry points. Audit reachability,
transitive imports, optional dependency policy and data resources before
repairing these separately.

## Actual packaging baseline

Both wheel and sdist builds passed; clean wheel install passed;
nnps, scientia_x, umsd and qphase_n imports passed. xe native engine
initialization failed with FileNotFoundError for installed xe.c.
Neither archive contained any of the native C sources or headers.
The traceback is from the isolated installed wheel, not an editable
checkout. This is the first confirmed defect.

## Narrow candidate repair

Keep first-use compiler behavior, native ABI, source layout and cache
unchanged. Add a setuptools build_py hook in setup.py to copy an
explicit nine-file allowlist (xe.c, six dom_*.h, sx.c, cmx.c) next
to top-level Python modules in the wheel; MANIFEST.in includes those
same sources in sdist. Source inspection confirms xe.py, sx.py and
cmx.py expect these files. Do not ship unrelated historical native
sources blindly. Update the pyproject comment to retain the editable
recommendation until full install coverage is validated.

Expanded probe adds isolated sx/cmx native library load and voc_dc
import, and prints smoke failure logs. Add actual packaging fixture
test: with local Python 3.13/setuptools 82.0.1/wheel 0.46.3, build a
small source archive, extract it, build a wheel from extracted sources,
install into a separate target with no dependency downloads, check
all nine files adjacent to the installed module and their exact contents.
This fixture contains dummy native sources; it verifies the packaging
mechanism, not NNPS compilation. Seven local tests (six tooling controls
plus the real packaging fixture) passed in 7.800 s. Fresh full-repository
CI must confirm actual native repairs. Local full checkout remains blocked
by GitHub DNS. No scientific or production execution code changed.

## Remaining work

ENG-01/02 remain open: full baseline received, but public API classification,
dependency reachability, dynamic imports, native state inventory, broader
installed adapter/sdist round-trip and platform validation remain.
ENG-07 remains open until actual package installation and supported
adapters pass enforceable gates and license is resolved. No claim of
distribution readiness. Next inspect new CI logs, address omitted module
paths incrementally, then characterize persistent_fused.advance before
refactoring. UNI-01/RME1-06 and prior research gates remain unchanged.
