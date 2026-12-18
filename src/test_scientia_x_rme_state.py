import os
import pytest
from scientia_x.reasoning_graph import node
from scientia_x.rme_state import advance, load, persist, pin, read, replay_chain


def test_immutable_transition_replay_and_revocation(tmp_path):
    x = [[[1, 0], '1']]
    claim = node('claim', dict(dimension=2, left=x, right=x))
    proof = node('identity', {}, [claim['id']])
    raw, receipt = advance(None, None, [claim])
    assert receipt['statuses'][claim['id']] == 'HYPOTHESIS'
    next_raw, receipt = advance(raw, pin(raw), [proof])
    assert receipt['statuses'][proof['id']] == 'EXACT_PROOF'
    final, receipt = advance(next_raw, pin(next_raw), [], revoked_ids=[claim['id']])
    assert receipt['statuses'][proof['id']] == 'QUARANTINED'
    assert replay_chain([raw, next_raw, final], pin(final), trust_history=[(), (), ()]) == receipt
    assert load(final, pin(final))['generation'] == 3
    assert load(final, pin(final))['total_work'] > load(raw, pin(raw))['total_work']
    for snapshot in (raw, next_raw, final):
        path = persist(tmp_path, snapshot, pin(snapshot))
        assert persist(tmp_path, snapshot, pin(snapshot)) == path
        assert read(tmp_path, pin(snapshot)) == snapshot
    with pytest.raises(ValueError):
        advance(final, pin(final), [])
    with pytest.raises(ValueError):
        replay_chain([raw, final], pin(final), trust_history=[(), ()])
    with pytest.raises(ValueError):
        load(raw+b' ', pin(raw))
    with pytest.raises(ValueError):
        advance(raw, '0'*64, [proof])


def test_trust_is_external_and_budget_is_cumulative():
    evidence = node('evidence', dict(pin='a'*64, scope='statistical'))
    raw, receipt = advance(None, None, [evidence], total_limit=2)
    assert receipt['statuses'][evidence['id']] == 'UNRESOLVED'
    child, receipt = advance(raw, pin(raw), [], trusted_pins=['a'*64], total_limit=2)
    assert receipt['statuses'][evidence['id']] == 'PINNED_EVIDENCE'
    with pytest.raises(ValueError):
        replay_chain([raw, child], pin(child), trust_history=[(), ()])
    with pytest.raises(ArithmeticError):
        advance(child, pin(child), [], total_limit=2)
    with pytest.raises(ValueError):
        advance(raw, pin(raw), [], total_limit=3)


def test_rdte_residual_proof_and_original_counterexample_recur(tmp_path):
    from scientia_x.rdte_residual_algebra import synthesize
    claim = node('claim', dict(dimension=2, left=[[[1, 2], '1'], [[2, 1], '1']], right=[]))
    repair = synthesize(claim)
    original, _ = advance(None, None, repair['original']['nodes'])
    repaired, receipt = advance(original, pin(original), repair['repair_nodes'])
    witness, proof = repair['original']['nodes'][-1], repair['repair_nodes'][-1]
    assert receipt['statuses'][witness['id']] == 'EXACT_COUNTEREXAMPLE'
    assert receipt['statuses'][proof['id']] == 'EXACT_PROOF'
    assert replay_chain([original, repaired], pin(repaired), trust_history=[(), ()]) == receipt
    target = persist(tmp_path, repaired, pin(repaired))
    target.write_bytes(repaired+b' ')
    with pytest.raises(ValueError):
        read(tmp_path, pin(repaired))
    with pytest.raises(ValueError):
        persist(tmp_path, repaired, pin(repaired))


def test_recovery_requires_full_pinned_ancestry_and_ignores_orphans(tmp_path):
    from scientia_x.rme_state import recover
    x = [[[1, 0], '1']]
    claim = node('claim', dict(dimension=2, left=x, right=x))
    proof = node('identity', {}, [claim['id']])
    root, _ = advance(None, None, [claim])
    head, receipt = advance(root, pin(root), [proof])
    orphan, _ = advance(root, pin(root), [], revoked_ids=[claim['id']])
    for raw in (root, head, orphan):
        persist(tmp_path, raw, pin(raw))
    (tmp_path / '.rme-interrupted').write_bytes(b'incomplete')
    assert recover(tmp_path, pin(head), trust_history=[(), ()]) == (head, receipt)
    assert recover(tmp_path, pin(root), trust_history=[()])[0] == root
    with pytest.raises(ValueError):
        recover(tmp_path, pin(head), trust_history=[()])
    root_path = tmp_path / (pin(root) + '.json')
    root_path.unlink()
    with pytest.raises(FileNotFoundError):
        recover(tmp_path, pin(head), trust_history=[(), ()])
    root_path.write_bytes(root + b' ')
    with pytest.raises(ValueError):
        recover(tmp_path, pin(head), trust_history=[(), ()])


