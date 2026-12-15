# Increment 19 — reproducible acquisition profiling

Base d20f8c8bcba2c65c2f7dceb7d9c636a78b75caf4 is the verified PR #43 merge into stage; continuation branch scientia-x-todo-continuation starts at that exact tree. All six final PR workflows passed before merge. Stage push CI is separate.

The new profile closes a measurement-tooling gap under RME1-06. It compares pinned historical synthesis blobs against the current implementation with identical dependencies, exact input polynomials and independent auto-grid verification. It records full-limit work, selected arithmetic cost, repeated wall and process CPU timings without tracing, separately measured Python allocation peaks, and bounded-cap outcomes. The streaming-only revision must preserve the complete synthesis receipt, including work and abstention. Mutually solved pre/post-dedup full-limit receipts must match apart from total work. No universal speedup, RSS or independently frozen scientific benchmark is inferred. Negative and unresolved outcomes remain in the artifact.

Run from a clean repository with the two historical commits available:
```sh
git fetch --no-tags --depth=1 origin e4dc6bd353fa95112865795b716035c3732d76a6 66d335a7cfc758a136da6d9287e95a57b8f33dd7
PYTHONPATH=src python scripts/bench_rdte_acquisition.py
```

## Hosted development evidence (2026-12-15)

[Discovery run 49472384315](https://github.com/psalmprax/non-neural-program-search/actions/runs/49472384315) passed on PR #44 head `39e5ebe3f71f7f6abca9345b9175d0034520a3b1`. Its checkout was GitHub's PR test merge `7193d64d97b0c1576d5b684b88f2700df55d3ccb` with stage `d20f8c8bcba2c65c2f7dceb7d9c636a78b75caf4`. Measurements come from `rdte-acquisition-profile.json` in the [discovery-validation artifact](https://github.com/psalmprax/non-neural-program-search/actions/runs/49472384315/artifacts/16847538413).

All 33 fixture/budget pairs agreed across all three arms on status and reported arithmetic costs. The harness also enforced full receipt equality for streaming-only comparisons and independent grid proof checks for solved cases. Only the 11 full-budget fixtures were timed, with three repeats. The table reports the median of per-fixture percentage changes, using the median measurement of each arm within each fixture; negative means lower.

| Baseline for current synthesis | Peak Python allocations | Wall time | Process CPU time |
| --- | ---: | ---: | ---: |
| Before deduplication | -8.36% | -15.63% | -15.62% |
| After deduplication, before streaming | -5.68% | -0.52% | -0.51% |

The streaming-only comparison reduced peak Python allocations on 10/11 fixtures and increased them on one. Its wall-time differences ranged from -0.85% to +2.66%; do not use this as a runtime speedup claim. Python allocation peaks are not process RSS; results are from constructed development fixtures only.

**Still open under RME1-06:** run representative, predeclared workloads alongside hard and null controls; isolate each measurement in a fresh process for RSS, and compare DAG cost directly with ordinary hash-consing/CSE and conventional factorization at matched proof and budget settings. Keep the 85 open acceptance items unchanged. No stage merge or new branch.
