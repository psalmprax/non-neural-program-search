# RDTE V.1 — signed trust-policy audit (bounded offline prototype)

The static-key journal cannot replay old signatures after a key rotation.
The opt-in evidence_trust module introduces a separately signed policy,
ordered per-role Ed25519 key epochs and a distinct witness key signing
the exact ledger tip and policy digest. The trusted caller must retain
the expected policy and witness digests independently. Policy transitions
preserve existing epochs and revocations, bind the preceding policy digest,
and activate new keys only after the externally witnessed logical sequence.
The standalone transition verifier requires the caller to audit that prefix separately.
The full audit_policy_chain entry point checks genesis, every signed transition
witness against the corresponding prefix of the final pinned history, and
monotonic policy succession. Prefer it over auditing an isolated policy snapshot.

Offline audit reuses the actual evidence ledger's signature, dependency and
consumption checks. Revocation conservatively quarantines all events signed
by a revoked authority and all model/calibration descendants; it never
unconsumes an evaluation unit. This is logical sequence, not trusted wall
time. SIGNATURE_VALID does not establish mathematical or scientific truth.
A signed witness is authentic under the provisioned key, not proof of
independent hosting, freshness, or resistance to witness equivocation.

This is not yet a policy-aware transactional journal. The live broker still
uses fixed keys, and MUST NOT be deployed as rotation/revocation aware.
Current policy freshness, authenticated remote
checkpoint service, root/witness key lifecycle, multi-database enforcement,
protected data-store ACL, hard process isolation and independent human review
remain outstanding. A revoked active key is quarantined in audit, not a live
access-control mechanism. Recovery requires new studies and unused evaluation
units, not deletion or rewriting of consumed records.

Bounds: 4096 ledger events, 128 policy versions and 128 total key epochs.
Audit uses bounded full replay; full chain auditing may replay up to 128
prefixes and does not replace the incremental hot path.
Tests use generated keys and constructed histories. No independent scientific
evidence, formal cryptographic proof, or new mathematical primitive is claimed.
Keep RDTE V.2, RME II and stages 3–7 gated.

Follow-up: [governed evidence journal](rdte_v_governed_evidence.md) implements an opt-in live path with the above external trust assumptions; the original fixed-key path remains unchanged.
