"""VTX-II decisions concern a pinned quantitative endpoint only."""

from copy import deepcopy
import json
from pathlib import Path
import runpy
import subprocess
import sys

import pytest

from scientia_x import vtx


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "bench_vtx_ii.py"
bench = runpy.run_path(str(SCRIPT))
example = bench["example"]


def evaluate(plan, rows):
    return vtx.assess(plan, rows, expected_plan_digest=vtx.pin(plan))


@pytest.mark.parametrize("kind", ["energy", "force", "clock"])
@pytest.mark.parametrize(("scenario", "expected"), [
    ("artifact", "CONVENTIONALLY_EXPLAINED"), ("injection", "SUPPORTED"),
    ("null", "REFUTED"), ("borderline", "UNRESOLVED"), ("bad_sham", "UNRESOLVED"),
    ("bad_calibration", "UNRESOLVED"), ("disagreement", "UNRESOLVED"),
])
def test_control_matrix(kind, scenario, expected):
    plan, rows = example(kind, scenario)
    report = evaluate(plan, rows)
    assert report["endpoint_status"] == expected
    assert report["mechanism_status"] == "UNRESOLVED"
    assert vtx.verify(plan, rows, report, expected_plan_digest=vtx.pin(plan),
                      expected_report_digest=vtx.digest(report))


def test_changed_plan_report_and_data_are_rejected():
    plan, rows = example("energy")
    commitment = vtx.pin(plan)
    report = evaluate(plan, rows)
    digest = vtx.digest(report)
    with pytest.raises(ValueError, match="digest"):
        vtx.assess(dict(plan, minimum=5), rows, expected_plan_digest=commitment)
    wrong = dict(report, endpoint_status="REFUTED")
    for claimed in (digest, vtx.digest(wrong)):
        assert not vtx.verify(plan, rows, wrong, expected_plan_digest=commitment,
                              expected_report_digest=claimed)
    rows[0]["active"]["stored_J"][-1] += 1
    assert not vtx.verify(plan, rows, report, expected_plan_digest=commitment,
                          expected_report_digest=digest)


@pytest.mark.parametrize("flag", ["blinded", "randomized", "complete"])
def test_failed_controls_block_positive_outcomes(flag):
    plan, rows = example("force")
    rows[1][flag] = False
    result = evaluate(plan, rows)
    assert result["endpoint_status"] == "UNRESOLVED" and "missing_" + flag in result["issues"]


def test_missing_or_reused_evidence_is_not_replication():
    plan, rows = example("force")
    for partial in (rows[:1], []):
        result = evaluate(plan, partial)
        assert result["endpoint_status"] == "UNRESOLVED"
        assert "missing_registered_lab" in result["issues"]
    for field in ("source", "calibration"):
        changed = deepcopy(rows)
        changed[0][field] = changed[1][field]
        assert "reused_" + field in evaluate(plan, changed)["issues"]
    with pytest.raises(ValueError, match="duplicate lab"):
        evaluate(plan, [rows[0], rows[0]])
    for field in ("active", "sham"):
        rows[1][field] = {k: float(v) for k, v in rows[0][field].items()}
    assert "reused_trace" in evaluate(plan, rows)["issues"]


def test_units_direction_timing_and_roundoff():
    plan, rows = example("energy")
    for changes in (dict(unit="W"), dict(direction=True), dict(minimum=0.1), dict(margin=0),
                    dict(labs=["a", "A"]), dict(kind="acceleration"), dict(minimum=float("nan"))):
        with pytest.raises(ValueError):
            evaluate(dict(plan, **changes), rows)
    rows[0]["sham"]["time_s"] = [0, 0.5, 1]
    with pytest.raises(ValueError, match="same time grid"):
        evaluate(plan, rows)
    plan, rows = example("clock")
    assert evaluate(dict(plan, direction=-1), rows)["endpoint_status"] == "REFUTED"
    rows[0]["sham"]["observed_fraction"] = 1e-3
    rows[0]["sham"]["sensitivity_per_V_m"] = 1e-3
    rows[0]["sham"]["delta_E_V_m"] = 1
    # Nominal cancellation alone cannot support margins below floating point precision.
    assert evaluate(dict(plan, margin=1e-22), rows)["endpoint_status"] == "UNRESOLVED"


def test_aging_analysis_keeps_markers_and_cohorts_separate():
    plan, rows = example("aging")
    result = evaluate(plan, rows)
    assert result["results"]["CALERIE"]["interval"] == [0.09, 0.41]
    assert result["endpoint_status"] == "UNRESOLVED"
    with pytest.raises(ValueError, match="aggregate"):
        evaluate(dict(plan, origin="site"), rows)
    with pytest.raises(ValueError, match="endpoints"):
        evaluate(plan, [dict(rows[0], endpoint="different")])
    with pytest.raises(ValueError, match="interval"):
        evaluate(plan, [dict(rows[0], upper95=-0.3)])
    repeated = dict(rows[0], lab="second", source="https://example.org/reanalysis")
    result = evaluate(dict(plan, labs=["CALERIE", "second"]), rows+[repeated])
    assert result["issues"] == ["reused_cohort"] and result["endpoint_status"] == "UNRESOLVED"


def test_published_comparisons_keep_correct_units():
    published = bench["published"]()
    assert published["clock"]["difference_in_uncertainties"] == pytest.approx(0.312, abs=0.001)
    assert published["force"]["photon_benchmark_nN"] == pytest.approx(36.69, abs=0.01)
    assert published["energy"]["hypothetical_swap_bias"] == pytest.approx(0.04202, abs=0.00001)
    included = {k: r["results"]["CALERIE"]["includes_zero"] for k, r in published["aging"].items()}
    assert included == {"PC PhenoAge": True, "PC GrimAge": True, "DunedinPACE": False}


def test_cli_round_trip_and_rejection(tmp_path):
    def execute(*args, check=True):
        return subprocess.run([sys.executable, str(SCRIPT), *args], check=check, text=True,
                              capture_output=True, timeout=30)

    folder = tmp_path / "study"
    execute("example", "energy", folder)
    plan, records, output = (folder / f"{n}.json" for n in ("plan", "records", "report"))
    key = execute("pin", plan).stdout.strip()
    result = execute("assess", plan, records, "--plan-digest", key)
    output.write_text(result.stdout)
    assert json.loads(result.stdout)["endpoint_status"] == "SUPPORTED"
    assert json.loads(execute("verify", plan, records, output, "--plan-digest", key,
                              "--report-digest", result.stderr.strip()).stdout)["verified"]
    records.write_text('[{"lab":"A","lab":"B"}]')
    assert execute("assess", plan, records, "--plan-digest", key, check=False).returncode != 0


def test_clock_channel_swap_discriminates_readout_and_device():
    plan, rows = example("clock")
    for record in rows:
        record["swap"]["reversed_residual"] *= -1
    result = evaluate(plan, rows)
    assert result["endpoint_status"] == "UNRESOLVED"
    assert result["issues"] == ["readout_bias_or_imprecise_swap"]
    for row in result["results"].values():
        assert abs(row["swap"]["device"]) < 1e-30
        assert row["swap"]["readout_bias"] > plan["minimum"]
    del rows[0]["swap"]
    with pytest.raises(ValueError, match="swap"):
        evaluate(plan, rows)


def test_large_stored_energy_cancellation_abstains():
    plan, rows = example("energy")
    rows[0]["sham"]["stored_J"] = [1e20]*3
    assert "sham_outside_margin" in evaluate(plan, rows)["issues"]
