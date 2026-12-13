"""Distinguish mathematical checks, simulations and measured clock controls."""

from importlib.util import find_spec
from pathlib import Path
import runpy

import pytest


pilot = runpy.run_path(str(Path(__file__).resolve().parents[1] / "scripts" / "bench_vtx.py"))


@pytest.fixture(scope="module")
def result():
    return pilot["run"]()


def test_period_identity_and_control(result):
    photon = result["photon"]
    assert photon["identity"] == "VERIFIED_EQUIVALENT" and photon["dimensional_check"]
    assert photon["doubled_h_control"] == "NOT_EQUIVALENT"
    left, right = photon["same_oscillator"]
    assert left["period_s"] == right["period_s"]
    assert left["elapsed_s"] != right["elapsed_s"]
    # Independent witness to failure of ET=2h for an oscillation with fT=1.
    h, f, period = 3, 2, 0.5
    assert (h*f)*period == h != 2*h


def test_recover_normalized_field_and_reject_bad_evidence(result):
    field = result["synthetic_field"]
    assert field["replayed"] and field["proof"] and field["status"] == "VALIDATED"
    assert (field["direction"], field["power"]) == ([1, 1], 2)
    assert field["offset_control"] == "VALIDATION_FAILED"
    assert result["synthetic_balance"]["power_balance"] == "VERIFIED_EQUIVALENT"
    assert result["synthetic_balance"]["ignoring_dissipation"] == "NOT_EQUIVALENT"
    assert set(result["site_claims"].values()) == {"UNRESOLVED_NO_SITE_DATA"}
    assert result["synthetic_apedp"] is result["acoustic_surrogate"] is None


def test_clock_scales_and_conditional_decisions(result):
    clock = result["published_clock_control"]
    assert clock["predicted_per_mm"] == pytest.approx(-1.09e-19, rel=0.005, abs=0)
    assert [r["residual_in_uncertainties"] for r in clock["comparisons"]] == pytest.approx(
        [0.483, -0.699], abs=0.001)
    scales = result["conventional_scales"]
    assert scales["absorbed_force_N_per_W"] == pytest.approx(3.33564e-9, rel=1e-6, abs=0)
    assert scales["einstein_source_per_J_m3_m_inverse2"] == pytest.approx(2.077e-43, rel=0.001, abs=0)
    planner = result["declared_planner"]
    assert planner["low_cost"]["action"] == "proxy"
    assert planner["low_cost"]["expected_loss"] == (16, 1)
    assert planner["high_cost"]["proxy_option_value"] == (0, 1)


def test_acoustic_model_against_cylinder_and_length_scaling():
    pytest.importorskip("scipy")
    results = pilot["geometry"]()
    for row in results.values():
        assert row["relative_grid_change"] < 0.01
        assert row["cylinder_relative_error"] < 0.001
    assert results["national_register"]["fine_hz"] > results["huntington"]["fine_hz"]
    mode = pilot["mode"]
    assert mode(3, 4, 24) == pytest.approx(2*mode(6, 8, 24), rel=1e-8)


@pytest.mark.skipif(find_spec("apedp_dyn") is None, reason="external APEDP checkout required")
def test_apedp_discovers_coupling():
    fit = pilot["apedp_wave"]()
    assert fit["selected"] == "coupled"
    full, control = fit["models"]["coupled"], fit["models"]["uncoupled"]
    assert full["passed"] and not control["passed"]
    assert full["holdout_rmse"] < control["holdout_rmse"]
