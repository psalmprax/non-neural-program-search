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
    rows = [dict(case=f"<case{i}>", arm=arm, wall_us=10, cpu_us=8, peak_kib=24, queries=0,
                 status="VALIDATED" if i < n else "VALIDATION_FAILED")
            for arm, n in (("cold", 4), ("warm", 5), ("gplearn", 0)) for i in range(10)]
    return junit, dict(schema=1, cases=10, replayed=9, coverage=0.9,
                       coverage_trials=64, coverage_rows=4096, mean_width=0.08,
                       warm_wins=1, cold_wins=0, rows=rows)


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
                                    "deadline", "incomplete", "cold", "warm", "tied"])
def test_paired_trial_evidence_required(inputs, reason):
    junit, result = inputs
    rows = result["rows"]
    if reason == "deadline":
        rows[0]["wall_us"] = 10_000_001
    elif reason == "incomplete":
        rows.pop()
    elif reason in ("warm", "cold"):
        rows[10 if reason == "warm" else 0]["status"] = "VALIDATION_FAILED"
    elif reason == "tied":
        rows[4]["status"] = "VALIDATED"
        result.update(replayed=10, warm_wins=0)
    else:
        result[reason] = 2 if reason == "cold_wins" else 0
    assert not MODULE["scorecard"](junit, result)["passed"]


@pytest.mark.parametrize("bad_row", [{"cpu_us": -1}, {"status": "ERROR"}, {"case": "<case1>"}])
def test_reject_invalid_trials(inputs, bad_row):
    junit, result = inputs
    result["rows"][0].update(bad_row)
    with pytest.raises(ValueError):
        MODULE["scorecard"](junit, result)
