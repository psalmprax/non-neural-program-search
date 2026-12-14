# ENG-02/03/06/07/08 — standalone native cache and remaining reusable helpers

14 December 2026. Dependent candidate based on c2b961303c442acfc290c16e2b38a0d529982c29
(the previous reusable-helper packaging candidate). At preparation,
PR #41 head 6d0fa3ba had six of seven workflows green; Core #675
(49211903701) remained in progress. Do not bypass the predecessor's
eleven-smoke validation; this candidate is not yet a PR head.

## Problem and bounded repair

Source inspection identifies ctxmix.py, distsearch.py and genrel.py as
compiling libctxmix.so, libtreeval.so and librelkern.so beside their installed
Python files. A read-only installed prefix cannot be used as a build
directory. The previous mtime-only cache could also reuse a stale binary
after a content change with preserved mtime.

Introduce nnps_native_cache.build_shared for trusted standalone C
translation units with system headers only. Resolve GCC, obtain its
version/target and (for -march=native) selected target-option output,
hash these with platform, flags/link arguments and source bytes, and
publish a nonempty successfully compiled library via atomic replacement
in NNPS_BUILD/standalone-v1 or ~/.cache/nnps/standalone-v1. Build the exact
source snapshot in a private temporary directory on the same filesystem.
A failed compilation leaves no published output; concurrent cold builders
may duplicate work but do not expose partial output. Preserve existing
compiler/link flags, ABI bindings and mathematical C source. The three
wrappers now load from this cache, not their installation directory.

Cache scope: Linux/GCC-style .so builds, trusted compiler/source/cache
and environment. Not a sandbox, authenticated binary cache, hermetic
or reproducible build. The fingerprint does not cover every system
header, toolchain dependency, environment variable or linker state.
Compiler identity is cached per process by executable stat identity and
native-target choice. No cache eviction, single-flight locking, process-tree
isolation, corruption recovery, untrusted-input compilation, native
state isolation or Windows/macOS support claimed. GCC must be available
even for cache lookup. Existing private _SO paths are no longer used.
Other engine build paths (xe/sx/cmx) remain unchanged. The local permission
fixture ran as uid 0, so its chmod setting alone does not demonstrate
non-root permission enforcement; it verifies cache placement and that
the source directory is not modified.

## Remaining package closure

Add the existing ctxmix, tokctx, gru_char, distsearch and genrel Python
modules plus the shared helper; include ctxmix.c, treeval.c, relkern.c in
both wheel and sdist native allowlists (12 total). No neural default
change: gru_char's optional JAX training path is not exercised. These
three C sources use only system headers. The artifact 16717345925 from
engineering #3 at 6d0fa3ba was re-analyzed locally: 231 included tracked
Python files and 15 omitted local edges. Applying c2b96130's ten-helper
list predicts 241 files and six edges. Applying these five further
existing modules predicts 246 files and one remaining edge
(nnps/regress.py -> run18.py), before counting the new cache module.
These are static predictions on the previous graph, not measurements
of either candidate. The historical regression driver and its data
dependencies must be handled explicitly rather than shipped blindly.
No existing historical script was removed or added here.

Expand required installed smokes from 11 to 14: actual bounded sequence
fit/score and normalized next distribution (plain and side-context
token models; next distribution only plain), distsearch native ABI
symbol availability, genrel native ABI symbol availability. All three
check that the loaded native libraries reside under NNPS_BUILD.
State guidance load checks are not complete numerical or search parity
tests. Preserve all predecessor checks. Add the cache tests to engineering
CI and extend the existing real packaging fixture to all 12 native files.

## Actual local evidence

Python 3.13.5, GCC 14.2.0. In /mnt/data/eng_native_cache, run
python -m unittest discover -s tests -v: 14 tests passed in 10.251 s:
eight engineering tooling tests, five actual GCC/cache tests (reuse and
content invalidation even with preserved mtime, flag/native-target
separation, concurrent cold processes, invalid C failure cleanup, missing
compiler), one actual fixture sdist -> wheel -> isolated target install.
Fixture native source is small dummy C; this does not execute the full
NNPS wrappers or validate the actual package. Source blob hashes for
the helper, tests, packaging files and probe must match local tests.
The smoke script is compiled and fail-closed checks are tested; the
three added full installed smokes are not yet executed. No new
mathematical algorithm, numerical parity claim, or closure of ENG gates.

## Next

First finish 6d0fa3ba CI; integrate and validate c2b96130 independently;
only then integrate this dependent candidate after reviewing its
predecessor results and stage drift. Test actual installed sequence
and state guidance, inspect updated graph and address historical run18
boundary, full NNPS sdist install and optional dependencies. Preserve
ENG-01/02/03/06/07/08, UNI-01, RME1-06 and all scientific/governance
gates. Do not equate packaging success with distribution readiness.
