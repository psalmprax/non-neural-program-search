# RESIDUAL-ABLATION-010 — resumable canonical catalogs and prepared search

Development continuation of 009. No changes to production search defaults, stage, or scientific verdicts.

## Limitation addressed

009 can censor a strategy below an incumbent cost, but interrupted searches may discard their lower mathematical layers. The new optional resumable catalog separates target-independent canonical grammar construction from target-dependent observation search. A checkpoint records the ordered minimal polynomial representatives, AST-size layer, exact next-candidate ordinal and cumulative charged enumeration attempts. The ordinal determines a partition, operation and pair of child representatives; continuation starts at that ordinal, not at the start of the grammar. Each successful advance transaction commits a bounded JSON snapshot in SQLite; an exception rolls back to the last committed checkpoint. Work performed inside an uncommitted transaction may be lost, so this is not a zero-loss guarantee for arbitrary crashes.

The grammar is the existing one/two-variable exact integer-constant +,-,* grammar with odd AST ceilings 1–11, and normal forms match the existing complete engine. The checkpoint binds the Python version, hashes of eight relevant source modules, grammar dimension and ceiling. Restoration checks a SHA-256 checksum, AST shape and size, canonical uniqueness, prior completed layer counts through size 9 and cursor accounting. It recomputes normal forms rather than accepting serialized normal forms. Snapshot size is limited to 16 MiB and each advance to 200000 attempts. SQLite serializes checkpoint operations via BEGIN IMMEDIATE. This assumes a trusted local store and engine: the checksum is not authentication, and validation is not an independent proof that an attacker-supplied catalog enumerated every candidate. A single database holds one grammar configuration. A different ceiling or engine fingerprint requires a different checkpoint or rebuild.

## Reuse and accounting

A complete catalog at the requested ceiling can be queried on new observation grids or targets by evaluating each distinct polynomial once. A smaller catalog at ceiling minus two supplies shared prepared layers to both forward final-layer scan and the existing certified batch global planner. Each observation-vector materialization costs one static unit; subsequent candidate combinations, index insertions, probes and planning actions use the existing counters. These unit types have different physical costs. Catalog build attempts, restored polynomial count and query cost breakdown are separately reported; restoration, hashing, serialization and SQLite I/O are not charged to the static search cap. No partial fit set is returned when a query hits its cap. Final-layer plans and indexes themselves are not yet resumable.

The first version restored and verified the checkpoint on every query. A validated CatalogSession now loads a complete immutable tuple-based snapshot once, then reuses it across related queries in one process. It does not silently reload a changing checkpoint. The caller must open a new session to see a new generation. Session construction cost is measured separately; it trades memory retention for fewer restores. The session does not persist target-specific vectors or final plans.

## Local validation

Nine pytest cases passed on the locally extracted source dependencies (9 passed in 30.45s). Four randomized-chunk resume cases (including 11 nodes) produced the same ordered catalog and cumulative attempts as uninterrupted builds; a completed advance spends zero new enumeration attempts. Three parametrized reuse tests cover three grids at each of sizes 3,7,9 (27 query-mode parity comparisons and 54 restricted-budget checks). Additional tests reject incomplete checkpoint use, wrong grammar, changed engine, corruption, simulated interrupted transaction and session mismatch. Session and one-off query results agree. Tests use exact normal-form set digests and observed-vector checks. The benchmark separately compares all three modes, both session and one-off, against three existing complete solvers over nine workloads (81 search/query calls); all complete compatible hypothesis sets agree. Dense, sparse, rational and out-of-grammar observations are included. No independent external scientific holdout is claimed.

Exact final local Git blobs: resumable_catalog.py 5798a8f14c3c697af360943a3d90de32b0d18c35; test_resumable_catalog.py 134cb5330b57266fa2c70dc4180515d093f25984; bench_resumable_catalog.py 80e33c53edf64fad6081e6bf010d3437646e39d5.

## Experimental results

Each depth uses three different observation grids with related polynomial targets. Catalog build is interrupted at fixed chunks (53, 500, remaining); resumed enumeration is charged exactly once per committed candidate. Each alternative includes its own initial build, where relevant. These are aggregate static work counters over three workloads; vector materialization and enumeration are not equivalent CPU units.

| Ceiling | Full catalog build | Distinct polynomials | Lower catalog build | Rebuild shared-global | Reuse lower + global | Full catalog query + build |
|---:|---:|---:|---:|---:|---:|---:|
|7|3845|555|505|6096|5422|5510|
|9|19665|3029|3845|23456|17431|28752|
|11|134861|17240|19665|128777|98534|186581|

The eleven-node full catalog contains 14211 minimal eleven-node polynomials, 17240 across all layers. Its JSON checkpoint body is 1704037 bytes; the nine-node lower catalog body is 242811 bytes (not full SQLite disk usage or process RSS). Across the three eleven-node workloads, prepared global search uses 23.5% fewer charged units including the initial lower build, compared with rebuilding shared-global. Full catalog materialization is less economical than prepared global over this sample. Dense eleven-node results contain one compatible polynomial for each of the three targets; sparse results retain 1479 and 299 distinct hypotheses; rational-grid results retain 105 and 3. No false uniqueness is inferred.

Single local in-process process-CPU measurements include initial catalog build and either three one-off restorations or one session opening. They exclude independent post-search signature scoring and are not matched isolated repetitions.

| Ceiling | Rebuild shared-global (ms) | One-off prepared global (ms) | Session prepared global (ms) |
|---:|---:|---:|---:|
|7|13.27|19.42|14.74|
|9|59.46|78.35|66.03|
|11|559.01|726.15|435.83|

The session addresses repeated restoration overhead on the tested eleven-node batch (about 22.0% lower measured search CPU including build than rebuilding). It does not demonstrate a CPU advantage at shallower depths. Timing is variable; no universal speedup, memory advantage, or physical resource optimality claim. Do not select by default.

## Remaining research gates

Checkpoint target-specific observation vectors, candidate cursors and partial index construction, then share them across censored strategy trials; currently only grammar enumeration is resumable. Integrate with 009 cost bounds, 008 persistent profile observations and 007 strategy selection; current entry points remain optional and separate. Improve incremental checkpointing and reduce validation/serialization costs, support compatible ceiling extension and measured byte-memory limits. Test abrupt process death and concurrent access under resource constraints rather than only simulated transaction errors. Add independent frozen workloads and repeated isolated CPU/wall/RSS comparisons. First-fit scheduling, dynamic eviction, parallel reasoning, calibrated correlated scientific noise, verified operation provenance, autonomous representation invention, APEDP-X boundary and OMLE-X 015 remain gated.

Reproduce: PYTHONPATH=src python scripts/bench_resumable_catalog.py and python -m pytest src/test_resumable_catalog.py -q. CI publishes resumable-catalog.json and checks deterministic build/query counters. Local tests used exact extracted engine modules, not the complete installed repository. Stage unchanged.
