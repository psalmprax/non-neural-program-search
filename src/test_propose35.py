"""Study 35's protocol (src/propose35.py) with a fake model and a fake HTTP opener: no network, canned answers."""
import io
import json
import sys
import urllib.error

import pytest

import propose35 as pr

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="restricted runner needs Linux limits")


def reply(code):
    return {"text": f"```python\n{code}\n```", "finish": "stop", "ptok": 100, "ctok": 50, "ttok": 150, "sec": 0.1,
            "err": None, "attempts": 1}


class FakeChat:
    """Returns canned call records in turn, as ChatAPI.call would; records the temperatures asked for."""

    def __init__(self, *records):
        self.records, self.temps = list(records), []

    def call(self, prompt, max_tokens, temperature):
        assert "transform(row)" in prompt and "Examples" in prompt
        self.temps.append(temperature)
        return dict(self.records[(len(self.temps) - 1) % len(self.records)])


UPPER = "def transform(row):\n    return row[0].upper()"
UPPER_BUT_MARY = "def transform(row):\n    return 'x' if row[0] == 'mary' else row[0].upper()"
LOWER_STREET = "def transform(row):\n    return row[0].lower() + ' Street'"
UNSAFE = "import os\ndef transform(row):\n    return os.getcwd()"
NAMES = {"name": "t", "train_in": [["john"], ["mary"]], "train_out": ["JOHN", "MARY"], "test_in": [["ada"]],
         "test_out": ["ADA"]}


# ------------------------------------------------------------------------------------------- reading replies
def test_reasoning_is_removed_before_the_code_is_read():
    code = "```python\ndef transform(row):\n    return row[0]\n```"
    assert pr.parse_code("<think>try ```python\ndef transform(row): return 1\n```</think>" + code) == \
        "def transform(row):\n    return row[0]"
    assert pr.parse_code("thinking without an opening tag</think>" + code) == "def transform(row):\n    return row[0]"
    assert pr.parse_code("answer first?" + code + "<think>cut off at max_tokens") is not None
    assert pr.parse_code("<think>cut off ```python\ndef transform(row):\n    return 1\n```") is None


def test_first_block_that_defines_transform_is_the_proposal():
    text = "```python\nx = 1\n```\n```python\ndef transform(row):\n    return row[0]\n```"
    assert pr.parse_code(text) == "def transform(row):\n    return row[0]"
    assert pr.parse_code("def transform(row):\n    return row[0]\n") == "def transform(row):\n    return row[0]"
    assert pr.parse_code("I cannot do that.") is None
    assert pr.parse_code("def transform(row) return") is None


# ---------------------------------------------------------------------------------------------- the check
def test_held_out_outputs_come_back_even_without_a_fit():
    ev = pr.eval_all(UPPER_BUT_MARY, [["john"], ["mary"]], ["JOHN", "MARY"], [["ada"], ["bo"]])
    assert ev["ran"] and not ev["fits"] and not ev["passes"] and ev["test"] == ["ADA", "BO"]


def test_a_row_that_raises_gives_none_and_fails_the_check():
    code = "def transform(row):\n    return row[0][3]"
    ev = pr.eval_all(code, [["abcd"]], ["d"], [["xyzw"], ["ab"]])
    assert ev["fits"] and not ev["passes"] and ev["test"] == ["w", None]


def test_the_filter_still_refuses_unsafe_code():
    ev = pr.eval_all(UNSAFE, [["a"]], ["b"], [["c"]])
    assert ev["refused"] and not ev["ran"] and ev["test"] is None


def test_the_runner_keeps_slm_hybrids_limits():
    assert "RLIMIT_CPU" in pr._RUNNER_ALL and "RLIMIT_NOFILE" in pr._RUNNER_ALL and "safe_builtins" in pr._RUNNER_ALL


# ------------------------------------------------------------------------------------------------- the arms
def test_first_proposal_that_passes_answers_and_proposals_stop():
    chat = FakeChat(reply(UPPER))
    row, codes = pr.run_task(NAMES, chat=chat, k=5, engine_seconds=1.0, allow_model_code=True)
    assert chat.temps == [0.0] and len(row["props"]) == 1 and codes == [UPPER]
    assert row["arms"] == {"L1": True, "LC": True, "H": True, "E": row["arms"]["E"]} and row["source"] == "checked1"


def test_model_alone_scores_the_first_proposal_even_when_it_fails_the_check():
    chat = FakeChat(reply(UPPER_BUT_MARY), reply(UPPER))
    row, _ = pr.run_task(NAMES, chat=chat, k=5, engine_seconds=1.0, allow_model_code=True)
    assert chat.temps == [0.0, 0.4]
    assert row["props"][0]["right"] and not row["props"][0]["passes"]
    assert row["arms"]["L1"] and row["arms"]["LC"] and row["source"] == "checked2"


