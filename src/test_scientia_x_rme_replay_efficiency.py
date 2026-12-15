"""Recurrent replay must preserve proof work and avoid redundant decoding."""
import json

import pytest
from scientia_x import rme_state as state
from scientia_x.reasoning_graph import node


def _chain(length=8):
    previous, parent, snapshots = None, None, []
    for i in range(length):
        claim = node('claim', dict(dimension=1, left=[[[0], str(i+1)]],
                                  right=[[[0], str(i+1)]]))
        proof = node('identity', {}, [claim['id']])
        previous, receipt = state.advance(previous, parent, [claim, proof])
        parent = state.pin(previous)
        snapshots.append(previous)
    return snapshots, receipt


def test_direct_replay_decodes_each_snapshot_once(monkeypatch):
    snapshots, expected = _chain()
    load = state.load
    visits = []

    def recorded(raw, pin):
        visits.append(pin)
        return load(raw, pin)

    monkeypatch.setattr(state, 'load', recorded)
    assert state.replay_chain(snapshots, state.pin(snapshots[-1]),
                              trust_history=[()]*len(snapshots)) == expected
    assert visits == [state.pin(raw) for raw in snapshots]


def test_replay_recomputes_transition_and_refuses_forged_accounting():
    snapshots, receipt = _chain()
    head = json.loads(snapshots[-1])
    head['work'] += 1
    head['total_work'] += 1
    forged = state._json(head)
    # The envelope remains structurally valid but its claimed transition work is false.
    state.load(forged, state.pin(forged))
    with pytest.raises(ValueError, match='transition replay mismatch'):
        state.replay_chain(snapshots[:-1]+[forged], state.pin(forged),
                           trust_history=[()]*len(snapshots))
    assert state.replay_chain(snapshots, state.pin(snapshots[-1]),
                              trust_history=[()]*len(snapshots)) == receipt


def test_recovery_rechecks_final_head_before_returning(tmp_path, monkeypatch):
    snapshots, receipt = _chain(2)
    for raw in snapshots:
        state.persist(tmp_path, raw, state.pin(raw))
    head = state.pin(snapshots[-1])
    assert state.recover(tmp_path, head, trust_history=[(), ()]) == (snapshots[-1], receipt)
    # Inject a different valid snapshot at the replay return boundary.
    monkeypatch.setattr(state, '_replay_iter', lambda *args, **kwargs: (snapshots[0], receipt))
    with pytest.raises(ValueError, match='replayed head commitment mismatch'):
        state.recover(tmp_path, head, trust_history=[(), ()])
