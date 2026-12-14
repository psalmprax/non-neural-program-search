# GOV-09 — legacy native-thread isolation guard

## Evidence and defect

At 7d24c7b3 Discovery CI passed 655 tests, skipped one external APEDP test
and emitted 691 warnings, all from isolation.py:109 os.fork. The Python
threading.active_count guard does not see every native C thread. Forking
a multithreaded process and continuing Python in its child can deadlock
on inherited locks. The warnings are not evidence of an observed deadlock.

## Bounded mitigation

Immediately before the legacy fork, require /proc/self/task to enumerate
exactly the calling native thread and threading.active_count to be one.
Unavailable, malformed or multithreaded snapshots produce the existing
UNSUPPORTED status, without executing the callback. Keep the existing
Linux, SIGCHLD, timeout, memory, CPU, result-size and process cleanup
controls. Use no warning suppression. Discovery CI sets thread caps before
scientific libraries are imported; these are configuration, not proof.

The snapshot is not atomic with fork. The caller must prevent concurrent
native thread creation and use only trusted callbacks. Some previously
accepted multithreaded calls will now abstain. A full migration must not
silently replace closures with arbitrary pickle serialization, relax proof
obligations, expose protected evidence, or remove resource accounting.

## Local validation

Three unittest controls passed in 0.359s on Linux Python 3.13.5 with GCC:
real pthread invisible to the Python thread count, no fork during
rejection and successful callback after join; inaccessible or inconsistent
task inventory; existing Python thread. Tests load the actual isolation
module and guard without the package's numerical imports in a clean
Python subprocess. This is a controlled fixture, not a full checkout test.

## Remaining acceptance

- Inspect exact-head CI, especially discovery status changes, all skips
  and warnings, optional dependency/platform and legacy caller behavior.
- Design an explicit allowlisted structured operation protocol for fresh
  interpreter processes, bounded JSON transport and no arbitrary pickle.
  Preserve versioned semantics, timeout, CPU/address-space/output limits,
  reaping, accounting, protected evidence separation and independent replay.
- Migrate compatible built-in operations incrementally. Arbitrary local
  callback support is a distinct trusted legacy path; do not imply that
  all such callbacks are portable or that a task-count snapshot removes
  races. Add threaded/native-library, resource, crash and tamper controls.
- GOV-09/ENG-08 remain open, including OS filesystem/network/subprocess
  containment. No new scientific or mathematical acceptance.


## Regression and bounded structured-worker repair

Discovery at d03b5499 failed 21 tests and produced three fixture errors;
631 passed and one skipped. The stricter guard prevents an unsafe path but
breaks discovery when a native library has already created threads. Do not
revert the guard. The repair candidate runs eligible built-in proposal and
verification operations in a fresh interpreter after the legacy guard
returns UNSUPPORTED. Data-only JSON, fixed entry script and operation names,
no arbitrary function import, pickle, callbacks or holdout labels. Existing
in-memory polynomial templates are copied in insertion order; custom
libraries, registries, external oracle/policy/history/residual objects are
not silently serialized. Preserve parent grader and proof logic.

Request limit 16 MiB, existing output cap <=64 KiB, per-process CPU/address
space controls applied before numerical imports, deadline covers worker
startup/response, process-group kill and wait4 metrics. Worker import and
startup overhead must be measured; there is no speedup or total descendant
resource, hostile-code sandbox, remote deployment or race-free legacy-fork
claim. New CI controls cover real threaded data-only discovery/replay,
memory refusal, reserved-label separation and custom callback rejection.
Run existing legacy resource tests separately without changing assertions.
Full CI and workload parity pending; GOV-09 and ENG-08 remain open.


### Transport fixture evidence

Eight local controls passed with the exact production entry and transport
sources (Git blob hashes recorded in progress). The test dispatcher is a
small stub, not a scientific model. It confirms fresh child/session PID,
threaded-parent operation without Python fork, resource/error outcomes and
bounded result transport despite ordinary stdout logging. Added equivalent
engineering CI control. Built-in scientific proposal/verification parity
and actual workflow elapsed times are still unverified. A caller that
reaps other processes or passes inheritable sensitive descriptors needs a
separate ownership/containment contract; this worker is not an OS sandbox.


## Integrated regression recovery and scorecard evidence

At 8ad1cc3f all 657 tests in the separate legacy and main Discovery suites
passed, with one external APEDP skip and no fork warnings reported. The
following sparse/portfolio/paired gate passed. The subsequent combined
examples/blind replay/scorecard step exited 1 without diagnostics. The
scorecard was supplied only main-suite JUnit, although two required safety
controls are now in the separate legacy-suite JUnit. The repair accepts
repeatable --junit options, combines all evidence with failure/skip blocking
across reports and prints failing gate names. All prior thresholds retained.
The main test suite ran 193.42s versus the prior 69.07s at 7d24c7b3; this is
not a matched worker benchmark. Startup overhead, callback migration,
complete workflow validation and external containment remain open.


