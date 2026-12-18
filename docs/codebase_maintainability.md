# NNPS / SCIENTIA-X / AXIOM-X² — maintainability remediation

Baseline: stage merge commit 2f50d8f0bc28d233ca5b55ec1adebcdc14f2536d
(PR #42, merged 14 December 2026). Scope: implementation and codebase only,
not documentation quality or scientific superiority.

## Review and verification

The owner supplied a review rating of 6.5/10: correctness 9, performance
and resource handling 7, structure and modularity 4, readability and
maintainability 5, packaging and build 5. Treat these as review judgments,
not independently reproduced numerical measurements.

Repository verification at the pinned stage commit:
- Six push-triggered CI workflows passed: core 668 (49196844546),
  UMSD Lean 248 (49196844470), scientific/QPhase 536 (49196844588),
  discovery 90 (49196844638), AXIOM-X 166 (49196844503), geometry 203
  (49196844531). Initial pull-request-filtered lookup returned no runs;
  the correct push-event query confirmed all six.
- 406 Python files directly under src/, including 187 test_*.py files
  and 219 other files by that filename convention. The review's count
  of 188 test files may use a different classification.
- 39 run*.py files directly under src/.
- src/xe.c contains 1522 physical lines (excluding trailing empty line).
- scientia_x/persistent_fused.py advance spans 170 lines from line 41
  through end of file; its signature has no annotations. Physical span
  includes blank/comment lines and is not cyclomatic complexity.
- pyproject.toml explicitly documents editable-only installation and
  first-use C compilation. It lists run28/run29/run30 as py-modules.
  Non-editable build/install and outside-checkout import not tested here.
- The review's 1793 passing tests, 13 exploratory scripts, 89 functions
  over 100 lines, 178 complex functions, about 137 decision points in
  advance, 25% annotation coverage, approximately 20 global-state blocks
  and 55,000 lines added were not independently recounted. Preserve as
  supplied review observations until a reproducible metric audit.

## Execution plan and proposed acceptance criteria

| ID | Priority | Work | Evidence required |
|---|---|---|---|
| ENG-01 | P0 | Baseline architecture and metric inventory | Reproducible, revision-pinned inventory of imports, study entry points, package data, public APIs, AST-based function size/complexity and annotation coverage; distinguish production, tests and exploratory code; document metric definitions |
| ENG-02 | P0 | Build/install characterization | Build wheel and sdist; record contents and failures; fresh environment outside checkout; smoke tests of package imports, C engine and supported adapters, compiler/tool requirements explicit |
| ENG-03 | P1 | Separate study scripts from library | Move only after import/call-site audit; preserve CLI and historical reproduction through compatibility wrappers where needed; no production dependence on tests or exploratory scripts; compare archived study results |
| ENG-04 | P1 | Refactor highest-risk functions | Begin with persistent_fused.advance; preserve transition/checkpoint/failure semantics, resource limits and cost accounting. Characterization tests before extraction; review roughly 20 largest/most complex functions, one coherent group per commit |
| ENG-05 | P1 | Public API typing | Inventory supported public entry points; annotate arguments and return values including state/certificate types; add targeted static checking; no blanket Any or silent public API changes. Track coverage against baseline; target all selected public APIs rather than an arbitrary repository-wide percentage |
| ENG-06 | P1 | C engine modularity | Inventory state ownership and domain interfaces; introduce explicit context/ownership and separate domain-specific code incrementally. Preserve ABI and exact search order, outcomes, tie-breaking, memory/resource behavior; repeat 360-search identity check plus time/file limits and sanitizers where supported |
| ENG-07 | P1 | Distribution-ready package | Wheel/sdist include necessary source or supported compiled artifacts and resources; reproducible documented build, clean install outside checkout, tests without source-tree imports, explicit optional-dependency skips; resolve license decision with owner before public distribution |
| ENG-08 | P1 | Regression and maintainability controls | Import-layer checks, test collection and skip-reason inventory, lint/type checks for new code, build smoke tests, mutation/negative controls and benchmark resource comparison; no weakening of existing verifier or silently removed tests |
| ENG-09 | P2 | Reassess codebase quality | Repeat same metric inventory and independent review after changes; compare old/new exact behavior, speed, memory, complexity and build reliability; do not promise a score |

## Sequencing and boundaries

Do not move 219 modules or rewrite xe.c in one change. Characterize first,
then make small reversible changes with compatibility contracts and CI.
Avoid duplicating existing package modules or changing archive schemas
silently. A successful refactor is not scientific evidence. Retain the
existing research acceptance gates; do not weaken mathematics to simplify
code. Integrate the already locally validated DAG candidate as a discrete
research increment, then prioritize ENG-01/02 before expanding RME state
and operator abstractions. RME1-06 remains open; use development inputs only.
The external governance and RDTE scientific validation gates remain open.
This document proposes acceptance criteria, not completed engineering work.

## Characterization tooling increment

See [ENG-01/02 tools and validation](engineering_characterization.md). Six local controls passed; actual full-checkout reports and packaging failures/successes still require review. No engineering gate closed by the new tools alone.

## Measured baseline and first package repair

See [actual engineering reports and native repair candidate](engineering_baseline_native_repair.md). The previous editable CI did not detect the missing installed C sources. Retain the baseline and compare exact-head results; ENG-01/02/07 remain open.

## Installed native repair and first study extraction

See [DeepCoder dependency repair](engineering_deepcoder_dependency.md). Actual installed native xe/sx/cmx checks passed; voc_dc dependency on run24 is addressed by a narrow candidate extraction. Required smoke gate now fails closed. Broader engineering gates remain open.

## Reusable helper dependency audit

See [verified DeepCoder repair and helper closure](engineering_helper_dependencies.md). All eight previous required installed checks passed; the candidate expands audited packaging and functional smokes. Broader engineering gates remain open.

## Native-cache ownership candidate

See [native cache and reusable helper closure](engineering_native_cache.md). This dependent candidate keeps compiler writes out of the installation prefix for three standalone C wrappers; full installed and historical validation remains gated.


### ENG-01/02 wheel payload parity

The bounded package audit maps wheel-root Python sources and wheel
`purelib`/`platlib` spread sources to their installed paths, rejecting
duplicate destinations. The installed-wheel probe also records the SHA-256
of each Python ZIP member; checkout and source-built wheels must agree on
the bytes at each common Python destination. A legacy receipt lacking
these hashes does not satisfy this check; regenerate both probes. This is
not whole-wheel reproducibility, native/data parity, or a dynamic
reachability result.

The same destination-and-payload check covers packaged `.c` and `.h`
compiler inputs used by the first-use native build. It checks matching
wheel contents, not compiled binaries or completeness if both builds omit
the same source. Existing installed native-module smokes remain separate.
