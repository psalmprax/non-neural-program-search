# Consolidated remediation increment 03 — 2026-12-15

Predecessor `8dc11cddc7afb5abc11747464ba59df3793ea043`: all six exact-head CI workflows passed. Single PR #43 targets stage; stage remains unchanged. This batch repairs three concrete gaps, not all remaining engineering and research limitations.

## GOV-09: descriptor-scoped compute-seal I/O

The previous default-deny profile allowed read, write, writev, sendto, sendmsg and shutdown without descriptor restrictions. An actual subprocess fixture demonstrated that an ordinary zero-length write to the retained protocol socket was not denied (the fixture failed). Restrict read to stdin, write/writev to logging stdout/stderr (reset to devnull by entry), and sendto to the retained result descriptor using libseccomp argument equality rules. Remove sendmsg and shutdown from the allowed set. Required syscall/rule setup fails closed. TSYNC remains required. Actual sealed subprocess tests pass with SCIENTIA_REQUIRE_SEAL=1, including the new descriptor restriction and previous file/socket/fork denial controls. This does not prevent trusted dispatcher code from deliberately sending arbitrary content through the authorized sendto channel; initial interpreter/import execution and mappings remain trusted. No complete sandbox, pre-import restriction, process-tree resource guarantee or hostile-code integrity claim.

## RME II: authenticated envelope snapshot and signed freshness

Reproduced a stale-epoch acceptance in a deterministic injected mutation test: changing the original caller-owned ticket immediately after envelope equality comparison but before the epoch-floor comparison admitted the originally signed older epoch. This is a deliberately injected mutation boundary, not a measured real-world race frequency. Both symmetric and Ed25519 recovery now copy the ticket and compare epoch/head freshness against reconstructed authenticated fields rather than rereading the mutable caller dictionary. New regression exercises both recovery paths, rejects the stale signed epoch and preserves valid recovery. External freshness floor, independent authority, public policy deployment, durable recovery and migration remain required. No claim against a compromised signer or arbitrary hostile code in the verifier.

## OMLE/015B: stable declared fault model

The certified comparator previously copied domain IDs for numerical construction but subsequently passed the caller-owned list to exact proof and dual checking. A mocked numerical solver changing the list to a single domain caused an invalid-domain error and prevented certified completion. Snapshot and validate a tuple before constructing the problem; reuse it for all solver, bound and replay arms. The mutation regression completes the independently replayable cost-23 correlated-domain finite optimum using the original assignment despite the changed caller list. Numerical solver stub only in the injected test; exact proof and replay are production code. General costs/domains, joint generation, matched physical resource measurement remain open. No new mathematical optimum or broader theorem claimed.

## Local validation

Three new regressions failed before repair and passed after repair. Final research subset: 33 passed, 4 subtests passed (11.82 s). Legacy guard: 9 passed (2.277 s). Structured actual subprocess fixture: 3 passed (18.005 s) with required sealing. Seven implementation/test blob hashes matched local tested sources before publication. Compilation and git diff --check passed. Research subset uses production mathematical dependencies; structured tests use a stub scientific dispatcher, not full installed-package scientific execution. Current candidate full exact-head CI required.

Remaining closure criteria in [increment 02](consolidated_limitation_increment_02.md) and [consolidated audit](consolidated_limitation_audit.md) are unchanged except for the three scoped repairs above. Parent open-gate count unchanged (17 checked, 85 open); no gate closed prematurely. External blockers separately tracked. Stage remains unmerged under the owner limitation condition.
