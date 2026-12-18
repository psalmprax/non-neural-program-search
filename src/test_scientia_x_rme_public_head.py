"""Local authenticated head publication: actual filesystem and Ed25519."""
from hashlib import sha256
import os
import pytest
if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
    pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from scientia_x import rme_state as state
from scientia_x.reasoning_graph import node


def fixture(directory):
    claim = node('claim', dict(dimension=1, left=[], right=[]))
    root, _ = state.advance(None, None, [claim])
    proof = node('identity', {}, [claim['id']])
    child, receipt = state.advance(root, state.pin(root), [proof])
    fork, _ = state.advance(root, state.pin(root), [], revoked_ids=[claim['id']])
    for raw in (root, child, fork):
        state.persist(directory, raw, state.pin(raw))
    seed, stream = b'z'*32, 'f'*64
    public = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    policy = {sha256(public).hexdigest(): (public, 1, 10)}
    def ticket(raw, epoch, history):
        return state.sign_public_checkpoint(state.pin(raw), stream=stream, epoch=epoch,
                                             trust_history=history, private_key=seed)
    options = dict(stream=stream, floor_epoch=1, floor_head=state.pin(root), public_policy=policy)
    return root, child, fork, receipt, ticket, options


def test_publish_authenticated_head_cas_and_stale_writer(tmp_path):
    root, child, fork, receipt, ticket, options = fixture(tmp_path)
    first = ticket(root, 1, [()]); second = ticket(child, 2, [(), ()])
    digest = state.publish_public_head(tmp_path, first, expected_ticket_pin=None, trust_history=[()], **options)
    assert state.recover_public_head(tmp_path, trust_history=[()], **options)[:3] == (first, digest, root)
    new_digest = state.publish_public_head(tmp_path, second, expected_ticket_pin=digest, trust_history=[(), ()], **options)
    assert state.recover_public_head(tmp_path, trust_history=[(), ()], **options) == (second, new_digest, child, receipt)
    with pytest.raises(ValueError, match='compare-and-swap'):
        state.publish_public_head(tmp_path, ticket(fork, 3, [(), ()]), expected_ticket_pin=digest, trust_history=[(), ()], **options)
    newer = dict(options, floor_epoch=2, floor_head=state.pin(child))
    with pytest.raises(ValueError):
        state.publish_public_head(tmp_path, ticket(fork, 3, [(), ()]), expected_ticket_pin=new_digest, trust_history=[(), ()], **newer)
    with pytest.raises(ValueError):
        state.publish_public_head(tmp_path, dict(second, signature='0'*128), expected_ticket_pin=new_digest, trust_history=[(), ()], **newer)
    assert state.recover_public_head(tmp_path, trust_history=[(), ()], **newer) == (second, new_digest, child, receipt)


def test_interrupted_publication_idempotent_retry(tmp_path, monkeypatch):
    root, child, _, receipt, ticket, options = fixture(tmp_path)
    first = ticket(root, 1, [()]); second = ticket(child, 2, [(), ()])
    digest = state.publish_public_head(tmp_path, first, expected_ticket_pin=None, trust_history=[()], **options)
    real_replace = state.os.replace
    for after in (False, True):
        def interrupt(*args, **kwargs):
            if after:
                real_replace(*args, **kwargs)
            raise OSError('injected interrupted publication')
        with monkeypatch.context() as m:
            m.setattr(state.os, 'replace', interrupt)
            with pytest.raises(OSError, match='interrupted'):
                state.publish_public_head(tmp_path, second, expected_ticket_pin=digest, trust_history=[(), ()], **options)
        history = [(), ()] if after else [()]
        assert state.recover_public_head(tmp_path, trust_history=history, **options)[0] == (second if after else first)
        assert not list(tmp_path.glob('.rme-*'))
    new_digest = state.publish_public_head(tmp_path, second, expected_ticket_pin=digest, trust_history=[(), ()], **options)
    assert state.recover_public_head(tmp_path, trust_history=[(), ()], **options) == (second, new_digest, child, receipt)


def test_public_head_refuses_nonregular_and_busy_store(tmp_path):
    import os
    root, _, _, _, ticket, options = fixture(tmp_path)
    first = ticket(root, 1, [()])
    path = tmp_path / ('head-' + options['stream'] + '.json')
    target = tmp_path / 'outside'
    target.write_bytes(b'unchanged')
    for kind in ('symlink', 'fifo'):
        if kind == 'symlink':
            path.symlink_to(target)
        else:
            os.mkfifo(path)
        with pytest.raises(ValueError, match='regular'):
            state.publish_public_head(tmp_path, first, expected_ticket_pin=None, trust_history=[()], **options)
        with pytest.raises(ValueError, match='regular'):
            state.recover_public_head(tmp_path, trust_history=[()], **options)
        path.unlink()
    assert target.read_bytes() == b'unchanged'
    with state._store_lock(tmp_path, exclusive=False):
        with pytest.raises(BlockingIOError):
            state.publish_public_head(tmp_path, first, expected_ticket_pin=None, trust_history=[()], **options)
    assert not path.exists()


def test_directory_sync_uncertainty_and_external_floor(tmp_path, monkeypatch):
    import stat
    root, child, _, receipt, ticket, options = fixture(tmp_path)
    first = ticket(root, 1, [()]); second = ticket(child, 2, [(), ()])
    digest = state.publish_public_head(tmp_path, first, expected_ticket_pin=None, trust_history=[()], **options)
    real_sync = state.os.fsync
    def interrupt(fd):
        if stat.S_ISDIR(state.os.fstat(fd).st_mode):
            raise OSError('injected directory sync uncertainty')
        real_sync(fd)
    with monkeypatch.context() as m:
        m.setattr(state.os, 'fsync', interrupt)
        with pytest.raises(OSError, match='uncertainty'):
            state.publish_public_head(tmp_path, second, expected_ticket_pin=digest,
                                      trust_history=[(), ()], **options)
    new_digest = state.publish_public_head(tmp_path, second, expected_ticket_pin=digest,
                                          trust_history=[(), ()], **options)
    newer = dict(options, floor_epoch=2, floor_head=state.pin(child))
    assert state.recover_public_head(tmp_path, trust_history=[(), ()], **newer) == (second, new_digest, child, receipt)
    # Even canonical, correctly signed older bytes cannot bypass the caller's floor.
    path = tmp_path / ('head-' + options['stream'] + '.json')
    path.write_bytes(state._json(first))
    with pytest.raises(ValueError, match='freshness'):
        state.recover_public_head(tmp_path, trust_history=[()], **newer)
    with pytest.raises(ValueError, match='compare-and-swap'):
        state.publish_public_head(tmp_path, second, expected_ticket_pin=new_digest,
                                  trust_history=[(), ()], **newer)