### Confirmed scorecard artifact and local evidence (14 December 2026)

Downloaded original Discovery artifact 16749244092 from run 49285275629.
The saved scorecard failed only Safety because the two required legacy
resource keys were absent from the single JUnit input, not because a safety
test or blind trial failed. Both cold and warm arms validated 9/10, gplearn
4/10, all 18 accepted SCIENTIA-X certificates replayed, and independent
synthetic split coverage was 91.6015625% (4096 rows). All other scorecard
gates passed. Original artifact retained unchanged.

Executed the revised report aggregation function locally on both actual
JUnit files: 658 records, 0 failures, 1 skip, no aggregate errors; all
mandatory keys present. Tested cross-report failed, error, skipped and
aggregate-error variants and rejection of empty lists, duplicate paths
and empty reports. This validates the aggregation logic on actual evidence,
not a rerun of the full workflow or an independent scientific benchmark.
The CLI and complete scorecard test suite still require exact-head CI.


### Matched historical timing analysis — 14 December 2026

Downloaded actual artifacts 16748688802 (7d24c7b3, run 49281454003) and
16749244092 (8ad1cc3f, run 49285275629). Matching full testcase identities
across the original report and the split successor reports gives 656 common
records, two new and zero removed. Sum of common testcase durations is
63.730s vs 187.083s (+123.353s). Three suites account for 88.04% of the net
increase: representation evolution +55.559s, VTX alternatives +43.027s,
self-improvement +10.016s; composition +6.686s. This is a historical
comparison, not a causal or controlled worker-startup measurement.

Added compare_discovery_junit.py; actual artifacts and five negative controls
passed locally. Expected Git blob 4f77d471994000db715c3506f58503ef44622b59.
Added matched worker benchmark on exact RDTE and numerical development-only
science tasks: same structured proposal/verification requests, alternate
legacy/fresh order, capture per-run wall/CPU/peak RSS, require exact receipt
agreement and independent development predictions/reference proof. The
legacy native-task guard remains enforced; if unavailable, explicitly report
no paired baseline. No performance threshold, pooling or weakening of
isolation. Full scientific benchmark has not yet been executed. Add the
profile artifact to Discovery CI and parser regression tests to engineering.
GOV-09 and ENG-08 remain open, no new mathematical acceptance gates closed.


### Matched worker baseline and targeted import-cost remediation — 14 December 2026

Exact head 756632e6 Discovery 49347808671 passed; 654 main + 9 legacy tests,
one external APEDP skip. Downloaded actual artifact 16786314497. All 40
matched worker requests succeeded (five per operation/arm); all receipt
digests matched within each of four operations. Median wall/CPU in us and
max peak RSS in KiB, legacy vs fresh:

| Request | Legacy wall | Fresh wall | Legacy CPU | Fresh CPU | Legacy RSS | Fresh RSS |
|---|---:|---:|---:|---:|---:|---:|
| RDTE propose | 5142 | 159956 | 4109 | 159043 | 25172 | 44432 |
| RDTE verify | 4668 | 154432 | 3568 | 153757 | 25424 | 44432 |
| Science propose | 56269 | 202644 | 55133 | 201800 | 40544 | 52016 |
| Science verify | 61280 | 203890 | 60327 | 203231 | 41616 | 52016 |

Additional median whole-request cost 142.61–154.814 ms, not isolated import
time. Engineering artifact 16785604970 inventory 758 files, 6365 functions,
zero parse errors; actual packaged sources 253, three static cycles and no
unreviewed omitted edges or wheel differences. Static top-level prefix
reachability from package init/API finds 52 local modules, with eager NumPy
imports in _scientific, _ranking and _composition. This is a static estimate,
not proof of dynamic reachability. Candidate defers NumPy in numerical
function bodies, and science.compose becomes a same-signature lazy delegate
(keeps the existing monkeypatch seam). No numerical algorithm changes,
worker pooling, resource-bound relaxation or evidence reuse. Add fresh
interpreter regression refusing numerical imports while real exact RDTE
proposal/verification runs, then enable imports and test numerical fitting.
The benchmark explicitly preloads NumPy in the legacy parent to match the
original environment. Exact-head test and benchmark are still unexecuted;
no speedup claimed. Prepared as child of 64b2a8a0, not a new branch or PR;
validate the retention refactor and predecessor first. Remaining work:
measure optimized fresh cost, numerical startup, callback migration,
containment and independent scientific evidence. GOV-09 and ENG-08 open.
