"""Actual fresh-process built-in discovery and fail-closed callback checks."""
from math import sin
from random import Random
import threading
import sys

import pytest

from scientia_x import DiscoveryBudget, DiscoveryProblem, Evidence, discover, replay
from scientia_x import api, isolation
from scientia_x.portfolio import DiscoveryPortfolio

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux structured worker")


def data():
    rng = Random(82)
    def split(n):
        rows = tuple({"x": rng.uniform(-2, 2)} for _ in range(n))
        return DiscoveryProblem("fit", ("x",), rows, tuple(sin(r["x"]**2) for r in rows))
    return split(48), Evidence(split(16), tolerance=1e-8)


def test_threaded_builtin_and_replay_without_legacy_fork(monkeypatch):
    train, evidence = data()
    stop = threading.Event()
    thread = threading.Thread(target=stop.wait)
    thread.start()
    try:
        def forbidden(*args, **kwargs):
            raise AssertionError("legacy fork called")
        monkeypatch.setattr(isolation.os, "fork", forbidden)
        report = discover(train, DiscoveryBudget(max_seconds=20), evidence, options={"folds": 3})
        assert report.status == "VALIDATED" and report.queries == 0
        assert report.cpu_us > 0 and report.peak_kib > 0
        assert replay(train, evidence, report.certificate, report.digest)
        assert not replay(train, evidence, report.certificate, "0"*64)
        failed = discover(train, DiscoveryBudget(memory_bytes=1, max_seconds=20), evidence)
        assert failed.status == "MEMORY_LIMIT" and not failed.certificate
    finally:
        stop.set()
        thread.join()


def test_protocol_preserves_reserved_label_separation_and_rejects_callback():
    train, evidence = data()
    inputs, _, _ = api._splits(train, evidence)
    args = (train, inputs, DiscoveryBudget(), "science", {}, DiscoveryPortfolio(),
            None, None, None, None, bytearray(1))
    request = api._structured_request(api._propose, args)
    assert request["operation"] == "propose"
    assert "train_y" not in request["data"]["inputs"]
    assert request["data"]["problem"]["train_y"] == list(train.train_y)
    assert api._structured_dispatch(request["operation"], request["data"])["status"] == "CANDIDATE"
    args = args[:7] + (lambda row: 0,) + args[8:]
    with pytest.raises(isolation.IsolationError, match="UNSUPPORTED"):
        api._structured_request(api._propose, args)
    with pytest.raises(ValueError):
        api._structured_dispatch("unknown", request["data"])
