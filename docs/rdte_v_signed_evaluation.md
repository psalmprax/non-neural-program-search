# RDTE V.1 signed evaluation integration

This opt-in implementation ports the bounded incremental signed journal and
connects it to the actual repository pinned predictor through EvaluationBroker.
Three separately provisioned Ed25519 public keys authorize MODEL, CALIBRATION
and CONSUME events. The journal binds logical sequence and dependencies, uses
transactional SQLite writes, rejects reuse of a unit across studies, and replays
against an independently retained checkpoint. The incremental cache is valid
only on the persistent trusted SQLite connection and falls back to full replay
after other committed writes. No change to existing prediction defaults.

The broker computes predictions from unlabeled features, verifies the signed
query commitment and commits the consumption before calling the trusted label
loader. It returns counts, not raw labels or residuals. Failures after commit
burn the evaluation unit and return only a generic failure receipt; raw loader
exceptions are not exposed. This is at-most-once access under the declared service
boundary, not exactly-once successful evaluation. Point and batch semantics are
unchanged. A point coverage bit can still reveal information; final reports must
be protected and never used to tune the tested candidate.

The loader must be provisioned by a trusted service, not by an untrusted
request, and independently bind the unit and query pin to the actual held-out
labels. Direct access to the data, multiple independent journals, lying unit
identities, rollback without external checkpoints, untrusted process memory,
filesystem replacement, key compromise, and arbitrary external callbacks are
outside the guarantee. No external ACL, signed timestamp, key rotation/revocation,
remote checkpoint witness, enforced one-use across databases, resource isolation,
or scientific validity is established. The 4096-event bound remains.

Install the optional evidence-ledger extra for deployment. Regression tests
use the real repository predictor and run in scientific discovery CI.
The preceding standalone V2 measurements are not new integrated performance
results; rerun before claiming integrated speedup. Keep RME II, RDTE V.2 and
stages 3–7 gated. This is remediation, not independent review or RSI evidence.
