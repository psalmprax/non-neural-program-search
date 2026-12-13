from itertools import combinations
import json

import numpy as np
import pytest

from scientia_x.latent_geometry import _block, _driver, analyze


EDGES = tuple((j, j+1) for j in range(7))
LOADINGS = np.array([.88, -.8, .91, -.76, -.86, .67, .94, .72])


def generate(seed, family, size=8192):
    rng = np.random.default_rng(seed)
    x = rng.normal(0, .45, (size, 8))
    drive = rng.normal(size=size)
    if family in ("latent", "combined", "two"):
        x += drive[:, None] * LOADINGS
    if family in ("local", "combined"):
        for i, j in EDGES:
            x[:, (i, j)] += rng.normal(0, .67, (size, 1))
    if family == "two":
        x += rng.normal(size=(size, 1)) * np.array([-.57, .98, .17, .89, -.42, .51, -.93, .74])
    return x, drive


@pytest.mark.parametrize("family", ["independent", "local", "latent", "combined"])
def test_distinguishes_covariance_families(family):
    x, _ = generate(2, family)
    out = analyze(x[:5700], x[5700:], EDGES)
    assert out["status"] == "VALIDATED" and out["family"] == family
    assert out["cost"]["holdout_evaluations"] == 1
    assert out["cost"]["rows"] == [3800, 1900, 2492]
    assert out["cost"]["candidates"] == 4
    json.dumps(out, allow_nan=False)
    fit = out["fit"]
    if family in ("latent", "combined"):
        actual = np.multiply(fit["scale"], fit["loadings"])
        np.testing.assert_allclose(actual, LOADINGS, atol=.09)
    residual = np.array(fit["covariance"]) - np.outer(fit["loadings"], fit["loadings"])
    assert np.linalg.eigvalsh(residual)[0] >= -1e-9
    for a, b in combinations(range(8), 2):
        if (a, b) not in EDGES:
            assert residual[a, b] == 0


def test_measured_common_input_and_hidden_factor_are_observationally_confounded():
    x, u = generate(5, "combined")
    out = analyze(x[:5700], x[5700:], EDGES, shared_input=u[:5700], holdout_input=u[5700:])
    assert out["status"] == "UNRESOLVED" and out["family"] is None
    assert out["reason"] == "shared_input_confound"
    assert out["cost"]["holdout_evaluations"] == 0
    other = np.random.default_rng(16).normal(size=len(x))
    unrelated = analyze(x[:5700], x[5700:], EDGES,
                        shared_input=other[:5700], holdout_input=other[5700:])
    assert unrelated["family"] == "combined"


def test_second_factor_breaks_non_neighbor_products():
    x, _ = generate(4, "two")
    out = analyze(x[:5700], x[5700:], EDGES)
    assert out["status"] == "OBSTRUCTED"
    assert out["evidence"]["tetrad"]["gap"] > .2
    assert out["evidence"]["combined"]["reason"] == "inconsistent_signs"
    assert out["cost"]["holdout_evaluations"] == 0


@pytest.mark.parametrize("geometry", ["bipartite", "disconnected", "complete"])
def test_geometry_needs_both_magnitude_rank_and_sign_connectivity(geometry):
    # Local edges inside the two halves leave only a bipartite complement.
    pairs = list(combinations(range(8), 2))
    edges = [e for e in pairs if geometry == "complete" or
             ((e[0] < 4) == (e[1] < 4)) == (geometry == "bipartite")]
    x, _ = generate(7, "latent")
    out = analyze(x[:5700], x[5700:], edges)
    assert out["status"] == "UNRESOLVED" and out["reason"] == "underidentified_geometry"
    if geometry == "disconnected":
        assert out["evidence"]["rank"] == 8 and not out["evidence"]["connected"]
    else:
        assert out["evidence"]["rank"] < 8


