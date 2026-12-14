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
