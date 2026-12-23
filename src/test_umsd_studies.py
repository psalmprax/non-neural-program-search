"""The saved rows of the Phase 1 and Phase 2 studies agree with their registrations and summaries (no solver, no Lean)."""
import gzip
import importlib.util
import json
import os
from collections import Counter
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


def _phase1():
    with gzip.open(R1 / "proposers.jsonl.gz", "rt") as f:
        props = [json.loads(x) for x in f]
    return (json.loads((R1 / "summary.json").read_text()), [json.loads(x) for x in (R1 / "adversary.jsonl").read_text().splitlines()],
            [json.loads(x) for x in (R1 / "certified.jsonl").read_text().splitlines()], props, json.loads((R1 / "confirm.json").read_text()))


def test_phase1_summary_follows_from_the_rows():
    """Everything that can be recomputed without the laws and outcomes of the Equational Theories Project."""
    s, adv, cert, props, conf = _phase1()
    ok = {(r["arm"], r["i"], r["j"]) for r in cert if r["certified"]}
    for arm, a in s["arms"].items():
        rs = [r for r in adv if r["arm"] == arm]
        good = sum((arm, r["i"], r["j"]) in ok for r in rs)
        assert (a["pairs"], a["refuted"], a["certified"]) == (len(rs), sum(r["refuted"] for r in rs), good)
        assert a["interval95"] == A1.interval(good, len(rs))
        assert sum(a["by_level_and_size"].values()) == a["refuted"] and sum(a["status"].values()) == len(rs)
    assert s["survivors"] == [{"pair": f"E{r['i'] + 1} -> E{r['j'] + 1}", **r["reach"]} for r in adv
                              if r["arm"] == "hard_false" and not r["refuted"]]
    v2, v3 = s["proposers"]["v2"], s["proposers"]["v3"]
    for v, c in (("v2", v2), ("v3", v3)):
        assert sum(n for k, n in c.items() if k != "score") == sum(len(r[v]) for r in props)
        assert c["score"] == c["true"] - 19 * (c.get("false", 0) + c.get("false_but_finitely_true", 0))
        assert Counter({k: n for k, n in c.items() if k != "score"}) == sum((Counter(t[v]) for t in s["theories"]), Counter())
    there = [r for r in props if str(r["law"]) in conf["members"]]
    c = s["confirmation"]
    assert (c["algebras"], c["v3_laws"], c["v2_laws"]) == (len(there), sum(len(r["v3"]) for r in there), sum(len(r["v2"]) for r in there))
    assert c["v3_falsified"] == sum(map(len, conf["falsified"].values()))
    import holdout_tiers as H
    assert c["v2_falsified"] == sum(not A1.holds(H.parse_formula(f), m["table"], m["n"]) for r in there
                                    for m in [conf["members"][str(r["law"])]] for f in r["v2"])
    assert s["P1"] is (s["arms"]["true"]["refuted"] == 0 and s["true_laws_refuted_in_v3"] == 0)
    assert s["P2"] is (s["arms"]["random_false"]["certified"] >= 190)
    assert s["P3"] is (v3["score"] > v2["score"] and s["true_laws_kept"] >= 0.9) and s["true_laws_kept"] == v3["true"] / v2["true"]


def test_phase1_witnesses_match_their_digests():
    import holdout_tiers as H
    sig = H.Signature((("mul", 2),))
    for r in _phase1()[1]:
        if r["refuted"]:
            w = r["witness"]
            assert H.algebra_digest(sig, {"mul": tuple(w["structure"]["mul"])}, w["n"]) == w["digest"]


@pytest.mark.skipif(not (os.environ.get("ETP_DATA") and os.environ.get("ETP_TABLE")),
                    reason="needs the Equational Theories Project's files: ETP_DATA (folder) and ETP_TABLE (packed table)")
def test_phase1_summary_is_reproduced_from_the_laws_and_outcomes():
    laws = E.load_laws(os.path.join(os.environ["ETP_DATA"], "equations.txt"))
    out = A1.analyse(str(R1), laws, Path(os.environ["ETP_TABLE"]).read_bytes())
    assert json.loads(json.dumps(out)) == json.loads((R1 / "summary.json").read_text())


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


def test_the_model_finder_rows_support_the_reported_result():
    import magma_finder as M
    reg = json.loads((ROOT / "docs/prereg_magma_finder_001.json").read_text())
    rows = {r["name"]: r for r in map(json.loads, (ROOT / "results/magma_finder_001/rows.jsonl").read_text().splitlines())}
    laws = {"A": "x = y ◇ (z ◇ (y ◇ (y ◇ (x ◇ z))))", "B": "x = y ◇ (z ◇ (z ◇ (x ◇ (z ◇ y))))",
            "C": "x = (y ◇ (z ◇ y)) ◇ ((x ◇ y) ◇ z)", "D": "x = y ◇ (((x ◇ y) ◇ x) ◇ y)"}
    assert {k: r["law"] for k, r in rows.items()} == reg["laws"]
    assert {k: r["found"] and r["found"]["n"] for k, r in rows.items()} == {"A": 17, "B": 17, "C": 17, "D": 7, "E": None}
    for k, text in laws.items():
        x = rows[k]["found"]
        assert rows[k]["certified"] and M.holds(E.parse_law(text), x["table"], x["n"]) and A1.holds(E.parse_law(text), x["table"], x["n"])
    tried = {(q["n"], tuple(q["cycles"])): q["verdict"] for q in rows["E"]["tried"] if q["how"] == "symmetric"}
    assert Counter(tried.values()) == {"EXHAUSTED": 160, "LIMIT": 148}
    assert {c for (n, c), v in tried.items() if n == 26 and v == "LIMIT"} == {(13, 13), (1, 5, 5, 5, 5, 5), (2,) * 13}


def test_the_comparison_rows_support_the_reported_result():
    d = ROOT / "results/magma_compare_001"
    laws, rows = json.loads((d / "laws.json").read_text()), [json.loads(x) for x in (d / "rows.jsonl").read_text().splitlines()]
    assert len(laws) == len(set(laws)) == 80 and {(r["law"], r["tool"]) for r in rows} == {(i, t) for i in laws for t in ("ours", "mace4", "vampire")}
    assert len(rows) == 240
    for r in rows:
        assert not r["n"] or (r["checked"] is True and len(r["table"]) == r["n"] ** 2 and set(r["table"]) <= set(range(r["n"])))
    won = {t: {r["law"] for r in rows if r["tool"] == t and r["n"]} for t in ("ours", "mace4", "vampire")}
    assert {t: len(v) for t, v in won.items()} == {"ours": 71, "mace4": 61, "vampire": 69}
    assert won["vampire"] < won["ours"] and won["mace4"] < won["vampire"]
