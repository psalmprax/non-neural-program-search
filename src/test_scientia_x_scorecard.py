import json
from pathlib import Path
import runpy
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "discovery_scorecard.py"
MODULE = runpy.run_path(str(SCRIPT))


@pytest.fixture
def inputs(tmp_path):
    suite = ET.Element("testsuite")
    for group in MODULE["CHECKS"].values():
        for key in group:
            mod, name = key.split(".")
            ET.SubElement(suite, "testcase", classname="src.test_scientia_x_" + mod,
                          name="test_" + name + "[0]")
    junit = tmp_path / "test.xml"
    ET.ElementTree(suite).write(junit)
    rows = [dict(case="negative" if i == 9 else f"<case{i}>", arm=arm,
                 wall_us=10, cpu_us=8, peak_kib=24, queries=0,
                 status="VALIDATED" if i < n else "VALIDATION_FAILED")
            for arm, n in (("cold", 8), ("warm", 8), ("gplearn", 0)) for i in range(10)]
    return junit, dict(schema=1, cases=10, replayed=16, coverage=0.9,
                       coverage_trials=64, coverage_rows=4096, mean_width=0.08,
                       warm_wins=0, cold_wins=0, rows=rows)


def test_cli_writes_both_formats_and_returns_failed_gate(inputs, tmp_path):
    junit, result = inputs
    summary = tmp_path / "summary.json"
    output = tmp_path / "score"
    for success in (True, False):
        if not success:
            result["rows"][0]["queries"] = 1
        summary.write_text(json.dumps(result))
        run = subprocess.run([sys.executable, str(SCRIPT), "--junit", str(junit),
                              "--results", str(summary), "--output", str(output)], check=False)
        assert run.returncode == int(not success)
        report = json.loads(output.with_suffix(".json").read_text())
        assert len(report["gates"]) == 10 and report["passed"] == success
        assert report["profile"]["warm"]["wall_us"] == 100
        assert report["profile"]["warm"]["peak_kib"] == 24
        html = output.with_suffix(".html").read_text(encoding="utf-8")
        assert "&lt;case0&gt;" in html and "<case0>" not in html


@pytest.mark.parametrize("reason", ["missing", "skipped", "errors", "failure", "error"])
def test_regression_evidence_required(inputs, reason):
    junit, result = inputs
    suite = ET.parse(junit).getroot()
    if reason == "errors":
        suite.set("errors", "1")
    elif reason == "missing":
        suite.remove(suite[0])
    else:
        ET.SubElement(suite[0], reason)
    ET.ElementTree(suite).write(junit)
    assert not MODULE["scorecard"](junit, result)["passed"]


@pytest.mark.parametrize("reason", ["coverage", "coverage_trials", "coverage_rows", "mean_width",
                                    "replayed", "warm_wins", "cold_wins",
                                    "deadline", "incomplete"])
def test_paired_trial_evidence_required(inputs, reason):
    junit, result = inputs
    rows = result["rows"]
    if reason == "deadline":
        rows[0]["wall_us"] = 10_000_001
    elif reason == "incomplete":
        rows.pop()
    else:
        result[reason] = 1 if reason.endswith("_wins") else 0
    assert not MODULE["scorecard"](junit, result)["passed"]


@pytest.mark.parametrize("arm", ["cold", "warm"])
def test_improvement_by_either_arm_preserves_transfer_gate(inputs, arm):
    junit, result = inputs
    result["rows"][8 if arm == "cold" else 18]["status"] = "VALIDATED"
    result[arm + "_wins"] = 1
    result["replayed"] = 17
    assert MODULE["scorecard"](junit, result)["passed"]


@pytest.mark.parametrize("arm", ["cold", "warm"])
@pytest.mark.parametrize("negative", [True, False])
def test_both_arms_require_eight_solves_and_negative_rejection(inputs, arm, negative):
    junit, result = inputs
    rows = [r for r in result["rows"] if r["arm"] == arm]
    rows[9 if negative else 0]["status"] = "VALIDATED" if negative else "VALIDATION_FAILED"
    winner = arm if negative else ("warm" if arm == "cold" else "cold")
    result[winner + "_wins"] = 1
    result["replayed"] = 17 if negative else 15
    gates = MODULE["scorecard"](junit, result)["gates"]
    assert [g["name"] for g in gates if not g["passed"]] == ["Correctness"]


def test_transfer_requires_library_specific_evidence_even_when_tied(inputs):
    junit, result = inputs
    suite = ET.parse(junit).getroot()
    suite.remove(next(t for t in suite if "verified_operation_transfer" in t.get("name")))
    ET.ElementTree(suite).write(junit)
    gates = MODULE["scorecard"](junit, result)["gates"]
    assert [g["name"] for g in gates if not g["passed"]] == ["Transfer"]


@pytest.mark.parametrize("bad_row", [{"cpu_us": -1}, {"status": "ERROR"}, {"case": "<case1>"}])
def test_reject_invalid_trials(inputs, bad_row):
    junit, result = inputs
    result["rows"][0].update(bad_row)
    with pytest.raises(ValueError):
        MODULE["scorecard"](junit, result)


def split_legacy_report(junit, tmp_path):
    suite = ET.parse(junit).getroot()
    legacy = ET.Element("testsuite")
    for case in list(suite):
        if case.get("classname", "").endswith("isolation_resources"):
            suite.remove(case)
            legacy.append(case)
    second = tmp_path / "legacy.xml"
    ET.ElementTree(suite).write(junit)
    ET.ElementTree(legacy).write(second)
    return second


def test_separate_resource_reports_preserve_all_gates(inputs, tmp_path):
    junit, result = inputs
    baseline = MODULE["scorecard"](junit, result)
    legacy = split_legacy_report(junit, tmp_path)
    assert not MODULE["scorecard"](junit, result)["passed"]
    assert MODULE["scorecard"]([junit, legacy], result) == baseline
    summary = tmp_path / "summary.json"
    summary.write_text(json.dumps(result))
    out = tmp_path / "split-score"
    run = subprocess.run([sys.executable, str(SCRIPT), "--junit", str(junit),
                          "--junit", str(legacy), "--results", str(summary),
                          "--output", str(out)], capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert json.loads(out.with_suffix(".json").read_text())["passed"]


@pytest.mark.parametrize("reason", ["failure", "error", "skipped", "aggregate"])
def test_failed_legacy_report_cannot_be_masked_by_passing_copy(inputs, tmp_path, reason):
    junit, result = inputs
    # Keep an original passing copy of all keys, then add a separate report
    # containing a failing or skipped variant of a mandatory resource check.
    root = ET.Element("testsuite")
    case = ET.SubElement(root, "testcase", classname="test_scientia_x_isolation_resources",
                         name="test_cpu_limit_stops_busy_worker_and_records_usage")
    if reason == "aggregate":
        root.set("errors", "1")
    else:
        ET.SubElement(case, reason)
    other = tmp_path / "bad.xml"
    ET.ElementTree(root).write(other)
    assert not MODULE["scorecard"]([junit, other], result)["passed"]


def test_repeated_or_empty_junit_rejected(inputs, tmp_path):
    junit, result = inputs
    empty = tmp_path / "empty.xml"
    empty.write_text("<testsuite/>")
    for paths in ([], [junit, junit], [junit, empty]):
        with pytest.raises(ValueError):
            MODULE["scorecard"](paths, result)
