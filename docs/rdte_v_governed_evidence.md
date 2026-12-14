# RDTE V.1 — governed live evidence journal

GovernedJournal is an opt-in, separate SQLite format. It audits the full signed
policy chain and exact witnessed current ledger tip inside a BEGIN IMMEDIATE
transaction before accepting events. Its local trust floor records the highest
observed policy chain version/digest and locally committed/witnessed prefix, including after a
valid view followed by a denied append. The constructor pins genesis and the
root/witness public identities. Legacy journals cannot be silently adopted.

The active key must not be revoked; model and calibration dependencies must
not be quarantined. Old signatures remain replayable, and consumed sampling
units never become reusable. EvaluationBroker accepts the new journal and
commits consumption, invokes a trusted witness publisher, and requires a
post-commit independently pinned current checkpoint and non-quarantined
consumption before the protected loader is invoked. A missing publisher,
stale witness or quarantine burns the unit without access. The existing
fixed-key journal remains compatible and is NOT revocation-aware.

The view provider must be provisioned by trusted service code and retrieve
the externally current policy and witness pins independently of requests.
This module cannot prove freshness of a provider response or discover a
revocation after the observed view. Local floor detects rollback/forks against
previously observed state but does not detect rollback of the entire database
and external witness together. The append receipt is explicitly unwitnessed:
an independent service must witness the new tip before another append can
proceed. If that service fails, the journal blocks; recovery must preserve
consumption. This deliberately sacrifices liveness. The broker requires witnessing after local commit, but a policy change
racing the final check and label access and cross-database double consumption
are not solved. A real release service must enforce one authoritative store and
serialize witness/policy updates with protected label access.

The fixture uses generated local keys and a simulated trusted view; no remote
checkpoint service, actual data-store ACL, trusted clock, root/witness rotation,
legacy migration, resource isolation, formal proof or independent review is
established. Full chain audit repeats bounded historical replay and is not an
incremental trust fast path. Default search behavior is unchanged.
Keep RDTE V.2, RME II and stages 3–7 gated.