def test_recovery_two_pass_pinned_reads(tmp_path, monkeypatch):
    from scientia_x import rme_state as state
    claim = node('claim', dict(dimension=2, left=[], right=[]))
    proof = node('identity', {}, [claim['id']])
    root, _ = advance(None, None, [claim])
    head, expected = advance(root, pin(root), [proof])
    for raw in (root, head):
        persist(tmp_path, raw, pin(raw))
    visits = []
    original_read = state.read

    def recorded(directory, expected_pin):
        visits.append(expected_pin)
        return original_read(directory, expected_pin)

    monkeypatch.setattr(state, 'read', recorded)
    assert state.recover(tmp_path, pin(head), trust_history=[(), ()]) == (head, expected)
    assert visits == [pin(head), pin(root), pin(root), pin(head)]
    visits.clear()

    def corrupt_between_passes(directory, expected_pin):
        if visits == [pin(head), pin(root)]:
            (tmp_path / (pin(root) + '.json')).write_bytes(root + b' ')
        return recorded(directory, expected_pin)

    monkeypatch.setattr(state, 'read', corrupt_between_passes)
    with pytest.raises(ValueError):
        state.recover(tmp_path, pin(head), trust_history=[(), ()])


def test_snapshot_reader_refuses_nonregular_files(tmp_path):
    import os
    from scientia_x.rme_state import recover
    raw, receipt = advance(None, None, [node('claim', dict(dimension=2, left=[], right=[]))])
    store = tmp_path / 'store'
    store.mkdir()
    outside = tmp_path / 'external.json'
    outside.write_bytes(raw)
    target = store / (pin(raw) + '.json')
    target.symlink_to(outside)
    with pytest.raises(ValueError):
        read(store, pin(raw))
    with pytest.raises(ValueError):
        persist(store, raw, pin(raw))
    assert target.is_symlink() and outside.read_bytes() == raw
    assert list(store.iterdir()) == [target]
    target.unlink()
    os.mkfifo(target)
    with pytest.raises(ValueError):
        recover(store, pin(raw), trust_history=[()])
    target.unlink()
    target.mkdir()
    with pytest.raises(ValueError):
        read(store, pin(raw))
    target.rmdir()
    assert persist(store, raw, pin(raw)) == target
    assert recover(store, pin(raw), trust_history=[()]) == (raw, receipt)


def test_snapshot_open_race_and_size_refusal(tmp_path, monkeypatch):
    import os
    from scientia_x import rme_state as state
    raw, _ = advance(None, None, [node('claim', dict(dimension=2, left=[], right=[]))])
    target = persist(tmp_path, raw, pin(raw))
    original_open = os.open
    replacement = tmp_path / 'replacement'
    replacement.write_bytes(raw)

    def swap(path, flags, *args, **kwargs):
        if path == target:
            replacement.replace(target)
        return original_open(path, flags, *args, **kwargs)

    with monkeypatch.context() as m:
        m.setattr(state.os, 'open', swap)
        with pytest.raises(ValueError, match='changed during open'):
            read(tmp_path, pin(raw))
    assert read(tmp_path, pin(raw)) == raw
    with target.open('wb') as stream:
        stream.truncate(state.MAX_BYTES + 1)
    with monkeypatch.context() as m:
        def forbidden(*args, **kwargs):
            raise AssertionError('oversized file was opened for reading')
        m.setattr(state.os, 'fdopen', forbidden)
        with pytest.raises(ValueError, match='byte limit'):
            read(tmp_path, pin(raw))


