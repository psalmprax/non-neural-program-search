"""The saved rows of the Phase 1 and Phase 2 studies agree with their registrations and summaries (no solver, no Lean)."""
import gzip
import importlib.util
import json
from pathlib import Path

import pytest

import etp_laws as E

ROOT = Path(__file__).resolve().parent.parent
R1, R2 = ROOT / "results/umsd_holdout_001", ROOT / "results/umsd_definitions_001"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


A1 = _load("umsd_holdout_analyse", "scripts/umsd_holdout/analyse_001.py")
A2 = _load("umsd_definitions_analyse", "scripts/umsd_definitions/analyse_001.py")


@pytest.mark.parametrize("study,rows,head", [("holdout", R1, "sample.json"), ("definitions", R2, "corpora.json")])
def test_the_run_used_the_registered_code(study, rows, head):
    reg = json.loads((ROOT / f"docs/prereg_umsd_{study}_001.json").read_text())
    assert json.loads((rows / head).read_text())["code_sha256"] == reg["code_sha256"]


def test_phase1_summary_matches_the_rows():
    s = json.loads((R1 / "summary.json").read_text())
    adv = [json.loads(x) for x in (R1 / "adversary.jsonl").read_text().splitlines()]
    cert = {(r["arm"], r["i"], r["j"]) for r in map(json.loads, (R1 / "certified.jsonl").read_text().splitlines()) if r["certified"]}
    for arm, a in s["arms"].items():
        rs = [r for r in adv if r["arm"] == arm]
        assert (a["pairs"], a["refuted"]) == (len(rs), sum(r["refuted"] for r in rs))
        assert a["certified"] == sum((arm, r["i"], r["j"]) in cert for r in rs)
    with gzip.open(R1 / "proposers.jsonl.gz", "rt") as f:
        props = [json.loads(x) for x in f]
    for v in ("v2", "v3"):
        assert sum(n for k, n in s["proposers"][v].items() if k != "score") == sum(len(r[v]) for r in props)


def test_phase1_witness_tables_are_well_formed():
    for r in map(json.loads, (R1 / "adversary.jsonl").read_text().splitlines()):
        if r["refuted"]:
            w = r["witness"]
            assert len(w["structure"]["mul"]) == w["n"] ** 2 and all(0 <= x < w["n"] for x in w["structure"]["mul"])


def test_phase2_summary_is_reproduced():
    assert json.loads(json.dumps(A2.analyse(str(R2)))) == json.loads((R2 / "summary.json").read_text(encoding="utf-8"))


def test_interval_against_known_values():
    assert A1.interval(200, 200) == [0.9817, 1.0]
    assert A1.interval(0, 60) == [0.0, 0.0596]
    assert A1.interval(50, 60) == [0.7148, 0.9171]


def test_second_evaluator():
    comm, assoc = E.parse_law("x ◇ y = y ◇ x"), E.parse_law("x ◇ (y ◇ z) = (x ◇ y) ◇ z")
    left_zero, implication = [0, 0, 1, 1], [1, 1, 0, 1]
    assert not A1.holds(comm, left_zero, 2) and A1.holds(assoc, left_zero, 2)
    assert not A1.holds(assoc, implication, 2)
