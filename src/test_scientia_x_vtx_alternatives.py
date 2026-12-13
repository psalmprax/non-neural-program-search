"""VTX-18 synthetic calibration, transfer, and rejection controls."""

import json

import pytest

from scientia_x.vtx_alternatives import _dataset, run


def test_fresh_signed_points_and_development_only_references():
    rounds, audit = _dataset(73)
    dev = [task for group in rounds for task in group.development]
    blind = [task for group in rounds for task in group.promotion] + list(audit)
    assert all(t.evidence.reference is not None for t in dev)
    assert all(t.evidence.reference is None for t in blind)
    seen = set()
    for task in dev + blind:
        for data, size in ((task.training, 12), (task.evidence.holdout, 8)):
            points = {(r["field"], r["gain"]) for r in data.train_x}
            assert len(points) == size and seen.isdisjoint(points)
            assert len({(f > 0, g > 0) for f, g in points}) == 4
            seen.update(points)
    shift = audit[-1]
    for data, offset in ((shift.training, 7), (shift.evidence.holdout, 8)):
        assert all(y == 5*r["field"]*r["gain"] + offset for r, y in zip(data.train_x, data.train_y))


def test_replayed_transfer_and_frozen_shift_rejection():
    report = run()
    assert report["replayed"] is True
    assert report["promoted"] == report["proved_sources"] == 2
    assert report["curve"] == [1, 2, 4]
    arms = report["arms"]
    assert {k: a["solved"] for k, a in arms.items()} == {
        "baseline": 1, "routing_only": 1, "memory_only": 4, "fixed_edits": 4, "final": 4}
    for arm in arms.values():
        assert arm["anomaly_control"] == "VALIDATION_FAILED"
        assert arm["statuses"]["interference"] == "VALIDATED"
        assert arm["total"] == len(arm["statuses"]) == 4
        assert arm["coordinate_trials"] > 0
    assert run(verify=False) == {**json.loads(json.dumps(report)), "replayed": None}


def test_reject_ambiguous_settings():
    with pytest.raises(ValueError):
        run(seed=True)
    with pytest.raises(ValueError):
        run(verify="false")