def test_snapshot_symlink_and_fifo_substitution(tmp_path, monkeypatch):
    import os
    from scientia_x import rme_state as state
    raw, _ = advance(None, None, [node('claim', dict(dimension=2, left=[], right=[]))])
    target = persist(tmp_path, raw, pin(raw))
    external = tmp_path / 'external'
    external.write_bytes(raw)
    original_open = os.open
    for kind in ('symlink', 'fifo'):
        def swap(path, flags, *args, **kwargs):
            if path == target:
                assert flags & os.O_NOFOLLOW and flags & os.O_NONBLOCK
                target.unlink()
                if kind == 'symlink':
                    target.symlink_to(external)
                else:
                    os.mkfifo(target)
            return original_open(path, flags, *args, **kwargs)

        with monkeypatch.context() as m:
            m.setattr(state.os, 'open', swap)
            with pytest.raises(ValueError):
                read(tmp_path, pin(raw))
        target.unlink()
        persist(tmp_path, raw, pin(raw))
    assert read(tmp_path, pin(raw)) == raw
    assert external.read_bytes() == raw


def test_structurally_invalid_self_hashed_snapshots_refused(tmp_path):
    import copy
    import json
    from scientia_x._rational_kernel import _json
    x = [[[1, 0], '1']]
    claim = node('claim', dict(dimension=2, left=x, right=x))
    proof = node('identity', {}, [claim['id']])
    root, _ = advance(None, None, [claim])
    child, _ = advance(root, pin(root), [proof])
    genesis = json.loads(root)
    state = json.loads(child)
    malformed = []
    for changes in (dict(work=0, total_work=0), dict(total_work=genesis['total_work']+1),
                    dict(nodes=[None]), dict(nodes=[{'id': claim['id']}]),
                    dict(revoked=['a'*64])):
        malformed.append(dict(genesis, **changes))
    for changes in (dict(work=0), dict(total_work=state['work']),
                    dict(total_work=state['work']+100001),
                    dict(nodes=[claim, claim]), dict(nodes=list(reversed(state['nodes']))),
                    dict(nodes=[proof])):
        malformed.append(dict(state, **changes))
    edited = copy.deepcopy(genesis)
    edited['nodes'][0]['payload']['right'] = []
    malformed.append(edited)
    for value in malformed:
        raw = _json(value)
        expected = pin(raw)
        with pytest.raises(ValueError):
            load(raw, expected)
        with pytest.raises(ValueError):
            persist(tmp_path, raw, expected)
        assert not (tmp_path / (expected + '.json')).exists()
    assert list(tmp_path.iterdir()) == []
    for raw in (root, child):
        persist(tmp_path, raw, pin(raw))
        assert read(tmp_path, pin(raw)) == raw
    assert replay_chain([root, child], pin(child), trust_history=[(), ()])['statuses'][proof['id']] == 'EXACT_PROOF'


def test_persist_fault_cleanup_and_idempotent_retry(tmp_path, monkeypatch):
    import errno
    import os
    from scientia_x import rme_state as state
    raw, receipt = advance(None, None, [node('claim', dict(dimension=2, left=[], right=[]))])
    target = tmp_path / (pin(raw) + '.json')
    opened = []

    def fail_wrap(fd, *args, **kwargs):
        opened.append(fd)
        raise OSError(errno.ENFILE, 'injected stream setup failure')

    with monkeypatch.context() as m:
        m.setattr(state.os, 'fdopen', fail_wrap)
        with pytest.raises(OSError, match='injected stream setup failure'):
            persist(tmp_path, raw, pin(raw))
    try:
        with pytest.raises(OSError) as exc:
            os.fstat(opened[0])
        assert exc.value.errno == errno.EBADF
    finally:
        # Clean the intentionally reproduced leak when running on old code.
        try:
            os.close(opened[0])
        except OSError as exc:
            if exc.errno != errno.EBADF:
                raise
    assert list(tmp_path.iterdir()) == []

    real_sync = os.fsync
    for failure_at in (1, 2):
        calls = []

        def fail_sync(fd):
            calls.append(fd)
            if len(calls) == failure_at:
                raise OSError(errno.EIO, 'injected fsync failure')
            return real_sync(fd)

        with monkeypatch.context() as m:
            m.setattr(state.os, 'fsync', fail_sync)
            with pytest.raises(OSError, match='injected fsync failure'):
                persist(tmp_path, raw, pin(raw))
        assert len(calls) == failure_at
        if failure_at == 1:
            assert list(tmp_path.iterdir()) == []
        else:
            assert list(tmp_path.iterdir()) == [target]
            assert read(tmp_path, pin(raw)) == raw
        # Publication may have happened even though directory fsync failed.
        # The retry validates existing bytes and syncs the directory again.
        assert persist(tmp_path, raw, pin(raw)) == target
        assert state.recover(tmp_path, pin(raw), trust_history=[()]) == (raw, receipt)
        target.unlink()


