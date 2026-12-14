# ENG-02/03/07/08 — archival boundary and actual source-distribution gate

14 December 2026. Dependent candidate based on acd9a901 (status document
and native-cache implementation). Actual PR #41 head at start c2b96130;
engineering #4 verified both builds and all eleven installed smokes.
Native-cache candidate not yet promoted; all required predecessor CI
must pass before this additional change is promoted. Do not fast-forward
over its separate validation.

## Archival reproduction boundary

nnps.regress is a historical research driver, not a standalone installed
application. Its results are checkout-relative; run18 imports research
utilities and creates a cache directory as an import side effect.
Shipping the driver and datasets blindly would misrepresent support.

Add nnps/_archive.py and use preflight from main and direct seq_checks.
Require the source layout and selected reference files, reject empty or
unknown task requests, fail explicitly with ArchiveUnavailable and CLI
exit 2 for unavailable archive. Preserve historical result comparisons,
the write=True path in a source checkout, and the optional cached
validation semantics. Check A/B cache files before importing run18, do
not mutate sys.path, check that the cached-study driver resolves to the
checkout; report missing caches as SKIPPED. The historical static import
edge remains intentional and conditional; do not claim zero omitted
static dependencies. This is a layout/availability check, not a
cryptographic archive authentication or data provenance check. Full
historical study parity, optional caches and data licensing are still
unverified by this increment. The historical driver is not added to the
wheel. New installed smoke checks refusal without source archive and no
run18 import.

## Source-distribution gate

Extend probe_package.py with --from-sdist, which rebuilds a wheel from
the newly generated archive using pip wheel --no-deps --no-cache-dir
(default isolated backend). Require exactly one derived wheel, retain
its members, install it (not the directly built wheel) into a new
temporary venv and use a separate native cache. Require round-trip
success, source marker and all 15 smokes, preserving prior checks.
CI invokes the direct and sdist modes separately and uploads both reports.
This is a functional gate, not reproducible-build certification,
all-adapter validation or release approval. The sdist test step also
runs after a previous failure to preserve diagnostic evidence; no green
claim follows when one step fails. Probe schema is now 2, prior top-level
builds/install/smokes retained. Both use core-tests extras; base-only
and optional-extra matrix remain open.

## Actual local tests

In /mnt/data/eng_sdist, python -m unittest discover -s tests -v:
20 tests passed in 12.203 seconds (Python 3.13.5). Eleven tooling tests,
three archive preflight tests, five real GCC tests, one real packaging
fixture. The fixture uses the actual wheel_from_sdist helper with
build isolation disabled and local installed setuptools/wheel, no index;
builds and installs an archive-derived wheel containing all 12 dummy
native inputs. The full NNPS archive, actual installed regress refusal
and full historical driver execution have not been tested locally.
An initial patch-generation syntax error was corrected before the final
passing run. Exact hashes of five locally tested source/test files
must match the committed blobs. No mathematical algorithm changed.

## Remaining work

Finish current PR, validate native-cache candidate and then this
candidate in order. Review two full installation reports, actual
dependency graph, missing/skipped historical data, adapter optional
extras, non-root and platform/native ownership validation. ENG-01–09
remain open; start high-risk function characterization only in bounded
increments without weakening existing checks. UNI-01/RME1-06 and all
scientific, governance and owner sequencing gates remain open or gated.
