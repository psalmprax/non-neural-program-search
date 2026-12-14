# RDTE V.1 — shared release authority (V6, bounded coordination)

All participating journals/brokers in one authorization domain must share a
single ReleaseAuthority database and use stable global sampling-unit IDs.
The gate permanently reserves each unit in a committed transaction before
protected access. A separate BEGIN IMMEDIATE transaction serializes the final
witness check and label loading against all policy publication callbacks that
use update_policy. If the process crashes, verification fails or the loader
raises, the reservation is never restored. This is at-most-once access, not
exactly-once successful evaluation. The optional governed broker integration
uses the existing actual predictor and post-commit witness confirmation.
The old broker path remains available and does not provide domain-wide gating.

This model requires trusted callback implementations, one authoritative
filesystem with reliable SQLite locking/durability, stable global unit IDs,
and no direct access to labels or policy updates outside the same gate. A
trusted policy provider must fail closed when external publication is
ambiguous; its changes cannot be rolled back by SQLite. Callbacks must not
re-enter the gate. If another journal already consumed a unit globally, the
local journal may have committed an unwitnessed consume event before denial;
trusted witness recovery is required, never unconsumption. This deliberately
sacrifices availability. There is no distributed consensus, remote deployment,
network partition tolerance, external data ACL, verified real-world freshness,
witness equivocation protection or protection against restoring the entire
coordinator database. Independent external checkpointing is still needed.
The bound is 65,536 units and the write lock is held during verification and
label access. No hard callback time limit or full cost benchmark is claimed.

Nine standalone local tests passed, including 32 competing threads and eight
separate child processes each yielding one read, a process exiting during
protected access with durable reservation, and serialized policy updates.
The repository tests additionally exercise actual governed broker integration;
they require CI before promotion. Local callback tests are not distributed
fault-tolerance or scientific evidence. No default discovery changes.
Keep RDTE V.2, RME II and stages 3–7 gated; return research focus to bounded
proof-carrying reasoning once the deployable trust boundary is specified.