def test_external_checkpoint_refuses_rollback_and_forks(tmp_path):
    from scientia_x.rme_state import recover
    claim = node('claim', dict(dimension=2, left=[], right=[]))
    proof = node('identity', {}, [claim['id']])
    root, _ = advance(None, None, [claim])
    checkpoint, _ = advance(root, pin(root), [proof])
    descendant, receipt = advance(checkpoint, pin(checkpoint), [], revoked_ids=[proof['id']])
    fork, _ = advance(root, pin(root), [], revoked_ids=[claim['id']])
    fork_child, _ = advance(fork, pin(fork), [proof])
    for raw in (root, checkpoint, descendant, fork, fork_child):
        persist(tmp_path, raw, pin(raw))
    for chain in ([root], [root, fork], [root, fork, fork_child]):
        history = [()] * len(chain)
        with pytest.raises(ValueError, match='checkpoint'):
            recover(tmp_path, pin(chain[-1]), trust_history=history, minimum_head=pin(checkpoint))
        with pytest.raises(ValueError, match='checkpoint'):
            replay_chain(chain, pin(chain[-1]), trust_history=history, minimum_head=pin(checkpoint))
    for chain in ([root, checkpoint], [root, checkpoint, descendant]):
        history = [()] * len(chain)
        expected = replay_chain(chain, pin(chain[-1]), trust_history=history)
        assert recover(tmp_path, pin(chain[-1]), trust_history=history,
                       minimum_head=pin(checkpoint)) == (chain[-1], expected)
        assert replay_chain(chain, pin(chain[-1]), trust_history=history,
                            minimum_head=pin(checkpoint)) == expected
    assert receipt['statuses'][proof['id']] == 'QUARANTINED'
    with pytest.raises(ValueError, match='checkpoint'):
        recover(tmp_path, pin(descendant), trust_history=[(), (), ()], minimum_head='invalid')