def test_holdout_shift_cannot_change_training_choice():
    x, _ = generate(4, "latent")
    changed, _ = generate(6, "local")
    good = analyze(x[:5700], x[5700:], EDGES)
    bad = analyze(x[:5700], changed[5700:], reversed(EDGES))
    assert bad["status"] == "OBSTRUCTED" and bad["reason"] == "frozen_holdout_mismatch"
    assert bad["fit"] == good["fit"] and bad["scores"] == good["scores"]
    assert bad["evidence"]["sha256"] != good["evidence"]["sha256"]
    assert bad["cost"]["holdout_evaluations"] == 1


def test_increments_never_bridge_split_boundaries():
    x, _ = generate(3, "local")
    series = x.cumsum(axis=0)
    series[3800:] += 1e5
    series[5700:] -= 1e7
    out = analyze(series[:5700], series[5700:], EDGES, increments=True)
    assert out["family"] == "local"
    assert out["cost"]["rows"] == [3799, 1899, 2491]


def test_bounded_inputs_and_disjoint_blocks():
    x, _ = generate(11, "latent")
    with pytest.raises(ValueError, match="overlapping"):
        analyze(x[:5700], x[5000:].copy(), EDGES)
    with pytest.raises(ValueError, match="bounded"):
        analyze(x[:500], x[5700:], EDGES)
    with pytest.raises(ValueError, match="unique"):
        analyze(x[:5700], x[5700:], [*EDGES, (1, 0)])
    x[:, 1] = 2.
    assert analyze(x[:5700], x[5700:], EDGES)["reason"] == "degenerate_sensor"
    x[-1, 1] = np.nan
    with pytest.raises(ValueError, match="measurement"):
        analyze(x[:5700], x[5700:], EDGES)


def test_training_covariance_drift_vetoes_apparent_independence():
    rng = np.random.default_rng(42)
    shared = rng.normal(size=(4096, 1))
    early = np.sqrt(.9)*shared + np.sqrt(.1)*rng.normal(size=(4096, 4))
    late = rng.normal(size=(2048, 4))
    holdout = rng.normal(size=(1024, 4))
    out = analyze(np.vstack([early, late]), holdout, [])
    assert out["status"] == "OBSTRUCTED" and out["reason"] == "training_covariance_drift"
    assert out["family"] is None and not out["evidence"]["stationarity"]["accepted"]
    assert out["cost"]["holdout_evaluations"] == 0


def test_detects_copied_rows_anywhere_and_aliasing_before_conversion():
    rng = np.random.default_rng(42)
    x = rng.normal(size=(6144, 4))
    holdout = np.vstack([rng.normal(size=(16, 4)), x[-512:]])
    with pytest.raises(ValueError, match="overlapping"):
        analyze(x, holdout, [])
    x[10, 0] = 0.
    holdout = rng.normal(size=(256, 4))
    holdout[-1] = x[10]
    holdout[-1, 0] = -0.
    with pytest.raises(ValueError, match="overlapping"):
        analyze(x, holdout, [])
    # Slices alias two columns without a single identical row.
    view = rng.normal(size=(1200, 6)).astype(np.float32)
    with pytest.raises(ValueError, match="overlapping"):
        analyze(view[:800, :4], view[500:900, 2:], [])


def test_bounds_checked_before_array_materialization(monkeypatch):
    oversized = np.broadcast_to(0., (32769, 4))
    with monkeypatch.context() as patch:
        patch.setattr(np, "asarray", lambda *_: pytest.fail("unexpected conversion"))
        with pytest.raises(ValueError, match="bounded"):
            _block(oversized, 768)
        with pytest.raises(ValueError, match="bounded"):
            _block([[0.]*4]*767 + [[0.]*25], 768)
        with pytest.raises(ValueError, match="bounded"):
            _driver(oversized[:, 0], 1024)
        with pytest.raises(ValueError, match="bounded"):
            _driver([[0.]]*1024, 1024)
