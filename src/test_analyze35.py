"""Study 35's registered analysis (src/analyze35.py) on made-up rows."""
import math

import analyze35 as an


def row(name, s, arms, source, props=None, eng_cpu=1.0, repair=None):
    props = props if props is not None else [{"i": 0, "parsed": True, "refused": False, "ran": True, "fits": True,
                                              "passes": source == "checked1", "right": arms["L1"], "ptok": 100,
                                              "ctok": 50, "sec": 2.0, "err": None, "finish": "stop"}]
    return {"name": name, "set": s, "arms": arms, "source": source, "props": props,
            "engine": {"cpu": eng_cpu, "fits": arms["E"], "passes": arms["E"], "right": arms["E"], "err": None},
            "repair": repair}


def test_exact_mcnemar():
    assert an.mcnemar([True] * 5, [False] * 5) == (5, 0, 0.0625)
    assert an.mcnemar([True] * 6 + [False], [False] * 6 + [True]) == (6, 1, 2 * (1 + 7) / 2 ** 7)
    assert an.mcnemar([True, False], [True, False]) == (0, 0, 1.0)


def test_holm_steps_down():
    v = an.holm({"P1": (True, 0.001), "P2": (True, 0.04)})
    assert v == {"P1": "pass", "P2": "pass"}
    v = an.holm({"P1": (True, 0.03), "P2": (True, 0.04)})
    assert v == {"P1": "inconclusive", "P2": "inconclusive"}
    v = an.holm({"P1": (False, 0.001), "P2": (True, 0.2)})
    assert v == {"P1": "H behind", "P2": "inconclusive"}


def test_wilson():
    lo, hi = an.wilson(60, 60)
    assert math.isclose(lo, 0.9398, abs_tol=1e-4) and hi == 1.0
    assert an.wilson(0, 0) == [None, None]


def test_summary_on_made_up_rows():
    rows = []
    for i in range(38):
        rows.append(row(f"b{i}", "bustle", {"L1": True, "LC": True, "H": True, "E": i % 2 == 0}, "checked1"))
    for i in range(89):
        if i < 8:     # no proposal passes, the engine's program answers right
            props = [{"i": j, "parsed": True, "refused": False, "ran": True, "fits": False, "passes": False,
                      "right": False, "ptok": 100, "ctok": 50, "sec": 2.0, "err": None, "finish": "stop"} for j in range(5)]
            rows.append(row(f"s{i}", "sygus", {"L1": False, "LC": False, "H": True, "E": True}, "engine", props=props))
        else:
            rows.append(row(f"s{i}", "sygus", {"L1": True, "LC": True, "H": True, "E": False}, "checked1"))
    res = an.summarize({"rows": rows})
    assert res["check"]["complete"] and res["n"] == 127
    assert res["arms"]["H"]["right"] == 127 and res["arms"]["L1"]["right"] == 119
    assert res["primary"]["P1"]["H_only"] == 8 and res["primary"]["P1"]["L1_only"] == 0
    assert res["primary"]["P1"]["verdict"] == "pass" and res["primary"]["P2"]["verdict"] == "pass"
    assert res["proposals"]["calls"] == 119 + 8 * 5
    assert res["cost"]["L1"]["prompt_tokens"] == 127 * 100
    assert res["cost"]["H"]["engine_cpu_s"] == 8.0
    assert res["checked_answers"]["answered"] == 127 and res["checked_answers"]["precision"] == 1.0
    assert res["sources"]["engine"] == {"tasks": 8, "right": 8}


def test_incomplete_runs_are_flagged():
    res = an.summarize({"rows": [row("b0", "bustle", {"L1": True, "LC": True, "H": True, "E": True}, "checked1")]})
    assert not res["check"]["complete"]
