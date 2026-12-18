"""Focused replay and checkpoint input consistency controls."""
from hashlib import sha256

import os
import pytest
from scientia_x import rme_state as state


def test_direct_replay_freezes_head_and_history_before_pin_check(monkeypatch):
    committed, replacement = b'committed snapshot', b'replacement snapshot'
    snapshots, history = [committed], [[]]
    expected = state.pin(committed)
    original_pin = state.pin

    def mutate(raw):
        digest = original_pin(raw)
        snapshots[-1] = replacement
        history[0][:] = ['a'*64]
        return digest

    def replay(snapshots, history, **options):
        assert tuple(snapshots) == (committed,)
        assert tuple(tuple(row) for row in history) == ((),)
        return committed, 'checked'

    monkeypatch.setattr(state, 'pin', mutate)
    monkeypatch.setattr(state, '_replay_iter', replay)
    assert state.replay_chain(snapshots, expected, trust_history=history) == 'checked'
    assert snapshots == [replacement] and history == [['a'*64]]


def test_recovery_freezes_trust_history_before_storage_reads(monkeypatch):
    raw, history = b'root snapshot', [[]]
    expected = state.pin(raw)

    def read(directory, digest):
        assert digest == expected
        history[0].append('b'*64)
        return raw

    def replay(snapshots, history, **options):
        assert tuple(snapshots) == (raw,)
        assert tuple(tuple(row) for row in history) == ((),)
        return raw, 'checked'

    monkeypatch.setattr(state, 'read', read)
    monkeypatch.setattr(state, 'load', lambda *args: dict(generation=1, parent=None))
    monkeypatch.setattr(state, '_replay_iter', replay)
    assert state.recover('.', expected, trust_history=history) == (raw, 'checked')
    assert history[0]


def test_freeze_validates_the_snapshot_not_mutable_trust_list(monkeypatch):
    original = state._pin
    history = [['c'*64]]

    def mutate(value):
        result = original(value)
        # Mutation at the validation boundary, not a timing-dependent race.
        history[0][0] = 'not a pin'
        return result

    monkeypatch.setattr(state, '_pin', mutate)
    assert state._freeze_trust_history(history) == (('c'*64,),)
    assert history[0] == ['not a pin']


def test_public_policy_freezes_key_interval_before_hash_validation(monkeypatch):
    if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
        pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    seed, stream, head = b'k'*32, 'd'*64, 'e'*64
    public = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    authority = sha256(public).hexdigest()
    entry = [public, 1, 1]
    ticket = state.sign_public_checkpoint(head, stream=stream, epoch=2,
                                          trust_history=[()], private_key=seed)

    def mutate(value):
        digest = sha256(value)
        if value == public:
            entry[2] = 2
        return digest

    monkeypatch.setattr(state, 'sha256', mutate)
    monkeypatch.setattr(state, 'recover', lambda *a, **k: pytest.fail('expired authority reached replay'))
    with pytest.raises(ValueError, match='not valid at epoch'):
        state.recover_public('.', ticket, stream=stream, floor_epoch=1, floor_head=head,
                             trust_history=[()], public_policy={authority: entry})
    assert entry[2] == 2
    monkeypatch.setattr(state, 'recover', lambda *a, **k: 'checked')
    assert state.recover_public('.', ticket, stream=stream, floor_epoch=1, floor_head=head,
                                trust_history=[()], public_policy={authority: entry}) == 'checked'


def test_replay_final_head_checked_before_exposing_receipt(monkeypatch):
    committed = b'committed snapshot'
    monkeypatch.setattr(state, '_replay_iter', lambda *a, **k: (b'other snapshot', 'checked'))
    with pytest.raises(ValueError, match='replayed head commitment mismatch'):
        state.replay_chain([committed], state.pin(committed), trust_history=[()])
