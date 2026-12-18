"""Actual recurrent transition and independent certificate integration controls."""
from hashlib import sha256

import os
import pytest
from scientia_x import rme_state as state
from scientia_x.reasoning_graph import node
from scientia_x.rdte_residual_algebra import synthesize


def test_advance_snapshot_binds_audited_graph(tmp_path, monkeypatch):
    original = node('claim', dict(dimension=1, left=[], right=[]))
    replacement = node('claim', dict(dimension=1, left=[[[1], '1']], right=[]))
    added = [original]
    expected_raw, expected_receipt = state.advance(None, None, added)
    real_audit = state.audit

    def mutate(*args, **kwargs):
        receipt = real_audit(*args, **kwargs)
        original.clear()
        original.update(replacement)
        return receipt

    with monkeypatch.context() as m:
        m.setattr(state, 'audit', mutate)
        raw, receipt = state.advance(None, None, added)
    assert added == [replacement]
    assert raw == expected_raw and receipt == expected_receipt
    state.persist(tmp_path, raw, state.pin(raw))
    assert state.recover(tmp_path, state.pin(raw), trust_history=[()]) == (raw, receipt)


def test_advance_freezes_trust_and_revocation_before_validation(monkeypatch):
    a, b = 'a'*64, 'b'*64
    evidence = node('evidence', dict(pin=b, scope='statistical'))
    claim = node('claim', dict(dimension=1, left=[], right=[]))
    added = [evidence, claim]
    trust = [a]
    revoked = [claim['id']]
    expected_raw, expected_receipt = state.advance(None, None, added,
                                                    trusted_pins=trust, revoked_ids=revoked)
    real_pin = state._pin

    def mutate(value):
        ok = real_pin(value)
        if value == a:
            trust[:] = [b]
            revoked[:] = [evidence['id']]
        return ok

    with monkeypatch.context() as m:
        m.setattr(state, '_pin', mutate)
        raw, receipt = state.advance(None, None, added, trusted_pins=trust, revoked_ids=revoked)
    assert trust == [b] and revoked == [evidence['id']]
    assert raw == expected_raw and receipt == expected_receipt
    assert receipt['statuses'][evidence['id']] == 'UNRESOLVED'
    assert receipt['statuses'][claim['id']] == 'QUARANTINED'


def test_public_checkpoint_replays_grid_certificates_and_revocation(tmp_path):
    if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
        pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

    terms = [[[1, 2], '1'], [[2, 1], '1']]
    claim = node('claim', dict(dimension=2, left=terms, right=[]))
    result = synthesize(claim, independent=True, independent_grid_mode='auto')
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    certificates = result['independent_grid_nodes'][1:]
    root, _ = state.advance(None, None, result['original']['nodes'])
    head, checked = state.advance(root, state.pin(root), result['repair_nodes']+result['independent_grid_nodes'])
    assert all(checked['statuses'][p['id']] == 'EXACT_PROOF' for p in certificates)
    revoked, receipt = state.advance(head, state.pin(head), [], revoked_ids=[certificates[0]['id']])
    assert receipt['statuses'][certificates[0]['id']] == 'QUARANTINED'
    assert receipt['statuses'][certificates[1]['id']] == 'EXACT_PROOF'
    assert receipt['statuses'][result['original']['nodes'][-1]['id']] == 'EXACT_COUNTEREXAMPLE'
    for raw in (root, head, revoked):
        state.persist(tmp_path, raw, state.pin(raw))
    seed, stream = b'z'*32, 'f'*64
    public = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    policy = {sha256(public).hexdigest(): (public, 1, 3)}
    history = [(), (), ()]
    ticket = state.sign_public_checkpoint(state.pin(revoked), stream=stream, epoch=3,
                                          trust_history=history, private_key=seed)
    assert state.recover_public(tmp_path, ticket, stream=stream, floor_epoch=2,
                                floor_head=state.pin(head), trust_history=history,
                                public_policy=policy) == (revoked, receipt)
