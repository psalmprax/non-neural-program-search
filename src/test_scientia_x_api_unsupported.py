"""A refused fork worker says why, without changing statuses or report fields.

The legacy worker refuses a multi-threaded process (GOV-09). These tests make
the guard see three native threads, as after an OpenMP pool has started, and
check that each place turning the refusal into a status explains it once.
"""
import sys
import warnings
from unittest.mock import patch

import pytest

from scientia_x import (
    DiscoveryBudget, DiscoveryPortfolio, DiscoveryProblem, Evidence, PolynomialDiscovery, discover,
)
from scientia_x import isolation
from scientia_x.isolation import IsolationError, IsolationWarning, explain_unsupported

pytestmark = [pytest.mark.fork_worker, pytest.mark.skipif(sys.platform != "linux", reason="Linux worker")]


def task(xs, f=lambda x: x*x, key="demo"):
    return DiscoveryProblem(key, ("x",), tuple(dict(x=x) for x in xs), tuple(map(f, xs)))


def native_threads(count):
    """Make the legacy guard see `count` native threads without starting any."""
    return patch.multiple(isolation, single_native_task=lambda: False,
                          native_task_count=lambda: count)


def explanations(record):
    return [str(w.message) for w in record if issubclass(w.category, IsolationWarning)]


def test_refusal_keeps_status_and_carries_reason():
    with native_threads(3), pytest.raises(IsolationError) as info:
        isolation.run_isolated(lambda: 42, timeout=2)
    error = info.value
    assert error.status == "UNSUPPORTED" and str(error) == "UNSUPPORTED"
    assert "3 native threads" in error.reason and "OMP_NUM_THREADS=1" in error.reason


def test_callback_request_ends_unsupported_with_explanation():
    train, evidence = task(range(6)), Evidence(task([7, 8]))
    with native_threads(3), pytest.warns(IsolationWarning) as record:
        report = discover(train, DiscoveryBudget(), evidence, strategy="sparse",
                          oracle=lambda row: row["x"]**2)
    assert report.status == "UNSUPPORTED"
    [message] = explanations(record)
    assert "3 native threads" in message and "OMP_NUM_THREADS=1" in message
    assert "fall back to a fresh interpreter" in message


def test_builtin_request_falls_back_without_explanation():
    train, evidence = task(range(6)), Evidence(task([7, 8]))
    with native_threads(3), warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        report = discover(train, DiscoveryBudget(), evidence)
    assert report.status == "VALIDATED"
    assert not explanations(record)


def test_isolated_oracle_and_verification_explain_refusal():
    with native_threads(3), pytest.warns(IsolationWarning) as record:
        solved = DiscoveryPortfolio().solve(
            task([0], lambda x: x), task([-1], lambda x: x),
            budget=DiscoveryBudget(max_seconds=5, isolate_oracle=True),
            oracle=lambda row: row["x"])
    assert solved.status == "UNSUPPORTED"
    assert "3 native threads" in explanations(record)[0]

    x = ("var", "x")
    with native_threads(3), pytest.warns(IsolationWarning) as record:
        verified = PolynomialDiscovery(verification_timeout=3).solve(
            task([0, 1], key="square"), max_nodes=3, reference=("mul", x, x))
    assert verified.status == "UNSUPPORTED"
    assert "3 native threads" in explanations(record)[0]


def test_explanation_only_for_unsupported_with_reason():
    with warnings.catch_warnings(record=True) as record:
        warnings.simplefilter("always")
        explain_unsupported(IsolationError("TIME_LIMIT", "slow"))
        explain_unsupported(IsolationError("UNSUPPORTED"))
        explain_unsupported(ValueError("unrelated"))
    assert not record
    with pytest.warns(IsolationWarning, match="UNSUPPORTED: because"):
        explain_unsupported(IsolationError("UNSUPPORTED", "because"))
