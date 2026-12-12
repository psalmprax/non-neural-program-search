# AXIOM-X native foundation

Experimental CPU-first runtime, not a trained language model. AX-001 begins with an integer-only expression IR and AX-003 with a bounded stack interpreter. Checked i64 arithmetic rejects overflow rather than silently wrapping. Compilation and execution have explicit instruction budgets; these are not whole-process memory guarantees. No external dependencies.

Run `cargo test --offline` and `cargo test --offline --release`.

Next gates: exact rational types, validated transformation certificates (including overflow semantics), independent reference evaluator and differential tests, representation search, reusable abstraction learning, UMSD/SCIENTIA-X integration, semantic compiler, and held-out comparisons. No performance, novelty or scientific superiority claim is made. APEDP-X remains independent. The 32 GB target requires actual measurement.
