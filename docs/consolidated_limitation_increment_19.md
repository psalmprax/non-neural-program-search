# Increment 19 — reproducible acquisition profiling

Base d20f8c8bcba2c65c2f7dceb7d9c636a78b75caf4 is the verified PR #43 merge into stage; continuation branch scientia-x-todo-continuation starts at that exact tree. All six final PR workflows passed before merge. Stage push CI is separate.

The new profile closes a measurement-tooling gap under RME1-06. It compares pinned historical synthesis blobs against the current implementation with identical dependencies, exact input polynomials and independent auto-grid verification. It records full-limit work, selected arithmetic cost, repeated wall and process CPU timings without tracing, separately measured Python allocation peaks, and bounded-cap outcomes. The streaming-only revision must preserve the complete synthesis receipt, including work and abstention. Mutually solved pre/post-dedup full-limit receipts must match apart from total work. No universal speedup, RSS or independently frozen scientific benchmark is inferred. Negative and unresolved outcomes remain in the artifact.

Run from a clean repository with the two historical commits available:
```sh
git fetch --no-tags --depth=1 origin e4dc6bd353fa95112865795b716035c3732d76a6 66d335a7cfc758a136da6d9287e95a57b8f33dd7
PYTHONPATH=src python scripts/bench_rdte_acquisition.py
```

Discovery CI invokes the profile and uploads rdte-acquisition-profile.json. The script has not run in this session: git ls-remote in the local container failed DNS resolution. Exact-head CI and actual measurements remain outstanding; all 85 open acceptance items remain open. No new development branch.
