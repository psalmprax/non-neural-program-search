# ENG-01/02 — engineering characterization tools

Baseline: PR #41 candidate 57346a83, incorporating the previously validated
e282d0e3 implementation and unified architecture documentation. Scope:
characterization, not refactoring or a packaging release.

## Actual checks and limitations

- The GitHub connector confirmed all six previous-head workflows at e282d0e3
  succeeded and stage ancestry was current. No full checkout is available
  in this execution environment: direct git ls-remote failed DNS resolution.
  Consequently the full-repository AST inventory and actual package builds
  have not been executed locally.
- Source inspection of pyproject.toml and src/xe.py confirms the package is
  declared editable-only; native engine compilation reads xe.c and dom_*.h
  beside xe.py. Whether the current wheel/sdist includes the needed files
  and all transitive imports must be measured by the packaging probe, not
  inferred from a green editable-install CI run. No runtime or packaging
  changes made yet.
- Implemented scripts/audit_codebase.py and scripts/probe_package.py.
  Local validation: Python 3.13.5, python -m unittest discover -s tests -v
  in a directory containing these exact files: six tests passed in 2.171s.
  Tests include a real temporary Git repository, malformed Python, dirty
  worktree, relative imports, nested-function metrics, a real subprocess
  success/failure/timeout and a wheel-member fixture. Complete packaging
  success/blocked pathways were exercised with mocked build commands, NOT
  actual NNPS builds. Source blob hashes must match the tested files.

## Reproduction on a complete checkout

Use Python 3.12+ and a clean Git checkout. Run:

    python -m unittest discover -s tests -p test_engineering_audit.py -v
    python scripts/audit_codebase.py --root . --output engineering-inventory.json
    python -m pip install build==1.2.2.post1
    python scripts/probe_package.py --root . --output engineering-package-probe.json

The new Engineering characterization CI workflow runs these commands
and uploads both JSON files. The audit reports its checked-out revision
(which can be a PR merge commit rather than the PR head), dirty tracked
state, per-file metrics, static import edges and suspicious
library-to-test/study edges, collisions, top 20 function decision counts,
setuptools config and native sources. An incomplete parse or dirty tracked
state exits nonzero after writing the report.

Definitions: filename/path classes are heuristic; function span is the
physical def-to-end line range; the custom AST decision metric counts
local branches and excludes nested definitions (not McCabe complexity);
annotation coverage counts declared parameters and return annotation,
not type correctness. Static longest-module-prefix matching does not
resolve dynamic imports, conditional reachability or exact symbol
ownership. The tool does not identify authoritative public APIs, C
global-state ownership, Rust dependencies or all entry points. Review
candidate edges and public names manually before moving files. Python
versions can affect parsing. Tracked clean state is not a cryptographic
source audit.

The packaging probe builds wheel and sdist separately, lists archive
members, creates a fresh virtual environment outside the checkout,
installs the wheel with core-tests extras, then imports nnps, scientia_x,
umsd, qphase_n and xe with isolated Python (-I) and checks native Engine
ABI initialization for voc_bv using a fresh native cache. Every attempted
step records PASS/FAIL/TIMEOUT/ERROR or explicit BLOCKED installation.
The smoke check is intentionally narrow; a successful import is not a
full adapter regression test. Dependency resolution requires the configured
package index. Build frontend is pinned; dependencies/build environment
are not fully locked. No sdist-install round trip, hard process-tree
isolation, measured memory, cross-platform coverage, license change or
reproducible-build claim is made.

**Packaging characterization is informational, not a green release gate.**
The script returns zero after recording ordinary packaging failures so
the evidence remains available; this is not a package success claim.
Inspect JSON statuses and logs, not the workflow badge alone. Unexpected
script failures remain CI failures. ENG-01/02 stay open until real reports
are collected and reviewed; ENG-07 must enforce actual successful
non-editable install/build checks after repairs.

## Next actions

1. Inspect full-repository reports, classify import edges and public APIs,
   reproduce metrics at a pinned revision, review any parse/dirty failures.
2. Diagnose actual archive/build/install/import failures before moving files.
   Preserve existing editable source behavior and native ABI.
3. Proceed incrementally with ENG-03–08 and the existing shared
   UNI-01/TG-01/TGSC-01/ATG-01 inventories. RME1-06 remains open.
   No scientific, evidence-governance or promotion gate is closed here.

## Follow-up evidence

See [measured baseline and native packaging repair](engineering_baseline_native_repair.md) for verified CI artifacts, static inventory, confirmed native file failure and candidate repair. The expanded probe includes sx/cmx native load and voc_dc import. No distribution readiness claim.