def test_failing_proposals_are_repaired_with_their_constants():
    task = {"name": "street", "train_in": [["Main"]], "train_out": ["Main Street"], "test_in": [["Elm"]],
            "test_out": ["Elm Street"]}
    chat = FakeChat(reply(LOWER_STREET))
    row, _ = pr.run_task(task, chat=chat, k=2, engine_seconds=1.0, allow_model_code=True)
    assert len(row["props"]) == 2 and not any(p["passes"] for p in row["props"])
    assert row["repair"] is not None and row["repair"]["constants"] >= 1 and row["repair"]["right"]
    assert not row["engine"]["fits"]
    assert row["arms"] == {"L1": False, "LC": False, "H": True, "E": False} and row["source"] == "repaired"
    assert "test" not in row["repair"] and "test" not in row["engine"]


def test_engine_alone_backs_up_when_repair_has_nothing_to_add():
    chat = FakeChat(reply(UNSAFE))
    row, _ = pr.run_task(NAMES, chat=chat, k=1, engine_seconds=1.0, allow_model_code=True)
    assert row["props"][0]["refused"] and row["repair"] is None
    assert row["engine"]["passes"] and row["source"] == "engine" and row["arms"]["H"] == row["arms"]["E"] is True


def test_model_code_needs_explicit_permission():
    with pytest.raises(ValueError):
        pr.run_task(NAMES, chat=FakeChat(reply(UPPER)), engine_seconds=1.0)


def test_budget_stops_the_calls():
    budget = pr.Budget(100)
    chat = FakeChat(reply(UPPER_BUT_MARY))
    row, _ = pr.run_task(NAMES, chat=chat, k=5, engine_seconds=1.0, allow_model_code=True, budget=budget)
    assert len(chat.temps) == 1 and row["props"][1]["err"] == "budget" and budget.spent == 150


def test_arms_table():
    p = lambda i, passes, right, parsed=True: {"i": i, "passes": passes, "right": right, "parsed": parsed}  # noqa: E731
    eng_ok, eng_no = {"passes": True, "right": True}, {"passes": False, "right": False}
    assert pr.arms_of([p(0, False, True), p(1, True, False)], eng_ok, None) == \
        ({"L1": True, "LC": False, "H": False, "E": True}, "checked2")
    assert pr.arms_of([p(0, False, False)], eng_no, {"passes": True, "right": True}) == \
        ({"L1": False, "LC": False, "H": True, "E": False}, "repaired")
    assert pr.arms_of([p(0, False, True)], eng_no, None) == ({"L1": True, "LC": True, "H": True, "E": False}, "unchecked")
    assert pr.arms_of([p(0, False, False, parsed=False)], eng_no, None)[1] == "none"
    assert pr.arms_of([], eng_ok, None) == ({"L1": False, "LC": False, "H": True, "E": True}, "engine")


# ---------------------------------------------------------------------------------------------- the model's API
class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakeOpener:
    def __init__(self, *outcomes):
        self.outcomes, self.requests = list(outcomes), []

    def open(self, req, timeout=None):
        self.requests.append(req)
        out = self.outcomes.pop(0)
        if isinstance(out, Exception):
            raise out
        return FakeResponse(json.dumps(out).encode())


OK = {"choices": [{"message": {"content": "<think>hm</think>```python\ndef transform(row):\n    return row[0]\n```"},
                   "finish_reason": "stop"}], "usage": {"prompt_tokens": 120, "completion_tokens": 80, "total_tokens": 200}}


def test_api_records_tokens_and_retries_on_load(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "sk-test-not-a-key")
    waits = []
    busy = urllib.error.HTTPError(pr.NVIDIA_BASE, 429, "busy", {}, None)
    opener = FakeOpener(busy, OK)
    rec = pr.ChatAPI(opener=opener, sleep=waits.append).call("p", 64, 0.0)
    assert rec["err"] is None and rec["attempts"] == 2 and (rec["ptok"], rec["ctok"], rec["ttok"]) == (120, 80, 200)
    assert rec["finish"] == "stop" and pr.parse_code(rec["text"]) == "def transform(row):\n    return row[0]"
    assert waits[0] == 20 and opener.requests[0].get_header("Authorization") == "Bearer sk-test-not-a-key"
    assert "sk-test-not-a-key" not in json.dumps(rec)


def test_api_does_not_retry_a_refusal(monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "sk-test-not-a-key")
    opener = FakeOpener(urllib.error.HTTPError(pr.NVIDIA_BASE, 400, "bad", {}, None))
    rec = pr.ChatAPI(opener=opener, sleep=lambda s: None).call("p", 64, 0.0)
    assert rec["err"] == "HTTP 400" and rec["attempts"] == 1 and rec["text"] == ""


@pytest.mark.parametrize("base", ["https://example.com/v1", "http://integrate.api.nvidia.com/v1",
                                  "https://integrate.api.nvidia.com.evil.example/v1"])
def test_the_key_goes_to_its_own_host_only(monkeypatch, base):
    monkeypatch.setenv("NVIDIA_API_KEY", "sk-test-not-a-key")
    opener = FakeOpener(OK)
    rec = pr.ChatAPI(base_url=base, opener=opener, sleep=lambda s: None).call("p", 64, 0.0)
    assert rec["err"] == "no key for this host" and opener.requests == []


def test_redirects_are_refused():
    assert pr._NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://elsewhere.example/") is None
