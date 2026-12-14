# Parallel research increment 02 — 2026-12-14

Base: `0d879dd251c8929a44f92fd180d54440cfe9f556`, PR #43.
Development candidates only; existing independent acceptance and protected-data gates remain unchanged.

## GOV-09 controlled setup failure

The structured transport allowed an OSError from temporary-file creation, opening devnull, or socketpair creation to escape the worker-error contract. The first new regression failed against the exact published transport (EMFILE). Use an ExitStack to close partially acquired file resources, translate pre-spawn OSError to WORKER_ERROR and reject already-expired deadlines before allocating resources. Four controls exercise these paths with injected errors and a no-spawn assertion. The full actual subprocess fixture passed in 14.877 s on local Linux/Python 3.13.5. This is not hard parent memory enforcement or an OS security sandbox.

## RDTE V.2 exact executable representation

Recompute both compiled arithmetic DAGs against the original residual using the existing DAG verifier; charge replay work to the same budget and obtain operation costs from the verifier rather than the compiler. Preserve both pinned programs and the original counterexample. Constructed x^2*y+x*y^2 still reduces 5 to 3 arithmetic operations. A deliberately incorrect compiler result is rejected. Shared verifier code is not an independent formal implementation; broader grammar and matched CSE baselines remain open.

## RME II pinned local recovery

Recover complete ancestry from an externally supplied head pin and per-generation trust history, then replay each transition. Orphan blobs and interrupted temporary writes do not choose the head. Missing or tampered parents and truncated trust history fail closed. Local trusted directory only; the head's authority and freshness remain external. Recovery retains at most 64 snapshots of at most 2 MB each (plus parsing/verification allocations); not a hard aggregate memory limit, authenticated anti-rollback protocol, or full crash-injection validation.

## Experiment 015B and stage 3 comparison

Preserve all original greedy arms. Add a batched most-deficient-pair frontier to the joint generator and separately cap score evaluations. On four bits the batched arm matches the full greedy 12-call schedule, but inspects 63,837 raw tables vs 6,435 for full and scores 3,972,010 pair/operator combinations in both. The one-pair joint arm still fails at 16 calls. This is a feasibility improvement, not a total-resource win.

Add a stronger distinct restricted parity baseline. For four bits, seven masks (3, 5, 7, 9, 11, 13, 15) are found after 85 subset inspections; all are non-singleton, balanced canonical operators. Exhaustive scalar replay: distance 3, 128/128 unique correct no-fault/single-response-flip trajectories. The binary radius-one packing inequality 16*(k+1)<=2^k excludes k<=6. Thus seven calls are optimal in the declared finite binary single-response-fault model. This is conventional linear coding, not new mathematics, physical cost evidence, or proof of general joint-generation superiority. Subset inspections and raw table inspections are different work units. For three bits, the distinct restricted parity subgrammar has only four operators; the already known Experiment 014 six-call nonlinear witness replays 56/56 and is stronger than the eight-call greedy results. Full MILP comparator, compiled ANF, nonuniform costs, correlated faults, independent families and integrated measurements remain open.

## Evidence and gate status

10 local research tests and two subtests passed (3.03 s); the actual production graph, rational kernel, DAG and residual modules match the base blobs. The transport fixture uses copied production transport and entry sources with a stub scientific dispatcher, not a complete package integration test. Compilation passed. Prior exact-head Discovery, Engineering, Geometric, APEDP bridge and AXIOM-X workflows passed; Core was still running when checked. No independent review or scientific acceptance claimed. Stage 3 baseline expanded; stage 4 state recovery advanced; stage 5 proof and fault replay advanced; stages 6 and 7 need independent APEDP comparison and demonstrated-transfer acceptance. GOV-09/10, ENG, RD, RME and OMLE parent gates remain open.