def test_abrupt_process_exit_during_publication(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys
    import textwrap
    from scientia_x import rme_state as state
    claim = node('claim', dict(dimension=2, left=[], right=[]))
    proof = node('identity', {}, [claim['id']])
    root, root_receipt = advance(None, None, [claim])
    child, child_receipt = advance(root, pin(root), [proof])
    persist(tmp_path, root, pin(root))
    target = tmp_path / (pin(child) + '.json')
    code = textwrap.dedent('''
        import os, sys
        sys.path.insert(0, sys.argv[1])
        from scientia_x import rme_state as state
        mode, directory, payload = sys.argv[2:]
        raw = bytes.fromhex(payload)
        real_link = os.link
        def interrupted(*args, **kwargs):
            if mode == 'after':
                real_link(*args, **kwargs)
            os._exit(73)
        state.os.link = interrupted
        state.persist(directory, raw, state.pin(raw))
        raise AssertionError('termination did not occur')
    ''')
    source = str(Path(state.__file__).resolve().parents[1])
    for mode in ('before', 'after'):
        completed = subprocess.run([sys.executable, '-I', '-c', code, source,
                                    mode, str(tmp_path), child.hex()],
                                   capture_output=True, timeout=15)
        assert completed.returncode == 73, completed.stderr
        assert target.exists() == (mode == 'after')
        # The old externally committed head remains unchanged even if the
        # child blob was linked. Abandoned temporary files are ignored.
        assert state.recover(tmp_path, pin(root), trust_history=[()]) == (root, root_receipt)
        assert persist(tmp_path, child, pin(child)) == target
        assert state.recover(tmp_path, pin(child), trust_history=[(), ()]) == (child, child_receipt)
        target.unlink()
    assert len(list(tmp_path.glob('.rme-*'))) == 2


def test_reclaim_abandoned_temporaries_after_process_exit(tmp_path):
    import os
    from pathlib import Path
    import subprocess
    import sys
    import textwrap
    from scientia_x import rme_state as state
    raw, receipt = advance(None, None, [node('claim', dict(dimension=2, left=[], right=[]))])
    code = textwrap.dedent('''
        import os, sys
        sys.path.insert(0, sys.argv[1])
        from scientia_x import rme_state as state
        raw = bytes.fromhex(sys.argv[3])
        real_link = os.link
        def interrupted(*args, **kwargs):
            real_link(*args, **kwargs)
            os._exit(73)
        state.os.link = interrupted
        state.persist(sys.argv[2], raw, state.pin(raw))
    ''')
    source = str(Path(state.__file__).resolve().parents[1])
    completed = subprocess.run([sys.executable, '-I', '-c', code, source,
                                str(tmp_path), raw.hex()], capture_output=True, timeout=15)
    assert completed.returncode == 73, completed.stderr
    abandoned, = tmp_path.glob('.rme-*')
    target = tmp_path / (pin(raw) + '.json')
    assert abandoned.stat().st_ino == target.stat().st_ino
    unrelated = tmp_path / '.rme-not-a-temp'
    unrelated.write_bytes(b'keep')
    symlink = tmp_path / '.rme-aaaaaaaa'
    symlink.symlink_to(target)
    fifo = tmp_path / '.rme-bbbbbbbb'
    os.mkfifo(fifo)
    with pytest.raises(ValueError, match='scan limit'):
        state.reclaim_temporaries(tmp_path, max_entries=1)
    assert abandoned.exists()
    assert state.reclaim_temporaries(tmp_path) == 1
    assert not abandoned.exists()
    assert state.reclaim_temporaries(tmp_path) == 0
    assert unrelated.read_bytes() == b'keep' and symlink.is_symlink() and fifo.exists()
    assert state.recover(tmp_path, pin(raw), trust_history=[()]) == (raw, receipt)
    for invalid in (0, True, 65537):
        with pytest.raises(ValueError):
            state.reclaim_temporaries(tmp_path, max_entries=invalid)


def test_reclaim_refuses_active_publisher(tmp_path):
    import select
    from pathlib import Path
    import subprocess
    import sys
    import textwrap
    from scientia_x import rme_state as state
    raw, receipt = advance(None, None, [node('claim', dict(dimension=2, left=[], right=[]))])
    code = textwrap.dedent('''
        import os, sys
        sys.path.insert(0, sys.argv[1])
        from scientia_x import rme_state as state
        raw = bytes.fromhex(sys.argv[3])
        real_link = os.link
        def paused(*args, **kwargs):
            print('ready', flush=True)
            if sys.stdin.readline().strip() != 'publish':
                os._exit(74)
            real_link(*args, **kwargs)
        state.os.link = paused
        state.persist(sys.argv[2], raw, state.pin(raw))
    ''')
    source = str(Path(state.__file__).resolve().parents[1])
    child = subprocess.Popen([sys.executable, '-I', '-c', code, source,
                              str(tmp_path), raw.hex()], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert select.select([child.stdout], [], [], 10)[0], 'publisher did not reach link'
        assert child.stdout.readline().strip() == 'ready'
        active, = tmp_path.glob('.rme-*')
        with pytest.raises(BlockingIOError):
            state.reclaim_temporaries(tmp_path)
        assert active.exists()
        # Shared publisher locks preserve idempotent concurrent publication.
        assert persist(tmp_path, raw, pin(raw)) == tmp_path / (pin(raw) + '.json')
        _, errors = child.communicate('publish\n', timeout=10)
        assert child.returncode == 0, errors
    finally:
        if child.poll() is None:
            child.kill()
            child.communicate(timeout=10)
    assert state.reclaim_temporaries(tmp_path) == 0
    assert state.recover(tmp_path, pin(raw), trust_history=[()]) == (raw, receipt)
    with state._store_lock(tmp_path, exclusive=True):
        with pytest.raises(BlockingIOError):
            persist(tmp_path, raw, pin(raw))
        assert not list(tmp_path.glob('.rme-*'))


def test_authenticated_checkpoint_binds_stream_epoch_history_and_ancestry(tmp_path, monkeypatch):
    from scientia_x import rme_state as state
    key, stream = b'k'*32, '1'*64  # synthetic test authority only
    claim = node('claim', dict(dimension=2, left=[], right=[]))
    proof = node('identity', {}, [claim['id']])
    root, _ = advance(None, None, [claim])
    child, receipt = advance(root, pin(root), [proof])
    fork, _ = advance(root, pin(root), [], revoked_ids=[claim['id']])
    for raw in (root, child, fork):
        persist(tmp_path, raw, pin(raw))
    ticket = state.sign_checkpoint(pin(child), stream=stream, epoch=2,
                                   trust_history=[(), ()], key=key)
    options = dict(stream=stream, minimum_epoch=2, minimum_head=pin(root),
                   trust_history=[(), ()], key=key)
    assert state.recover_authenticated(tmp_path, ticket, **options) == (child, receipt)
    with monkeypatch.context() as m:
        def forbidden(*args, **kwargs):
            raise AssertionError('unauthenticated ticket reached storage')
        m.setattr(state, 'read', forbidden)
        for bad, overrides in ((dict(ticket, head=pin(fork)), {}),
                               (dict(ticket, generation=True), {}),
                               (dict(ticket, epoch=3), {}),
                               (ticket, {'key': b'x'*32}),
                               (ticket, {'stream': '2'*64}),
                               (ticket, {'minimum_epoch': 3}),
                               (ticket, {'trust_history': [(), ('3'*64,)]})):
            with pytest.raises(ValueError):
                state.recover_authenticated(tmp_path, bad, **(options | overrides))
    signed_fork = state.sign_checkpoint(pin(fork), stream=stream, epoch=3,
                                        trust_history=[(), ()], key=key)
    with pytest.raises(ValueError, match='checkpoint'):
        state.recover_authenticated(tmp_path, signed_fork,
                                    **(options | {'minimum_head': pin(child)}))


def test_public_checkpoint_key_rotation_and_frozen_history(tmp_path, monkeypatch):
    if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
        pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
    from hashlib import sha256
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from scientia_x import rme_state as state
    seeds = (b'a'*32, b'b'*32)
    public = [Ed25519PrivateKey.from_private_bytes(s).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw) for s in seeds]
    keys = [sha256(p).hexdigest() for p in public]
    policy = {keys[0]: (public[0], 1, 2), keys[1]: (public[1], 3, 10)}
    claim = node('claim', dict(dimension=2, left=[], right=[]))
    proof = node('identity', {}, [claim['id']])
    root, _ = advance(None, None, [claim])
    child, receipt = advance(root, pin(root), [proof])
    fork, _ = advance(root, pin(root), [], revoked_ids=[claim['id']])
    for raw in (root, child, fork):
        persist(tmp_path, raw, pin(raw))
    stream = 'b'*64
    history = [[], []]
    def ticket(raw, epoch, signer):
        return state.sign_public_checkpoint(pin(raw), stream=stream, epoch=epoch,
                                            trust_history=history, private_key=seeds[signer])
    current = ticket(child, 3, 1)
    options = dict(stream=stream, floor_epoch=2, floor_head=pin(root),
                   trust_history=history, public_policy=policy)
    assert state.recover_public(tmp_path, current, **options) == (child, receipt)
    with monkeypatch.context() as m:
        m.setattr(state, 'read', lambda *_: pytest.fail('invalid authority reached storage'))
        for bad, overrides in ((ticket(child, 3, 0), {}), (ticket(child, 2, 0), {}),
                               (dict(current, signature='0'*128), {}),
                               (dict(current, generation=True), {}),
                               (current, {'floor_epoch': 4}),
                               (current, {'stream': 'c'*64}),
                               (current, {'public_policy': {keys[0]: (public[0], 1, 4), keys[1]: policy[keys[1]]}})):
            with pytest.raises(ValueError):
                state.recover_public(tmp_path, bad, **(options | overrides))
    with pytest.raises(ValueError, match='checkpoint'):
        state.recover_public(tmp_path, ticket(fork, 4, 1), **(options | {'floor_head': pin(child)}))
    original_read = state.read
    def mutate_history(directory, expected):
        history[0].append('d'*64)
        return original_read(directory, expected)
    monkeypatch.setattr(state, 'read', mutate_history)
    assert state.recover_public(tmp_path, current, **options) == (child, receipt)
    assert history[0]  # externally mutable input is not used after validation


def test_authenticated_ticket_snapshot_and_signed_epoch_floor(tmp_path, monkeypatch):
    if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
        pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
    from hashlib import sha256
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from scientia_x import rme_state as state
    claim = node('claim', dict(dimension=2, left=[], right=[]))
    raw, receipt = advance(None, None, [claim])
    persist(tmp_path, raw, pin(raw))
    key, stream = b'k'*32, '1'*64
    public = Ed25519PrivateKey.from_private_bytes(key).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    policy = {sha256(public).hexdigest(): (public, 1, 10)}
    for public_mode in (False, True):
        ticket = (state.sign_public_checkpoint(pin(raw), stream=stream, epoch=1, trust_history=[()], private_key=key)
                  if public_mode else state.sign_checkpoint(pin(raw), stream=stream, epoch=1, trust_history=[()], key=key))
        # Inject caller mutation immediately after the envelope equality test,
        # before the epoch-floor check. The signed epoch must remain binding.
        name = '_public_fields' if public_mode else '_checkpoint_fields'
        original = getattr(state, name)
        class Compared(dict):
            def __ne__(self, other):
                different = super().__ne__(other)
                ticket['epoch'] = 2
                return different
        with monkeypatch.context() as m:
            m.setattr(state, name, lambda *args, **kw: Compared(original(*args, **kw)))
            options = dict(stream=stream, trust_history=[()])
            with pytest.raises(ValueError):
                if public_mode:
                    state.recover_public(tmp_path, ticket, **options, floor_epoch=2,
                                         floor_head=pin(raw), public_policy=policy)
                else:
                    state.recover_authenticated(tmp_path, ticket, **options, minimum_epoch=2,
                                                minimum_head=pin(raw), key=key)
        assert ticket['epoch'] == 2
        if public_mode:
            fresh = state.sign_public_checkpoint(pin(raw), stream=stream, epoch=2, trust_history=[()], private_key=key)
            assert state.recover_public(tmp_path, fresh, **options, floor_epoch=2,
                                        floor_head=pin(raw), public_policy=policy) == (raw, receipt)
        else:
            fresh = state.sign_checkpoint(pin(raw), stream=stream, epoch=2, trust_history=[()], key=key)
            assert state.recover_authenticated(tmp_path, fresh, **options, minimum_epoch=2,
                                               minimum_head=pin(raw), key=key) == (raw, receipt)


def test_public_checkpoint_replays_grid_certificates_and_revocation(tmp_path):
    if not os.environ.get("CI"):  # optional dependency: skip locally, fail loudly in CI
        pytest.importorskip("cryptography", reason="needs the optional 'cryptography' package")
    from hashlib import sha256
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    from scientia_x import rme_state as state
    from scientia_x.rdte_residual_algebra import synthesize

    terms = [[[1, 2], '1'], [[2, 1], '1']]
    claim = node('claim', dict(dimension=2, left=terms, right=[]))
    result = synthesize(claim, independent=True, independent_grid_mode='auto')
    assert result['status'] == 'EXACT_COMPRESSED_REPAIR'
    certificates = result['independent_grid_nodes'][1:]
    root, _ = advance(None, None, result['original']['nodes'])
    head, checked = advance(root, pin(root), result['repair_nodes']+result['independent_grid_nodes'])
    assert all(checked['statuses'][p['id']] == 'EXACT_PROOF' for p in certificates)
    revoked, receipt = advance(head, pin(head), [], revoked_ids=[certificates[0]['id']])
    assert receipt['statuses'][certificates[0]['id']] == 'QUARANTINED'
    assert receipt['statuses'][certificates[1]['id']] == 'EXACT_PROOF'
    assert receipt['statuses'][result['original']['nodes'][-1]['id']] == 'EXACT_COUNTEREXAMPLE'
    for raw in (root, head, revoked):
        persist(tmp_path, raw, pin(raw))
    seed, stream = b'z'*32, 'f'*64
    public = Ed25519PrivateKey.from_private_bytes(seed).public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)
    policy = {sha256(public).hexdigest(): (public, 1, 3)}
    history = [(), (), ()]
    ticket = state.sign_public_checkpoint(pin(revoked), stream=stream, epoch=3,
                                          trust_history=history, private_key=seed)
    assert state.recover_public(tmp_path, ticket, stream=stream, floor_epoch=2,
                                floor_head=pin(head), trust_history=history,
                                public_policy=policy) == (revoked, receipt)
