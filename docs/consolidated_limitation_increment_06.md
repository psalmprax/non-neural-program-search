# Consolidated remediation increment 06 — RME II replay input commitments

Published predecessor `c26ddb16fbe907c7b5ed9f23bd3d02c0d29c9d41` contains the support-aware verifier. Its parent 4088421 passed all six CI workflows before publication. PR #43 targets stage; stage remains unchanged.

## Implementation

- Direct replay validates an immutable snapshot sequence and normalized trust history rather than a mutable caller-owned list. The expected head is a canonical pin and the final replayed head is rechecked before returning its receipt.
- Storage recovery freezes trust history before reading any snapshots.
- Trust-history validation snapshots outer and inner sequences before checking the pins actually retained, and checks size bounds after copying.
- Ed25519 verification snapshots policy entries and individual key/epoch triples before validating key identities and intervals. An expired key cannot acquire a longer epoch interval through the tested mutation boundary.

No signature or snapshot wire format changes. The HMAC minimum-head ancestry contract is unchanged. These changes do not provide a transactional atomic snapshot of arbitrary concurrently mutated nested inputs, hostile in-process code protection, independently hosted authority, durable external freshness, distributed coordination or mixed-version migration.

## Evidence and scope

Five focused tests failed against the exact predecessor interface excerpts and all five passed after repair (0.05 s). The tests inject deterministic caller mutations at the pin check, storage read, trust-pin validation and public-key hash boundary; the final-head mismatch test injects an inconsistent replay result. The public-key test uses actual Ed25519 signing and verification. These are boundary fault injections, not measured race incidence. Graph/store execution is deliberately mocked. The local fixture contains exact extracted production interface code and minimal dependency contracts, not the complete installed package. The concatenated predecessor excerpt Git blob hash f27b4a0c931ce8e227bfb2d5e64dabca25835789 and repaired excerpt hash 0056569902def6563bfa361507074e01a8270c8b match the remote source extraction. New test blob 0115598dacd7043dfa3b625d09701a683c89a71d matches the locally executed test file. Compilation of the local excerpt fixture and diff whitespace checks passed. The full source change is limited to the tested regions; full installed-package CI is required. Add the new test file to the explicit Discovery CI list.

## Integration and remaining limitations

Preserve the currently running support-grid predecessor CI. Do not advance its branch until all six workflows pass (or an actual failure requires remediation). No parent acceptance checkbox closed; broad closure criteria remain active. Complete engineering refactors, general mathematical grammar, mandatory authenticated authority and recovery/migration, pre-import containment and aggregate resource enforcement, joint optimization, engine integration and matched comparative evaluation remain unfinished. Independent infrastructure and independent scientific review remain separate blockers. Stage unchanged under owner condition.
