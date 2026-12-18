"""Study 34 part 3's proposer run, with a fake model: no network, canned answers."""
import sys

import pytest

import llm_repair34 as lr

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="restricted runner needs Linux limits")


class FakeModel:
    """Returns the canned answers in turn, as an OpenAI-compatible backend's complete() would."""

    def __init__(self, *answers):
        self.answers, self.calls = list(answers), 0

    def complete(self, prompt, max_tokens=256, temperature=0.0):
        assert "transform(row)" in prompt and "Examples" in prompt
        self.calls += 1
        return self.answers[(self.calls - 1) % len(self.answers)]


UPPER = "```python\ndef transform(row):\n    return row[0].upper()\n```"
WRONG_WITH_SUFFIX = "```python\ndef transform(row):\n    suffix = ' St.'\n    return row[0].lower() + suffix\n```"
UNSAFE = "```python\nimport os\ndef transform(row):\n    return os.getcwd()\n```"


def test_checked_program_answers():
    model = FakeModel(UPPER)
    rec = lr.solve_task([["john"], ["mary"]], ["JOHN", "MARY"], [["ada"]], llm=model, k=2, allow_model_code=True)
    assert rec["source"] == "checked" and rec["outputs"] == ["ADA"]
    assert model.calls == 2 and rec["proposals"] == 2


def test_failing_program_is_repaired_with_its_constants():
    model = FakeModel(WRONG_WITH_SUFFIX)
    rec = lr.solve_task([["Main"], ["Oak"]], ["Main St.", "Oak St."], [["Elm"]], llm=model, k=1,
                        allow_model_code=True, time_limit=2.0)
    assert " St." in rec["constants"]
    assert rec["source"] == "repaired" and rec["outputs"] == ["Elm St."]


def test_unsafe_code_never_answers():
    rec = lr.solve_task([["john"], ["mary"]], ["JOHN", "MARY"], [["ada"]], llm=FakeModel(UNSAFE), k=1,
                        allow_model_code=True, time_limit=2.0)
    assert rec["source"] in ("engine", "none") and rec["constants"] == []


def test_model_code_needs_explicit_permission():
    model = FakeModel(UPPER)
    rec = lr.solve_task([["john"], ["mary"]], ["JOHN", "MARY"], [["ada"]], llm=model, k=3, time_limit=2.0)
    assert model.calls == 0 and rec["proposals"] == 0 and rec["source"] in ("engine", "none")


def test_code_constants_keeps_short_strings_and_small_ints():
    code = "def transform(row):\n    x = 'ab'; y = '" + "z" * 40 + "'; n = 7; m = 1000; f = True\n    return x\n"
    assert lr.code_constants([code, "not python ("]) == ["ab", 7]


def test_cost_estimate_uses_study31_tokens():
    est = lr.estimate_cost(300, k=5)
    assert est["calls"] == 1500 and est["tokens"] == round(1500 * 1420195 / 327)
    assert est["usd_low"] < est["usd_high"]
