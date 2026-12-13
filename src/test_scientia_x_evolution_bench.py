from pathlib import Path
import runpy

import pytest

from scientia_x.discovery import _execute
from scientia_x.rdte import design


dataset = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" /
                            "bench_representation_evolution.py"))["dataset"]


@pytest.mark.parametrize("seed", [314159, 71])
def test_recursive_curriculum_has_fresh_evidence_and_exact_development_maps(seed):
    rounds, audit = dataset(seed)
    assert (rounds, audit) == dataset(seed)
    assert len(rounds) == 5 and len(audit) == 11
    first = rounds[0].development[0].training
    assert tuple(tuple(row.values()) for row in first.train_x) == design(2)
    previous = None
    for group in rounds:
        learn, control = group.development
        reference = learn.evidence.reference
        assert reference and control.evidence.reference is None
        if previous is not None:
            assert reference[1][1] == previous
        previous = reference
        assert all(t.evidence.reference is None for t in group.promotion)
    assert all(t.evidence.reference is None for t in audit)

    ids, points = set(), set()
    for task in [*(t for g in rounds for t in g.development + g.promotion), *audit]:
        assert len(task.training.train_x) >= 8
        for split in (task.training, task.evidence.holdout):
            assert split.problem_id not in ids
            ids.add(split.problem_id)
            for name in split.variable_names:
                assert len({r[name] for r in split.train_x}) > 1
            for row, y in zip(split.train_x, split.train_y):
                key = tuple(row.values())
                assert key not in points
                points.add(key)
                assert y.is_integer() and abs(y) < 2**53
                if task.evidence.reference is not None:
                    assert _execute(task.evidence.reference, row) == y


@pytest.mark.parametrize("invalid", [False, 0, 6])
def test_generation_bound(invalid):
    with pytest.raises(ValueError):
        dataset(generations=invalid)
